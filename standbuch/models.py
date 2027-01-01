import uuid

from django.db import models


class Asset(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    owner = models.ForeignKey("auth.User", on_delete=models.PROTECT)
    name = models.CharField(max_length=100)
    notes = models.TextField(blank=True)
    version = models.PositiveIntegerField(default=1)
    archived = models.BooleanField(default=False)
    created = models.DateTimeField(auto_now_add=True)

    class Meta:
        abstract = True
        constraints = [
            models.UniqueConstraint(
                models.functions.Lower("name"), "owner", name="%(class)s_name_owner"
            )
        ]


class Apiary(Asset):
    location = models.CharField(max_length=250, blank=True)
    registration = models.CharField(max_length=100, blank=True)


class Box(Asset):
    system = models.CharField(max_length=100, blank=True)
    serial = models.CharField(max_length=100, blank=True)


class Queen(Asset):
    year = models.PositiveSmallIntegerField(null=True)
    origin = models.CharField(max_length=100, blank=True)
    breeder = models.CharField(max_length=200, blank=True)
    lineage = models.CharField(max_length=100, blank=True)
    mother = models.ForeignKey("self", on_delete=models.PROTECT, null=True)
    marked = models.BooleanField(null=True)


class Colony(Asset):
    number = models.PositiveIntegerField()
    started = models.DateField(null=True)
    origin = models.CharField(max_length=32, default="unknown")
    parent = models.ForeignKey(
        "self", on_delete=models.PROTECT, null=True, related_name="offspring"
    )
    ended = models.DateField(null=True)
    reason = models.CharField(max_length=32, blank=True)
    target = models.ForeignKey("self", on_delete=models.PROTECT, null=True, related_name="merged")

    class Meta(Asset.Meta):
        constraints = Asset.Meta.constraints + [
            models.UniqueConstraint(fields=["owner", "number"], name="colony_number"),
            models.CheckConstraint(
                condition=models.Q(ended__gte=models.F("started")), name="colony_dates"
            ),
        ]


class Placement(models.Model):
    colony = models.ForeignKey(Colony, on_delete=models.PROTECT, related_name="history")
    apiary = models.ForeignKey(Apiary, on_delete=models.PROTECT, null=True)
    box = models.ForeignKey(Box, on_delete=models.PROTECT, null=True)
    queen = models.ForeignKey(Queen, on_delete=models.PROTECT, null=True)
    start = models.DateField(null=True)
    end = models.DateField(null=True)
    notes = models.TextField(blank=True)
    recorded = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.CheckConstraint(
                condition=models.Q(end__gte=models.F("start")), name="placement_dates"
            ),
            *[
                models.UniqueConstraint(
                    fields=[field], condition=models.Q(end__isnull=True), name="current_" + field
                )
                for field in ("colony", "queen", "box")
            ],
        ]


class Entry(models.Model):
    colony = models.ForeignKey(Colony, on_delete=models.PROTECT)
    placement = models.ForeignKey(Placement, on_delete=models.PROTECT)
    owner = models.ForeignKey("auth.User", on_delete=models.PROTECT)
    request_id = models.UUIDField()

    date = models.DateField()
    kind = models.CharField(max_length=32)
    values = models.JSONField()
    created = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["owner", "request_id"], name="entry_once"),
        ]


class Task(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4)
    entry = models.ForeignKey(Entry, on_delete=models.PROTECT)
    method = models.CharField(max_length=90)
    task = models.CharField(max_length=160)
    due = models.DateField(null=True)
    previous = models.OneToOneField(
        "self", related_name="following", on_delete=models.PROTECT, null=True
    )
    delay = models.PositiveSmallIntegerField(default=0)
    attempts = models.PositiveSmallIntegerField(default=0)
    notified = models.DateTimeField(null=True)
    done = models.DateField(null=True)
    version = models.PositiveIntegerField(default=0)


class Sensor(models.Model):
    owner = models.ForeignKey("auth.User", on_delete=models.PROTECT)
    entity = models.CharField(max_length=150)
    metric = models.CharField(max_length=30)
    placement = models.ForeignKey(Placement, null=True, on_delete=models.PROTECT)
    bound = models.DateTimeField(null=True)
    version = models.PositiveIntegerField(default=0)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["owner", "entity"], name="one_sensor")]


class Reading(models.Model):
    sensor = models.ForeignKey(Sensor, on_delete=models.PROTECT)
    at = models.DateTimeField()
    value = models.FloatField(null=True)
    quality = models.CharField(max_length=20)
    placement = models.ForeignKey(Placement, null=True, on_delete=models.PROTECT)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["sensor", "at"], name="one_reading")]


class Medicine(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4)
    entry = models.ForeignKey(Entry, on_delete=models.PROTECT)
    previous = models.OneToOneField(
        "self", related_name="revision", null=True, on_delete=models.PROTECT
    )
    created = models.DateTimeField(auto_now_add=True)
    values = models.JSONField()
    until = models.DateField()
    proof = models.BinaryField()
    extension = models.CharField(max_length=5)
    checksum = models.CharField(max_length=64)
    reason = models.CharField(max_length=500, blank=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["entry"], condition=models.Q(previous=None), name="initial_record"
            )
        ]


class Clearance(models.Model):
    record = models.OneToOneField(Medicine, on_delete=models.PROTECT)
    day = models.DateField()
    note = models.CharField(max_length=500)


class HoneyEvent(models.Model):
    owner = models.ForeignKey("auth.User", on_delete=models.PROTECT)
    request_id = models.UUIDField()
    data = models.JSONField()
    placements = models.JSONField(default=list)
    created = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["owner", "request_id"], name="honey_once")]


class LoginWindow(models.Model):
    identity = models.CharField(max_length=64, primary_key=True)
    until = models.DateTimeField(db_index=True)
    failures = models.PositiveSmallIntegerField(default=0)
