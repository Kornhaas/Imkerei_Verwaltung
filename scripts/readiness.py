"""Check last real backup and recovery receipts for the running database."""

import json
from datetime import UTC, datetime
from pathlib import PureWindowsPath

from .backup import HOME, live_volume


def assess(repo, volume, saved, verified, now):
    failures = []
    path = PureWindowsPath(repo)
    if not path.drive.startswith("\\\\") or path.drive.startswith(("\\\\?", "\\\\.")):
        failures.append("NAS-Freigabe fehlt")
    for record, label, hours in [(saved, "Sicherung", 2), (verified, "Wiederherstellung", 192)]:
        stamp = datetime.fromisoformat(record["utc"])
        if (
            record.get("volume") != volume
            or not volume
            or PureWindowsPath(record["repository"]) != path
            or not 0 <= (now - stamp).total_seconds() < 3600 * hours
        ):
            failures.append(label + " fehlt, ist zu alt oder gehört zu einer anderen Datenbank")
    return failures


def main():
    def read(name):
        return json.loads((HOME / name).read_text(encoding="utf-8-sig"))

    try:
        problems = assess(
            read("schedule.json")["repository"],
            live_volume(),
            read("last-save.json"),
            read("last-verify.json"),
            datetime.now(UTC),
        )
    except (OSError, ValueError, TypeError, KeyError):
        problems = ["Zeitplan oder Sicherungsnachweise fehlen"]
    if problems:
        raise SystemExit("Keine Freigabe. " + " / ".join(problems))
    print("Sicherungsnachweise aktuell. Manuelle Abnahme laut FREIGABE.md erforderlich.")


if __name__ == "__main__":
    main()
