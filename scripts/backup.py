"""Encrypted pg_dump streaming and isolated recovery for Standbuch."""

import argparse
import json
import os
import re
import secrets
import subprocess  # noqa: S404
import time
from datetime import UTC, datetime
from pathlib import Path
from uuid import uuid4

ROOT = Path(__file__).resolve().parents[1]
HOME = Path(os.environ.get("LOCALAPPDATA", Path.home())) / "Standbuch"
TAG = "standbuch-postgres"
FILE = "standbuch.dump"


def config(repository, key):
    path = repository.resolve()
    if (
        not repository.is_absolute()
        or path.is_relative_to(ROOT)
        or key.resolve().is_relative_to(path)
        or any(p.lower().startswith("onedrive") for p in path.parts)
    ):
        raise ValueError("Separate absolute backup location required")
    return [os.environ.get("RESTIC_BIN", "restic"), "-r", str(path), "--password-file", str(key)]


def backup_args(env):
    return [
        "backup",
        "--tag",
        TAG,
        "--stdin-filename",
        FILE,
        "--stdin-from-command",
        "--",
        "docker",
        "compose",
        "--env-file",
        str(env),
        "-f",
        str(ROOT / "compose.server.yaml"),
        "exec",
        "-T",
        "db",
        "pg_dump",
        "-U",
        "standbuch",
        "--format=custom",
        "standbuch",
    ]


def restore_args(target):
    if not re.fullmatch("standbuch-probe-[a-f0-9]{32}", target):
        raise ValueError("Isolated recovery only")
    return [
        "docker",
        "exec",
        "-i",
        target,
        "pg_restore",
        "-U",
        "standbuch",
        "--no-owner",
        "--no-acl",
        "--exit-on-error",
        "-d",
        "standbuch",
    ]


def run(*args, **kwargs):
    return subprocess.run(list(args), check=True, **kwargs)  # noqa: S603


def probe(repo, snapshot, keep=False):
    name = "standbuch-probe-" + uuid4().hex
    image = run(
        "docker",
        "compose",
        "--env-file",
        str(HOME / "server.env"),
        "-f",
        str(ROOT / "compose.server.yaml"),
        "config",
        "--images",
        "db",
        capture_output=True,
        text=True,
    ).stdout.strip()
    if not image.startswith("postgres:"):
        raise ValueError("Unexpected database image")
    run(
        "docker",
        "run",
        "-d",
        "--rm",
        "--network",
        "none",
        "--name",
        name,
        "-e",
        "POSTGRES_USER=standbuch",
        "--env-file",
        str(HOME / "server.env"),
        *(["-v", name + ":/var/lib/postgresql/data"] if keep else []),
        image,
    )
    try:
        for _ in range(60):
            try:
                run(
                    "docker",
                    "exec",
                    name,
                    "pg_isready",
                    "-U",
                    "standbuch",
                    "-h",
                    "127.0.0.1",
                    capture_output=True,
                )
                break
            except subprocess.CalledProcessError:
                time.sleep(1)
        else:
            raise TimeoutError("Restore database unavailable")
        with subprocess.Popen(  # noqa: S603
            [*repo, "dump", snapshot, "/" + FILE], stdout=subprocess.PIPE
        ) as stream:
            run(*restore_args(name), stdin=stream.stdout)
            if stream.wait() != 0:
                raise RuntimeError("Backup read failed")
        run(
            "docker",
            "exec",
            name,
            "psql",
            "-U",
            "standbuch",
            "-v",
            "ON_ERROR_STOP=1",
            "-c",
            "SELECT (SELECT count(*) FROM auth_user) users, (SELECT count(*) FROM django_migrations) migrations, (SELECT count(*) FROM standbuch_entry) entries, (SELECT count(*) FROM standbuch_task) tasks",
        )
        run(
            "docker",
            "exec",
            name,
            "psql",
            "-U",
            "standbuch",
            "-v",
            "ON_ERROR_STOP=1",
            "-c",
            """DO $$ BEGIN
        IF to_regclass('standbuch_medicine') IS NOT NULL THEN
          IF EXISTS (SELECT FROM standbuch_medicine WHERE encode(sha256(proof),'hex') <> checksum)
          THEN RAISE EXCEPTION 'Invalid proof'; END IF;
        END IF; END $$;""",
        )
        if keep:
            print("Recovered volume:", name)
    finally:
        run("docker", "stop", "-t", "2", name)


def live_volume():
    cid = run(
        "docker",
        "compose",
        "--env-file",
        str(HOME / "server.env"),
        "-f",
        str(ROOT / "compose.server.yaml"),
        "ps",
        "-q",
        "db",
        capture_output=True,
        text=True,
    ).stdout.strip()
    if not re.fullmatch("[0-9a-f]{12,64}", cid):
        raise ValueError("Database not running")
    mounts = json.loads(
        run(
            "docker", "inspect", "--format", "{{json .Mounts}}", cid, capture_output=True, text=True
        ).stdout
    )
    return next(
        m["Name"]
        for m in mounts
        if m["Destination"] == "/var/lib/postgresql/data" and m["Type"] == "volume"
    )


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("action", choices=["init", "save", "verify", "recover", "list", "rotate"])
    parser.add_argument("--snapshot", default="latest")
    parser.add_argument("--scheduled", action="store_true")
    args = parser.parse_args()
    if args.scheduled:
        schedule = json.loads((HOME / "schedule.json").read_text(encoding="utf-8-sig"))
        os.environ["RESTIC_BIN"] = schedule["restic"]
        os.environ["STANDBUCH_BACKUP"] = schedule["repository"]
    key = HOME / "restic.key"
    repo = config(Path(os.environ["STANDBUCH_BACKUP"]), key)
    if args.action == "init":
        if not key.exists():
            with key.open("x", encoding="ascii") as f:
                f.write(secrets.token_urlsafe(48))
        run(*repo, "init")
    elif args.action == "save":
        volume = live_volume()
        run(*repo, "backup", "--tag", "volume:" + volume, *backup_args(HOME / "server.env")[1:])
        if volume != live_volume():
            raise ValueError("Volume changed during backup")
    elif args.action == "list":
        run(*repo, "snapshots", "--tag", TAG)
    elif args.action == "rotate":
        run(
            *repo,
            "forget",
            "--tag",
            TAG,
            "--keep-hourly",
            "48",
            "--keep-daily",
            "30",
            "--keep-monthly",
            "12",
            "--dry-run",
        )
    else:
        run(*repo, "check", "--read-data")
        snapshots = json.loads(
            run(*repo, "snapshots", "--tag", TAG, "--json", capture_output=True).stdout
        )
        if not snapshots:
            raise ValueError("No matching backup")
        snapshot = (
            max(snapshots, key=lambda x: x["time"])["id"]
            if args.snapshot == "latest"
            else args.snapshot
        )
        if not any(item["id"] == snapshot for item in snapshots):
            raise ValueError("Unknown snapshot")
        probe(repo, snapshot, args.action == "recover")
        item = next(i for i in snapshots if i["id"] == snapshot)
        volume = next((tag[7:] for tag in item.get("tags", []) if tag.startswith("volume:")), None)
        if (
            args.snapshot != "latest"
            or (datetime.now(UTC) - datetime.fromisoformat(item["time"])).total_seconds() > 7200
        ):
            return
    if args.action in ("save", "verify"):
        (HOME / f"last-{args.action}.json").write_text(
            json.dumps(
                {"utc": datetime.now(UTC).isoformat(), "repository": repo[2], "volume": volume}
            ),
            encoding="utf-8",
        )


if __name__ == "__main__":
    main()
