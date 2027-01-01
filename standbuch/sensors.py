import json
import math
import re
from datetime import datetime, timedelta
from http.client import HTTPException, HTTPSConnection
from urllib.parse import urlsplit

from django.core.exceptions import ValidationError
from django.db import transaction
from django.http import JsonResponse
from django.utils import timezone
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_http_methods

from .domain import require
from .models import Placement, Reading, Sensor
from .stock import lock_owner

LIMITS = {
    "weight": ("kg", 0, 500),
    "temperature": ("°C", -50, 80),
    "humidity": ("%", 0, 100),
    "rain": ("mm", 0, 2000),
    "wind": ("km/h", 0, 400),
}


def validate(entity, metric):
    require(metric in LIMITS and re.fullmatch(r"sensor\.[a-z0-9_]{1,140}", entity))


def normalize(metric, state, unit):
    expected, low, high = LIMITS[metric]
    try:
        n = float(state)
    except (TypeError, ValueError):
        return None, "missing"
    if metric == "weight" and unit == "g":
        n /= 1000
    elif unit != expected:
        return None, "unit"
    if not math.isfinite(n) or not low <= n <= high:
        return None, "range"
    return n, "ok"


@transaction.atomic
def capture(user, metric, row):
    entity = row["entity_id"]
    validate(entity, metric)
    at = datetime.fromisoformat(row["last_updated"])
    require(timezone.is_aware(at) and at <= timezone.now() + timedelta(minutes=5))
    value, quality = normalize(metric, row["state"], row["attributes"].get("unit_of_measurement"))
    lock_owner(user)
    sensor, _ = Sensor.objects.get_or_create(owner=user, entity=entity, defaults={"metric": metric})
    require(sensor.metric == metric)
    place = sensor.placement
    if place and (place.end or at < sensor.bound):
        place = None
    reading, _ = Reading.objects.get_or_create(
        sensor=sensor, at=at, defaults=dict(placement=place, value=value, quality=quality)
    )
    return reading


def poll(user, base, token, mapping):
    url = urlsplit(base)
    require(
        url.scheme == "https"
        and url.hostname
        and not url.username
        and url.path in ("", "/")
        and token
    )
    failures = []
    for entity, metric in mapping.items():
        validate(entity, metric)
        connection = HTTPSConnection(url.hostname, url.port, timeout=10)
        try:
            connection.request(
                "GET", "/api/states/" + entity, headers={"Authorization": "Bearer " + token}
            )
            response = connection.getresponse()
            require(response.status == 200)
            data = json.loads(response.read(65536))
            require(data["entity_id"] == entity)
            capture(user, metric, data)
        except (HTTPException, OSError, ValueError, TypeError, KeyError):
            failures.append(entity)
        finally:
            connection.close()
    return failures


def summary(sensor):
    row = sensor.reading_set.order_by("-at").first()
    active = sensor.placement and not sensor.placement.end
    series = []
    if active:
        readings = sensor.reading_set.filter(
            placement=sensor.placement, at__gte=timezone.now() - timedelta(days=7)
        ).order_by("-at")
        days = {}
        for at, n in readings.values_list("at", "value"):
            days.setdefault(timezone.localdate(at), n)
        series = [days.get(timezone.localdate() - timedelta(days=i)) for i in reversed(range(7))]
    return dict(
        id=sensor.id,
        entity=sensor.entity,
        version=sensor.version,
        metric=sensor.metric,
        unit=LIMITS[sensor.metric][0],
        at=row.at if row else None,
        value=row.value if row else None,
        quality=row.quality if row else "missing",
        stale=not row or timezone.now() - row.at > timedelta(hours=2),
        colony=sensor.placement.colony_id if active else None,
        series=series,
    )


@never_cache
@require_http_methods(["GET", "POST"])
def sensors(request):
    if not request.user.is_authenticated:
        return JsonResponse({}, status=401)
    items = Sensor.objects.filter(owner=request.user).select_related("placement").order_by("entity")
    if request.method == "GET":
        return JsonResponse({"sensors": [summary(s) for s in items]})
    with transaction.atomic():
        lock_owner(request.user)
        try:
            data = json.loads(request.body)
            sensor = items.get(pk=data["sensor"])
            if sensor.version != data["version"]:
                return JsonResponse({}, status=409)
            place = None
            if data["colony"]:
                place = Placement.objects.get(
                    colony__owner=request.user, colony_id=data["colony"], end=None
                )
                if (
                    sensor.metric == "weight"
                    and Sensor.objects.filter(owner=request.user, placement=place, metric="weight")
                    .exclude(pk=sensor.pk)
                    .exists()
                ):
                    return JsonResponse({}, status=409)
        except (
            KeyError,
            ValueError,
            TypeError,
            Sensor.DoesNotExist,
            Placement.DoesNotExist,
            ValidationError,
        ):
            return JsonResponse({}, status=400)
        sensor.placement = place
        sensor.bound = timezone.now()
        sensor.version += 1
        sensor.save()
        return JsonResponse({"version": sensor.version})
