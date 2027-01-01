"""Per-account movement journal. Rebuild lot balances in booking order."""

import json
import re
from datetime import date
from uuid import UUID

from django.db import transaction
from django.http import JsonResponse
from django.utils import timezone
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_http_methods

from .domain import require, text
from .medicine import blocked
from .models import Colony, HoneyEvent
from .stock import Conflict, at_date, check, lock_owner


def quantity(n, zero=False):
    require(type(n) is int and (0 if zero else 1) <= n <= 100000000)
    return n


def lot(row):
    return dict(
        code=row["code"],
        kind=row["action"],
        date=row["date"],
        remaining=0,
        shelf=0,
        store=0,
        difference=0,
        blocked=False,
        parents=[],
        descendants=[],
        hives=[],
        variety="",
        ancestors=[],
    )


def apply(state, row):
    lots = state["lots"]
    key, action = row["code"], row["action"]
    if action in ("harvest", "opening", "bulk", "fill"):
        check(key not in lots)
        dst = lot(row)
        if action in ("harvest", "opening"):
            require(text(row["variety"], 80))
            dst["variety"] = row["variety"]
            if action == "harvest":
                dst["hives"] = row["hives"]
                dst["remaining"] = quantity(row["grams"])
            else:
                dst["shelf"] = quantity(row["count"])
                dst["size"] = quantity(row["size"])
                dst["price"] = quantity(row["price"])
                dst["blocked"] = True
                dst["unknown"] = True
        else:
            sources = row["sources"]
            require(isinstance(sources, dict) and 1 <= len(sources) <= 100)
            total = 0
            for code, n in sources.items():
                src = lots[code]
                quantity(n)
                check(not src["blocked"] and src["remaining"] >= n and row["date"] >= src["date"])
                src["remaining"] -= n
                total += n
                dst["ancestors"].extend([code, *src["ancestors"]])
                dst["hives"].extend(src["hives"])
            dst["parents"] = list(sources)
            dst["ancestors"] = sorted(set(dst["ancestors"]))
            dst["hives"] = sorted(set(dst["hives"]))
            for code in dst["ancestors"]:
                lots[code]["descendants"].append(key)
            varieties = {lots[k]["variety"] for k in sources}
            dst["variety"] = row.get("variety") or (
                next(iter(varieties)) if len(varieties) == 1 else "Mischung"
            )
            require(text(dst["variety"], 80))
            loss = quantity(row.get("loss", 0), True)
            require(total > loss and (not loss or text(row.get("note"), 500)))
            if action == "bulk":
                bucket = row["bucket"]
                require(text(bucket, 60))
                check(
                    not any(
                        r.get("bucket", "").casefold() == bucket.strip().casefold()
                        and r["remaining"]
                        for r in lots.values()
                    )
                )
                dst.update(bucket=bucket.strip(), remaining=total - loss)
            else:
                count = quantity(row["count"])
                size = quantity(row["size"])
                require(
                    total - loss >= count * size
                    and date.fromisoformat(row["mhd"]) >= date.fromisoformat(row["date"])
                )
                dst.update(
                    store=count,
                    count=count,
                    size=size,
                    net=total - loss,
                    price=quantity(row["price"]),
                    mhd=row["mhd"],
                )
        lots[key] = dst
        return
    src = lots[key]
    check(row["date"] >= src["date"])
    if action == "block":
        require(text(row.get("note"), 500))
        for code in [key, *src["descendants"]]:
            lots[code]["blocked"] = True
            lots[code]["manual"] = True
        return
    require(src["kind"] in ("fill", "opening"))
    n = quantity(row["count"], action == "count")
    if action == "match":
        dst = lots[row["target"]]
        require(text(row.get("note"), 500))
        check(
            src["kind"] == "opening"
            and not src.get("manual")
            and src["shelf"] >= n
            and dst["kind"] == "fill"
            and not dst["blocked"]
            and dst["store"] >= n
            and dst["date"] <= src["date"]
            and all(src[k] == dst[k] for k in ("price", "variety", "size"))
        )
        src["shelf"] -= n
        dst["store"] -= n
        dst["shelf"] += n
    elif action == "count":
        check(n <= src["shelf"] + max(0, -src["difference"]))
        src["difference"] += n - src["shelf"]
        src["shelf"] = n
    elif action == "stock":
        check(not src["blocked"] and src["store"] >= n)
        src["store"] -= n
        src["shelf"] += n
    else:
        require(action in ("sale", "return", "break", "gift"))
        check(src["shelf"] >= n)
        if action in ("sale", "gift"):
            check(not src["blocked"])
        src["shelf"] -= n
        if action == "sale":
            state["sales"] += n * src["price"]
        elif action == "return":
            src["store"] += n


def ledger(user):
    state = {"lots": {}, "sales": 0, "events": []}
    for data in HoneyEvent.objects.filter(owner=user).order_by("pk").values_list("data", flat=True):
        apply(state, data)
        state["events"].append(data)
    for r in state["lots"].values():
        if r["kind"] == "harvest" and any(blocked(user, i, r["date"]) for i in r["hives"]):
            for key in [r["code"], *r["descendants"]]:
                state["lots"][key]["blocked"] = True
                state["lots"][key]["hold"] = True
    return state


@never_cache
@require_http_methods(["GET", "POST"])
def honey(request):
    if not request.user.is_authenticated:
        return JsonResponse({}, status=401)
    user = request.user
    if request.method == "GET":
        return JsonResponse(ledger(user))
    try:
        with transaction.atomic():
            lock_owner(user)
            data = json.loads(request.body)
            key = UUID(data.pop("request"))
            require(re.fullmatch(r"[A-Z0-9][A-Z0-9._-]{0,49}", data["code"]))
            require(len(request.body) < 24000 and "\\u0000" not in json.dumps(data))
            if "water" in data:
                require(type(data["water"]) in (int, float) and 0 <= data["water"] <= 100)
            for k in ("note", "labels"):
                require(isinstance(data.get(k, ""), str) and len(data.get(k, "")) <= 500)
            day = date.fromisoformat(data["date"])
            require(day <= timezone.localdate() and data["date"] == day.isoformat())
            old = HoneyEvent.objects.filter(owner=user, request_id=key).first()
            if old:
                check(old.data == data)
                return JsonResponse({"id": key})
            placements = []
            if data["action"] == "harvest":
                hives = data["hives"]
                require(
                    isinstance(hives, list)
                    and 0 < len(hives) <= 200
                    and len(set(hives)) == len(hives)
                )
                for i in hives:
                    quantity(i)
                    c = Colony.objects.get(owner=user, number=i)
                    placements.append(at_date(c, day).pk)
            state = ledger(user)
            apply(state, data)
            HoneyEvent.objects.create(owner=user, request_id=key, data=data, placements=placements)
            return JsonResponse({"id": key}, status=201)
    except Conflict:
        return JsonResponse({"error": "Bestand, Sperre oder Los prüfen."}, status=409)
    except (KeyError, AttributeError, TypeError, ValueError, Colony.DoesNotExist):
        return JsonResponse({}, status=400)
