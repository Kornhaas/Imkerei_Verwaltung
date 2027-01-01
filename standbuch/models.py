import uuid

from django.db import models


class Entry(models.Model):
    owner = models.ForeignKey("auth.User", on_delete=models.PROTECT)
    request_id = models.UUIDField()
    hive = models.PositiveSmallIntegerField()
    date = models.DateField()
    kind = models.CharField(max_length=32)
    values = models.JSONField()
    created = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["owner", "request_id"], name="entry_once"),
            models.CheckConstraint(condition=models.Q(hive__range=(1, 4)), name="valid_hive"),
        ]


class Task(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4)
    entry = models.ForeignKey(Entry, on_delete=models.PROTECT)
    method = models.CharField(max_length=90)
    task = models.CharField(max_length=160)
    due = models.DateField()
    done = models.DateField(null=True)
    version = models.PositiveIntegerField(default=0)
