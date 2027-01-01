import json
from base64 import b64decode
from datetime import date, timedelta
from hashlib import sha256
from zipfile import ZipFile

from django.core.exceptions import ValidationError
from django.db import transaction
from django.http import HttpResponse, JsonResponse
from django.template.loader import render_to_string
from django.utils import timezone
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_http_methods, require_POST

from .domain import require, text
from .models import Clearance, Entry, Medicine
from .stock import lock_owner

REQUIRED = [
    "Blattnummer",
    "Halter mit Anschrift",
    "Präparat",
    "Präparatecharge",
    "Menge je Volk mit Einheit",
    "Lieferant mit Anschrift",
    "Belegnummer",
    "Stand / Flurnummer",
    "Wartezeit laut Packungsbeilage",
    "Dauer (Tage)",
    "Anwendende Person",
    "Erwerbsdatum",
    "Erworbene Menge",
]
TYPES = {b"%PDF-": "pdf", b"\xff\xd8\xff": "jpg", b"\x89PNG\r\n\x1a\n": "png"}


def blocked(user, number, day):
    events = Entry.objects.filter(
        owner=user, colony__number=number, date__lte=day, kind__in=["medicine", "treatment"]
    )
    for event in events:
        final = event.medicine_set.filter(revision=None).defer("proof").first()
        if not final or not Clearance.objects.filter(record=final, day__lte=day).exists():
            return True
    return False


def owned(user):
    return Medicine.objects.filter(entry__owner=user)


def archive(user):
    items = (
        owned(user).select_related("entry__colony", "clearance").defer("proof").order_by("-created")
    )
    return [
        dict(
            id=m.id,
            entry=m.entry.request_id,
            hive=m.entry.colony.number,
            date=m.entry.date,
            values=m.values,
            previous=m.previous_id,
            reason=m.reason,
            until=m.until,
            created=m.created,
            checksum=m.checksum,
            extension=m.extension,
            original=m.entry.values,
            placement=m.entry.placement_id,
            release_note=m.clearance.note if hasattr(m, "clearance") else "",
            released=m.clearance.day if hasattr(m, "clearance") else None,
        )
        for m in items
    ]


@never_cache
@require_http_methods(["GET", "POST"])
def medicines(request):
    if not request.user.is_authenticated:
        return JsonResponse({}, status=401)
    if request.method == "GET":
        return JsonResponse({"records": archive(request.user), "required": REQUIRED})
    try:
        with transaction.atomic():
            lock_owner(request.user)
            data = json.loads(request.body)
            entry = Entry.objects.get(
                owner=request.user, request_id=data["entry"], kind__in=["medicine", "treatment"]
            )
            v = data["values"]
            require(
                isinstance(v, dict)
                and len(v) <= 32
                and all(text(k, 100) and text(val, 1000) for k, val in v.items())
            )
            require(all(k in v for k in REQUIRED))
            require(date.fromisoformat(v["Erwerbsdatum"]) <= entry.date <= timezone.localdate())
            days = int(v["Dauer (Tage)"])
            until = date.fromisoformat(data["until"])
            require(1 <= days <= 3650 and until >= entry.date + timedelta(days=days - 1))
            proof = b64decode(data["proof"], validate=True)
            extension = next((ext for magic, ext in TYPES.items() if proof.startswith(magic)), None)
            require(extension and len(proof) <= 4 * 1024 * 1024)
            last = entry.medicine_set.filter(revision=None).defer("proof").first()
            if (str(last.pk) if last else None) != data.get("previous"):
                return JsonResponse({}, status=409)
            reason = data.get("reason", "")
            require(text(reason, 500) if last else reason == "")
            row = Medicine.objects.create(
                entry=entry,
                previous=last,
                reason=reason,
                values=v,
                until=until,
                proof=proof,
                extension=extension,
                checksum=sha256(proof).hexdigest(),
            )
            return JsonResponse({"id": row.pk}, status=201)
    except (ValueError, TypeError, KeyError, ValidationError, Entry.DoesNotExist, OverflowError):
        return JsonResponse({}, status=400)


@never_cache
def attachment(request, pk):
    if not request.user.is_authenticated:
        return HttpResponse(status=401)
    m = owned(request.user).filter(pk=pk).first()
    if not m:
        return HttpResponse(status=404)
    if sha256(m.proof).hexdigest() != m.checksum:
        return HttpResponse(status=409)
    response = HttpResponse(bytes(m.proof), content_type="application/octet-stream")
    response["Content-Disposition"] = f'attachment; filename="Beleg-{pk}.{m.extension}"'
    return response


@require_POST
@transaction.atomic
def release(request, pk):
    if not request.user.is_authenticated:
        return JsonResponse({}, status=401)
    lock_owner(request.user)
    row = (
        owned(request.user)
        .filter(pk=pk, revision=None, clearance=None, until__lte=timezone.localdate())
        .first()
    )
    if not row:
        return JsonResponse({}, status=409)
    try:
        note = json.loads(request.body)["note"]
        require(text(note, 500))
    except (KeyError, TypeError, ValueError):
        return JsonResponse({}, status=400)
    Clearance.objects.create(record=row, day=timezone.localdate(), note=note)
    return JsonResponse({}, status=201)


@never_cache
def export(request):
    from tempfile import SpooledTemporaryFile

    from django.http import FileResponse

    if not request.user.is_authenticated:
        return HttpResponse(status=401)
    items = archive(request.user)
    out = SpooledTemporaryFile(max_size=4 * 1024 * 1024)
    replaced = {r["previous"] for r in items}
    rows = [dict(r, fields=list(r["values"].items()), replaced=r["id"] in replaced) for r in items]
    try:
        write_archive(out, items, rows, request.user)
    except ValueError:
        out.close()
        return HttpResponse("Belegprüfung fehlgeschlagen. Archiv prüfen.", status=409)
    out.seek(0)
    return FileResponse(out, as_attachment=True, filename="Bestandsbuch.zip")


def write_archive(out, items, rows, user):
    with ZipFile(out, "w") as package:
        package.writestr("Bestandsbuch.html", render_to_string("archive.html", {"rows": rows}))
        package.writestr(
            "Bestandsbuch.json", json.dumps(items, ensure_ascii=False, indent=2, default=str)
        )
        for item in items:
            m = owned(user).get(pk=item["id"])
            if sha256(m.proof).hexdigest() != m.checksum:
                raise ValueError("Invalid archive checksum")
            package.writestr(f"{m.id}.{m.extension}", bytes(m.proof))
