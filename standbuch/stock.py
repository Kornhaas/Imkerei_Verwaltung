"""Serialise changes per beekeeper. Old journal records keep their placement ID."""

import json
from datetime import date

from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.db.models import Max, Prefetch, Q
from django.http import JsonResponse
from django.utils import timezone
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_http_methods

from .domain import require
from .models import Apiary, Box, Colony, HoneyEvent, Placement, Queen

ASSETS = {"apiary": Apiary, "box": Box, "queen": Queen, "colony": Colony}
EXTRA = {
    "apiary": ["location", "registration"],
    "box": ["system", "serial"],
    "queen": ["year", "origin", "breeder", "lineage", "mother", "marked"],
    "colony": [],
}
ROLES = ("apiary", "box", "queen")


class Conflict(Exception):
    pass


def check(ok):
    if not ok:
        raise Conflict


def lock_owner(user):
    get_user_model().objects.select_for_update().get(pk=user.pk)


def find(user, kind, key):
    require(kind in ASSETS and isinstance(key, str))
    obj = ASSETS[kind].objects.filter(pk=key, owner=user, archived=False).first()
    require(obj is not None)
    return obj


def attributes(user, kind, data, old=None):
    fields = {"name", "notes", *EXTRA[kind]}
    result = {}
    for key in fields.intersection(data):
        value = data[key]
        if key == "year":
            require(
                value is None or (type(value) is int and 1900 <= value <= timezone.localdate().year)
            )
        elif key == "marked":
            require(value is None or type(value) is bool)
        elif key == "mother":
            value = find(user, "queen", value) if value else None
            if old:
                require(value == old.mother)
        else:
            field = ASSETS[kind]._meta.get_field(key)
            require(
                isinstance(value, str)
                and len(value) <= (field.max_length or 4000)
                and "\x00" not in value
            )
            value = value.strip()
        result[key] = value
    require(result.get("name", old.name if old else ""))
    if kind == "queen":
        mother = result.get("mother", old.mother if old else None)
        year = result.get("year", old.year if old else None)
        if mother and year and mother.year:
            require(mother.year <= year)
        if old and year:
            require(not Queen.objects.filter(mother=old, year__lt=year).exists())
            require(not Placement.objects.filter(queen=old, start__year__lt=year).exists())
    return result


def active_on(colony, day):
    return (not colony.started or day >= colony.started) and (
        not colony.ended or day <= colony.ended
    )


def at_date(colony, day):
    require(active_on(colony, day))
    place = colony.history.filter(Q(start=None) | Q(start__lte=day)).order_by("-pk").first()
    require(place is not None)
    return place


def place(user, colony, data, day, previous=None):
    refs = {}
    for kind in ROLES:
        obj = getattr(previous, kind, None)
        if kind in data:
            obj = find(user, kind, data[kind]) if data[kind] else None
        if obj and kind != "apiary":
            occupied = Placement.objects.filter(**{kind: obj}).filter(Q(end=None) | Q(end__gt=day))
            check(not occupied.exists())
        if kind == "queen" and obj and obj.year:
            require(obj.year <= day.year)
        refs[kind] = obj
    if previous:
        require(any(getattr(previous, k) != refs[k] for k in ROLES))
    note = data.get("comment", "")
    require(isinstance(note, str) and len(note) <= 2000 and "\x00" not in note)
    Placement.objects.create(colony=colony, start=day, notes=note, **refs)


