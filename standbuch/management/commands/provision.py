import os

from django.core.management.base import BaseCommand, CommandError
from django.db import connection, transaction
from psycopg import sql


class Command(BaseCommand):
    help = "Provision the restricted runtime role on a dedicated Standbuch cluster."

    @transaction.atomic
    def handle(self, *args, **kwargs):
        password = os.environ["RUNTIME_PASSWORD"]
        if len(password) < 32 or password == os.environ["POSTGRES_PASSWORD"]:
            raise CommandError("Separate random runtime password required")
        with connection.cursor() as c:
            c.execute(
                "SELECT rolsuper,rolcreaterole,rolcreatedb,rolreplication,rolbypassrls FROM pg_roles WHERE rolname='runtime'"
            )
            current = c.fetchone()
            if current is None:
                c.execute("CREATE ROLE runtime LOGIN")
            elif any(current):
                raise CommandError("Unexpected privileged role")
            encrypted = connection.connection.pgconn.encrypt_password(
                password.encode(), b"runtime", b"scram-sha-256"
            ).decode()
            c.execute(sql.SQL("ALTER ROLE runtime PASSWORD {}").format(sql.Literal(encrypted)))
            c.execute("""
            REVOKE ALL ON ALL TABLES IN SCHEMA public FROM runtime;
            REVOKE CREATE ON SCHEMA public FROM PUBLIC;
            GRANT USAGE ON SCHEMA public TO runtime;
            GRANT USAGE ON ALL SEQUENCES IN SCHEMA public TO runtime;
            GRANT SELECT, UPDATE(last_login) ON auth_user TO runtime;
            GRANT SELECT, INSERT, UPDATE, DELETE ON django_session,standbuch_loginwindow TO runtime;
            GRANT SELECT, INSERT, UPDATE ON standbuch_apiary,standbuch_box,standbuch_queen,
            standbuch_colony,standbuch_placement,standbuch_task,standbuch_sensor TO runtime;
            GRANT SELECT, INSERT ON standbuch_entry,standbuch_reading,standbuch_medicine,
            standbuch_clearance,standbuch_honeyevent TO runtime;
            GRANT SELECT ON django_migrations TO runtime;
            """)
