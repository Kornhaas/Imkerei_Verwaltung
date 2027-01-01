import json
import time
from pathlib import Path

from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand

from standbuch.sensors import poll


class Command(BaseCommand):
    def add_arguments(self, parser):
        parser.add_argument("--loop", action="store_true")

    def handle(self, *args, **options):
        config = json.loads(Path("/run/secrets/ha").read_text(encoding="utf-8-sig"))
        owner = get_user_model().objects.get(username=config["owner"], is_active=True)
        while True:
            failed = poll(owner, config["url"], config["token"], config["sensors"])
            self.stdout.write(f"{len(failed)} Sensoren nicht erreichbar.")
            if not options["loop"]:
                break
            time.sleep(300)
