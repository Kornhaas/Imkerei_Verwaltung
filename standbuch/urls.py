import json

from django.conf import settings
from django.contrib.auth.decorators import login_required
from django.contrib.auth.views import LogoutView
from django.db import transaction
from django.db.models import F
from django.http import JsonResponse
from django.shortcuts import render
from django.template.loader import render_to_string
from django.urls import path
from django.utils import timezone
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_GET, require_POST
from django.views.generic import TemplateView

from .domain import parse, require
from .field import context as field_context
from .honey import honey
from .honey_report import report
from .login import LimitedLogin
from .medicine import attachment, export, medicines, release
from .models import Colony, Entry, Task
from .reminders import toggle
from .sensors import sensors
from .stock import at_date, lock_owner, stock


@never_cache
@login_required
def home(request):
    response = render(request, "index.html")
    shell = (
        response.content.decode()
        .replace('href="', 'href="/assets/')
        .replace('src="', 'src="/assets/')
    )
    response.content = shell.replace(
        "<!-- session -->",
        render_to_string(
            "server.html", {"production": settings.SECURE_SSL_REDIRECT}, request=request
        ),
    )
    return response


def error(code):
    return JsonResponse({"error": code}, status=code)


@never_cache
@require_GET
def state(request):
    if not request.user.is_authenticated:
        return error(401)
    rows = Entry.objects.filter(owner=request.user).order_by("-created")
    items = (
        Task.objects.filter(entry__owner=request.user)
        .select_related("entry__colony")
        .order_by("due")
    )
    return JsonResponse(
        {
            "entries": list(
                rows.values(
                    "request_id",
                    "colony_id",
                    "placement_id",
                    "date",
                    "kind",
                    "values",
                    hive=F("colony__number"),
                )
            ),
            "tasks": [
                dict(
                    id=t.id,
                    hive=t.entry.colony.number - 1,
                    method=t.method,
                    task=t.task,
                    start=t.entry.date,
                    due=t.due,
                    days=t.delay if t.previous_id else (t.due - t.entry.date).days,
                    after=bool(t.previous_id),
                    notified=t.notified,
                    failed=t.attempts >= 3,
                    done=t.done,
                    version=t.version,
                )
                for t in items
            ],
        }
    )


@require_POST
@transaction.atomic
def record(request):
    if not request.user.is_authenticated:
        return error(401)
    try:
        data = json.loads(request.body)
        expected = data.pop("expected", None) if isinstance(data, dict) else None
        context = data.pop("context", None) if isinstance(data, dict) else None
        key, fields, pending = parse(data)
        require(fields["kind"] != "biotech" or fields["date"] <= timezone.localdate())
        lock_owner(request.user)
        colony = Colony.objects.filter(owner=request.user, number=fields.pop("hive")).first()
        require(colony is not None)
        fields["colony"] = colony
        existing = Entry.objects.filter(owner=request.user, request_id=key).first()
        if existing:
            return (
                JsonResponse({"id": key})
                if all(getattr(existing, k) == v for k, v in fields.items())
                else error(409)
            )
        if expected is not None and (
            expected["id"] != str(colony.pk)
            or type(expected["version"]) is not int
            or expected["version"] != colony.version
        ):
            return error(409)
        current = fields["placement"] = at_date(colony, fields["date"])
        if context is not None and (
            fields["kind"] != "inspection"
            or context["id"] != str(colony.pk)
            or context["placement"] != current.pk
            or current.end is not None
        ):
            return error(409)
    except (ValueError, TypeError, KeyError, AttributeError, OverflowError):
        return error(400)
    entry, new = Entry.objects.get_or_create(owner=request.user, request_id=key, defaults=fields)
    if new:
        tasks = []
        for i, (method, title, due) in enumerate(pending):
            chained = entry.kind == "plan" and entry.values["steps"][i].get("after")
            tasks.append(
                Task(
                    entry=entry,
                    method=method,
                    task=title,
                    previous=tasks[-1] if chained else None,
                    delay=(due - entry.date).days,
                    due=None if chained else due,
                )
            )
        Task.objects.bulk_create(tasks)
    elif any(getattr(entry, k) != v for k, v in fields.items()):
        return error(409)
    return JsonResponse({"id": key}, status=201 if new else 200)


@require_POST
@transaction.atomic
def change_task(request, pk):
    if not request.user.is_authenticated:
        return error(401)
    try:
        data = json.loads(request.body)
        require(type(data["version"]) is int and type(data["done"]) is bool)
    except (ValueError, TypeError, KeyError):
        return error(400)
    task = Task.objects.select_for_update().filter(pk=pk, entry__owner=request.user).first()
    if not task:
        return error(404)
    if task.version != data["version"]:
        return error(409)
    if not toggle(task, data["done"]):
        return error(409)
    return JsonResponse({"version": task.version})


urlpatterns = [
    path("api/field/", field_context),
    path("feld/", TemplateView.as_view(template_name="field.html")),
    path(
        "sw.js", TemplateView.as_view(template_name="sw.js", content_type="application/javascript")
    ),
    path("", home),
    path("login/", LimitedLogin.as_view()),
    path("logout/", LogoutView.as_view()),
    path("api/medicines/", medicines),
    path("api/medicines/export/", export),
    path("api/medicines/<uuid:pk>/", attachment),
    path("api/medicines/<uuid:pk>/release/", release),
    path("api/stock/", stock),
    path("api/honey/", honey),
    path("honigbuch/", report),
    path("honigbuch/export/", report, {"download": True}),
    path("api/sensors/", sensors),
    path("api/state/", state),
    path("api/entries/", record),
    path("api/tasks/<uuid:pk>/", change_task),
]
