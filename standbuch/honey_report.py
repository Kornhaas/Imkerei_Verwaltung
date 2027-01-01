"""One record per booking. Never repeat a harvest weight for each filling."""

import json
from datetime import date
from io import BytesIO
from zipfile import ZIP_DEFLATED, ZipFile

from django.contrib.auth.decorators import login_required
from django.http import HttpResponse
from django.template.loader import render_to_string
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_GET

from .honey import ledger

MOVES = {
    "opening": "Altbestand",
    "stock": "Nachgefüllt",
    "sale": "Verkauft",
    "gift": "Verschenkt",
    "break": "Bruch",
    "return": "Zurück ins Lager",
    "block": "Gesperrt",
    "match": "Altbestand zugeordnet",
    "count": "Gezählt",
}


def sections(book):
    lots = book["lots"]
    groups = {"harvest": [], "bulk": [], "fill": [], "changes": []}
    for seq, e in enumerate(book["events"], 1):
        lot = lots[e["code"]]
        action = e["action"]
        row = dict(seq=seq, day=date.fromisoformat(e["date"]), lot=lot, event=e)
        if action in ("fill", "bulk"):
            row["sources"] = list(e["sources"].items())
            row["origins"] = [k for k in lot["ancestors"] if lots[k]["kind"] == "harvest"]
        if action == "fill":
            row["expiry"] = date.fromisoformat(e["mhd"])
        if action in MOVES:
            row["movement"] = MOVES[action]
            action = "changes"
        groups[action].append(row)
    for rows in groups.values():
        rows.sort(key=lambda r: r["day"])
    return groups


@never_cache
@login_required
@require_GET
def report(request, download=False):
    book = ledger(request.user)
    html = render_to_string("honey_report.html", sections(book))
    if not download:
        return HttpResponse(html)
    data = BytesIO()
    with ZipFile(data, "w", compression=ZIP_DEFLATED) as z:
        z.writestr("Honigbuch.html", html)
        z.writestr("Honigbuch.json", json.dumps(book, ensure_ascii=False, indent=2))
    response = HttpResponse(data.getvalue(), content_type="application/zip")
    response["Content-Disposition"] = 'attachment; filename="Honigbuch.zip"'
    return response
