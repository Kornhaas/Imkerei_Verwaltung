from uuid import uuid4

from django.contrib.auth import get_user_model
from django.test import TestCase


class FieldTests(TestCase):
    def setUp(self):
        u = get_user_model().objects.create_user("eins")
        self.client.force_login(u)
        self.client.post(
            "/api/stock/",
            {"action": "colony", "date": "2024-01-01", "name": "A"},
            content_type="application/json",
        )

    def test_conflict_and_replay(self):
        r = self.client.get("/api/field/")
        self.assertEqual(r.status_code, 200)
        c = r.json()["colonies"][0]
        self.assertNotIn("notes", c)
        payload = dict(
            hive=c["number"],
            id=str(uuid4()),
            date="2026-01-01",
            kind="inspection",
            values={"Eier": "Nein"},
            context=c,
        )

        def submit():
            return self.client.post(
                "/api/entries/", payload, content_type="application/json"
            ).status_code

        self.assertEqual(submit(), 201)
        box = self.client.post(
            "/api/stock/", {"action": "box", "name": "Z1"}, content_type="application/json"
        ).json()["id"]
        self.client.post(
            "/api/stock/",
            {"action": "move", "date": "2026-01-01", "box": box, "id": c["id"], "version": 1},
            content_type="application/json",
        )
        self.assertEqual(submit(), 200)
        payload["id"] = str(uuid4())
        self.assertEqual(submit(), 409)
        del payload["context"]
        payload["expected"] = {"id": c["id"], "version": 1}
        self.assertEqual(submit(), 409)
        payload["expected"]["version"] = 2
        self.assertEqual(submit(), 201)
        self.client.logout()
        self.assertEqual(self.client.get("/api/field/").status_code, 401)

    def test_offline_static_only(self):
        self.client.logout()
        self.assertEqual(self.client.get("/sw.js").status_code, 200)
        self.assertNotContains(self.client.get("/feld/"), "csrfmiddlewaretoken")
