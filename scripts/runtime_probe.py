"""Run only on a fresh CI database after provisioning the runtime role."""

import os
import secrets

import django

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "standbuch.settings")
django.setup()


def probe():
    from uuid import uuid4

    from django.conf import settings
    from django.contrib.auth import get_user_model
    from django.db import connection
    from django.test import Client
    from django.utils.timezone import localdate

    with connection.cursor() as c:
        c.execute("""select current_user,has_table_privilege('standbuch_medicine','DELETE'),
        has_table_privilege('standbuch_honeyevent','UPDATE'),has_table_privilege('auth_user','INSERT'),
        has_schema_privilege('public','CREATE'),has_table_privilege('standbuch_entry','TRUNCATE')""")
        assert c.fetchone() == ("runtime", False, False, False, False, False)
    assert not get_user_model().objects.filter(is_superuser=True).exists()
    client = Client(HTTP_HOST=settings.ALLOWED_HOSTS[0], HTTP_X_FORWARDED_PROTO="https")
    assert client.get("/").status_code == 302
    assert client.login(username="probe", password=os.environ["PROBE_PASSWORD"])
    day = localdate().isoformat()

    def post(url, body):
        return client.post("/api/" + url + "/", body, content_type="application/json")

    assert post(
        "stock", dict(action="colony", date=day, name=secrets.token_hex(8))
    ).status_code in (200, 201)
    assert (
        post(
            "entries",
            dict(hive=1, id=str(uuid4()), date=day, kind="inspection", values={"Eier": "Ja"}),
        ).status_code
        == 201
    )
    assert client.get("/").status_code == 200
    client.logout()
    print("Runtime permissions and secure request probe OK")


if __name__ == "__main__":
    probe()
