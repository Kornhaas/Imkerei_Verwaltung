import os
import time
from functools import partial
from pathlib import Path

from django.core.management.base import BaseCommand, CommandError
from django.utils import timezone

from standbuch.reminders import dispatch, telegram


class Command(BaseCommand):
    help = "Opt-in private Telegram reminders. Defaults to no delivery."

    def add_arguments(self, parser):
        parser.add_argument("--loop", action="store_true")

    def handle(self, *args, **options):
        if os.getenv("TELEGRAM_ENABLED") != "yes":
            self.stdout.write("Versand deaktiviert")
            return
        user = os.environ["TELEGRAM_OWNER"]
        chat = os.environ["TELEGRAM_CHAT"]
        token = Path("/run/secrets/telegram").read_text().strip()
        if not user or not token or not chat.isdecimal():
            raise CommandError("Privates Ziel und Bot-Token erforderlich")
        while True:
            if timezone.localtime().hour >= 8:
                dispatch(user, partial(telegram, token, chat))
            if not options["loop"]:
                return
            time.sleep(300)
