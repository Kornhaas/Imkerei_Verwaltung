import json
from datetime import timedelta
from http.client import HTTPException, HTTPSConnection

from django.db import transaction
from django.utils import timezone

from .models import Task


def telegram(token, chat, text):
    connection = HTTPSConnection("api.telegram.org", timeout=10)
    try:
        connection.request(
            "POST",
            f"/bot{token}/sendMessage",
            json.dumps({"chat_id": chat, "text": text}),
            {"Content-Type": "application/json"},
        )
        if json.loads(connection.getresponse().read()).get("ok") is not True:
            raise OSError("Telegram rejected message")
    finally:
        connection.close()


def dispatch(username, send):
    today = timezone.localdate()
    eligible = Task.objects.filter(
        entry__owner__username=username,
        entry__colony__archived=False,
        done=None,
        due__lte=today,
        notified=None,
        attempts__lt=3,
    )
    for pk in eligible.values_list("pk", flat=True):
        with transaction.atomic():
            task = eligible.select_for_update().filter(pk=pk).first()
            if task is None:
                continue
            try:
                send(
                    f"Standbuch · Volk {task.entry.colony.number:02} · Termin {task.due:%d.%m.%Y} · Bitte Planer öffnen."
                )
            except (HTTPException, OSError, ValueError):
                task.attempts += 1
            else:
                task.notified = timezone.now()
            task.save(update_fields=["attempts", "notified"])


def toggle(task, done):
    if task.due is None:
        return False
    next_task = Task.objects.select_for_update().filter(previous=task).first()
    if next_task and next_task.done:
        return False
    task.done = timezone.localdate() if done else None
    task.version += 1
    task.save()
    if next_task:
        next_task.due = task.done + timedelta(days=next_task.delay) if done else None
        next_task.notified = None
        next_task.attempts = 0
        next_task.version += 1
        next_task.save()
    return True
