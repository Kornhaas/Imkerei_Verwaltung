from base64 import b64encode
from uuid import uuid4

from django.contrib.auth import get_user_model
from django.test import TestCase

from .medicine import REQUIRED, blocked
from .models import Medicine


class MedicineTests(TestCase):
    def setUp(self):
        self.owner = get_user_model().objects.create_user("eins")
        self.client.force_login(self.owner)
        self.client.post(
            "/api/stock/",
            {"action": "colony", "name": "A", "date": "2024-01-01"},
            content_type="application/json",
        )
        self.key = str(uuid4())
        self.client.post(
            "/api/entries/",
            dict(
                id=self.key, hive=1, date="2025-01-01", kind="treatment", values={"Präparat": "X"}
            ),
            content_type="application/json",
        )
        self.values = {k: "Test" for k in REQUIRED}
        self.values.update(
            {
                "Wartezeit laut Packungsbeilage": "0",
                "Dauer (Tage)": "2",
                "Erwerbsdatum": "2024-12-01",
            }
        )
        self.data = dict(
            entry=self.key,
            values=self.values,
            proof=b64encode(b"%PDF-1.7 test file").decode(),
            until="2025-02-01",
        )

    def send(self, status=201, **changes):
        r = self.client.post(
            "/api/medicines/", self.data | changes, content_type="application/json"
        )
        self.assertEqual(r.status_code, status, r.content[:160])
        return r.json()

    def test_require_proof_and_wait(self):
        self.send(400, proof="bad")
        self.send(400, proof=b64encode(b"<script>").decode())
        self.send(400, values={})
        self.send(400, until="2024-12-01")
        self.send(400, values=self.values | {"Erwerbsdatum": "2026-01-01"})
        self.send(400, values=self.values | {"Wartezeit laut Packungsbeilage": ""})
        self.assertEqual(Medicine.objects.count(), 0)

    def test_archive_correction_and_access(self):
        first = self.send()["id"]
        self.send(409)
        self.send(400, previous=first)
        self.send(previous=first, reason="Nachtrag", values=self.values | {"Präparat": "Y"})
        self.send(409, previous=first, reason="Konflikt")
        r = self.client.get("/api/medicines/").json()
        self.assertEqual(len(r["records"]), 2)
        self.assertEqual(r["records"][0]["previous"], first)
        self.assertEqual(Medicine.objects.get(pk=first).values["Präparat"], "Test")
        path = f"/api/medicines/{first}/"
        self.assertTrue(self.client.get(path)["Content-Disposition"].startswith("attachment"))
        self.client.force_login(get_user_model().objects.create_user("zwei"))
        self.assertEqual(self.client.get(path).status_code, 404)
        self.assertFalse(self.client.get("/api/medicines/").json()["records"])
        self.send(400)

    def test_manual_clearance(self):
        self.assertTrue(blocked(self.owner, 1, "2025-02-10"))
        mid = self.send()["id"]
        self.assertTrue(blocked(self.owner, 1, "2025-02-10"))
        r = self.client.post(
            f"/api/medicines/{mid}/release/",
            {"note": "Angaben geprüft"},
            content_type="application/json",
        )
        self.assertEqual(r.status_code, 201)
        self.assertTrue(blocked(self.owner, 1, "2025-01-02"))
        self.assertFalse(blocked(self.owner, 1, "2099-01-01"))

    def test_database_protects_finalized_evidence(self):
        from django.db import DatabaseError, connection, transaction

        if connection.vendor != "postgresql":
            self.skipTest("Postgres trigger")
        mid = self.send()["id"]
        with self.assertRaises(DatabaseError), transaction.atomic():
            Medicine.objects.filter(pk=mid).update(reason="overwrite")

    def test_self_contained_export(self):
        import io
        import zipfile

        mid = self.send()["id"]
        self.client.post(
            f"/api/medicines/{mid}/release/",
            {"note": "Freigabe <geprüft>"},
            content_type="application/json",
        )
        r = self.client.get("/api/medicines/export/")
        with zipfile.ZipFile(io.BytesIO(b"".join(r.streaming_content))) as z:
            import json

            row = json.loads(z.read("Bestandsbuch.json"))[0]
            self.assertEqual(row["id"], mid)
            self.assertEqual(row["release_note"], "Freigabe <geprüft>")
            self.assertEqual(row["original"]["Präparat"], "X")
            readable = z.read("Bestandsbuch.html").decode()
            self.assertIn("Freigabe &lt;geprüft&gt;", readable)
            self.assertIn(mid + ".pdf", readable)
            self.assertEqual(z.read(mid + ".pdf"), b"%PDF-1.7 test file")
        r.close()

    def test_bad_checksum_stops_export(self):
        from unittest.mock import patch

        self.send()
        with patch("standbuch.medicine.sha256") as digest:
            digest.return_value.hexdigest.return_value = "invalid"
            self.assertEqual(self.client.get("/api/medicines/export/").status_code, 409)