def mutate(user, data):
    action = data["action"]
    if action in ASSETS and action != "colony":
        return ASSETS[action].objects.create(owner=user, **attributes(user, action, data))
    if action == "colony":
        day = date.fromisoformat(data["date"])
        require(day <= timezone.localdate())
        parent = find(user, "colony", data["parent"]) if data.get("parent") else None
        origin = data.get("origin", "unknown")
        require(origin in ("unknown", "split", "purchase", "swarm", "own"))
        require(origin != "split" or parent)
        require(not parent or active_on(parent, day))
        last = Colony.objects.filter(owner=user).aggregate(n=Max("number"))["n"] or 0
        colony = Colony.objects.create(
            owner=user,
            number=last + 1,
            started=day,
            origin=origin,
            parent=parent,
            **attributes(user, "colony", data),
        )
        place(user, colony, data, day)
        return colony
    kind = data["kind"] if action in ("edit", "archive") else "colony"
    obj = find(user, kind, data["id"])
    check(type(data["version"]) is int and obj.version == data["version"])
    if action == "edit":
        for k, v in attributes(user, kind, data, obj).items():
            setattr(obj, k, v)
    elif action == "archive":
        require(kind in ROLES)
        check(not Placement.objects.filter(**{kind: obj}, end=None).exists())
        obj.archived = True
    else:
        require(action in ("move", "end"))
        day = date.fromisoformat(data["date"])
        require(day <= timezone.localdate())
        current = obj.history.get(end=None)
        check(not current.start or current.start <= day)
        check(not obj.entry_set.exclude(kind="plan").filter(date__gt=day).exists())
        later = HoneyEvent.objects.filter(
            owner=user, data__action="harvest", data__date__gt=day.isoformat()
        )
        check(not any(current.pk in ids for ids in later.values_list("placements", flat=True)))
        current.end = day
        current.save(update_fields=["end"])
        if action == "move":
            place(user, obj, data, day, current)
        else:
            obj.reason = data["reason"]
            require(obj.reason in ("loss", "sale", "merge", "other"))
            check(not obj.offspring.filter(started__gt=day).exists())
            check(not obj.merged.filter(ended__gt=day).exists())
            if obj.reason == "merge":
                obj.target = find(user, "colony", data["target"])
                require(obj != obj.target and active_on(obj.target, day))
            obj.ended = day
            obj.archived = True
    obj.version += 1
    obj.save()
    return obj


def inventory(user):
    result = {}
    for kind, plural in [("apiary", "apiaries"), ("box", "boxes"), ("queen", "queens")]:
        rows = (
            ASSETS[kind]
            .objects.filter(owner=user)
            .order_by("created")
            .values("id", "name", "notes", "archived", "version", *EXTRA[kind])
        )
        result[plural] = list(rows)
    for queen in result["queens"]:
        queen["color"] = (
            ["Blau", "Weiß", "Gelb", "Rot", "Grün"][queen["year"] % 5] if queen["year"] else None
        )
    colonies = (
        Colony.objects.filter(owner=user)
        .order_by("number")
        .prefetch_related(Prefetch("history", queryset=Placement.objects.order_by("-pk")))
    )
    result["colonies"] = [
        dict(
            id=c.pk,
            name=c.name,
            number=c.number,
            notes=c.notes,
            version=c.version,
            origin=c.origin,
            parent=c.parent_id,
            target=c.target_id,
            started=c.started,
            ended=c.ended,
            reason=c.reason,
            archived=c.archived,
            history=[
                dict(
                    id=p.pk,
                    start=p.start,
                    end=p.end,
                    apiary=p.apiary_id,
                    box=p.box_id,
                    queen=p.queen_id,
                    notes=p.notes,
                )
                for p in c.history.all()
            ],
        )
        for c in colonies
    ]
    return result


@never_cache
@require_http_methods(["GET", "POST"])
def stock(request):
    if not request.user.is_authenticated:
        return JsonResponse({}, status=401)
    if request.method == "GET":
        return JsonResponse(inventory(request.user))
    try:
        with transaction.atomic():
            lock_owner(request.user)
            obj = mutate(request.user, json.loads(request.body))
            return JsonResponse({"id": obj.pk, "version": obj.version}, status=201)
    except (Conflict, IntegrityError):
        return JsonResponse({"error": "Belegung, Name oder Datenstand kollidiert."}, status=409)
    except (KeyError, ValueError, TypeError, ValidationError):
        return JsonResponse({"error": "Angaben prüfen."}, status=400)
