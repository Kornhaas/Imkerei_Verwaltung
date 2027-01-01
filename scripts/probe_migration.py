"""Use an separate, temporary database to rehearse the Phase 2 migration."""

import atexit
import os
from uuid import uuid4

import django
from django.db import connection
from django.db.migrations.executor import MigrationExecutor

if os.getenv("PROBE_POSTGRES") != "1":
    os.environ["STANDBUCH_TEST_SQLITE"] = "1"
os.environ["DJANGO_SETTINGS_MODULE"] = "standbuch.settings"
django.setup()
if connection.vendor == "postgresql":
    import psycopg
    from psycopg import sql

    db = connection.settings_dict
    probe = "probe_" + uuid4().hex
    admin = psycopg.connect(
        dbname="postgres",
        host=db["HOST"],
        user=db["USER"],
        password=db["PASSWORD"],
        autocommit=True,
    )
    admin.execute(sql.SQL("CREATE DATABASE {}").format(sql.Identifier(probe)))

    def cleanup():
        connection.close()
        admin.execute(sql.SQL("DROP DATABASE {}").format(sql.Identifier(probe)))
        admin.close()

    atexit.register(cleanup)
    db["NAME"] = probe
    assert connection.settings_dict["NAME"] == probe
else:
    assert connection.settings_dict["NAME"] == ":memory:"
old = [("standbuch", "0001_initial")]
executor = MigrationExecutor(connection)
executor.migrate(old)
apps = executor.loader.project_state(old).apps
for owner in ("eins", "zwei"):
    user = apps.get_model("auth", "User").objects.create(username=owner)
    entry = apps.get_model("standbuch", "Entry").objects.create(
        owner=user,
        hive=4,
        date="2026-01-02",
        kind="inspection",
        values={"Eier": "Ja"},
        request_id=uuid4(),
    )
    apps.get_model("standbuch", "Task").objects.create(
        entry=entry, task="Prüfen", method="Durchsicht", due="2026-01-05"
    )

executor = MigrationExecutor(connection)
latest = executor.loader.graph.leaf_nodes()
executor.migrate(latest)
apps = executor.loader.project_state(latest).apps
assert apps.get_model("standbuch", "Colony").objects.count() == 8
tasks = apps.get_model("standbuch", "Task").objects.all()
assert tasks.count() == 2
for task in tasks:
    e = task.entry
    assert e.owner_id == e.colony.owner_id and e.colony.number == 4
    assert e.placement.colony_id == e.colony_id
    assert e.values == {"Eier": "Ja"} and e.placement.queen_id is None
print("Migration 0001 -> current OK")
