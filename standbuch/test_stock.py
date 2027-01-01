from uuid import uuid4

from django.contrib.auth import get_user_model
from django.test import TestCase

from .models import Entry


class StockTests(TestCase):
    def setUp(self):
        self.user = get_user_model().objects.create_user("eins")
        self.client.force_login(self.user)

    def send(self, action, status=201, **data):
        response = self.client.post(
            "/api/stock/", {"action": action, **data}, content_type="application/json"
        )
        self.assertEqual(response.status_code, status, response.content[:200])
        return response.json().get("id")

    def read(self):
        return self.client.get("/api/stock/").json()

    def create(self):
        a = self.send("apiary", name="Garten", location="Flur 20")
        b = self.send("box", name="Z1", system="Zander")
        q = self.send("queen", name="Q1", year=2024, origin="Zukauf")
        v = self.send("colony", name="Alpha", date="2025-01-01", apiary=a, box=b, queen=q)
        return a, b, q, v

    def change(self, v, day, status=201, version=1, **data):
        self.send("move", status, id=v, date=day, version=version, **data)

    def record(self, day, number=1, status=201):
        response = self.client.post(
            "/api/entries/",
            dict(id=str(uuid4()), date=day, hive=number, kind="inspection", values={"Eier": "Ja"}),
            content_type="application/json",
        )
        self.assertEqual(response.status_code, status)

    def test_change_and_late_record(self):
        a, b, q, v = self.create()
        self.record("2025-02-01")
        new = self.send("queen", name="Q2", mother=q, year=2025)
        self.change(v, "2025-02-01", queen=new)
        self.record("2025-02-01")
        self.record("2025-01-30")
        entries = Entry.objects.order_by("pk")
        self.assertEqual([str(e.placement.queen_id) for e in entries], [q, new, q])
        self.assertEqual(str(entries.first().colony_id), v)
        self.assertEqual(self.read()["queens"][0]["color"], "Grün")
        self.record("2024-12-31", status=400)

    def test_conflict_and_reuse(self):
        a, b, q, v = self.create()
        for key, value in [("box", b), ("queen", q)]:
            self.send("colony", 409, name="Belegt", date="2025-01-02", **{key: value})
        self.assertEqual(len(self.read()["colonies"]), 1)
        self.change(v, "2025-02-01", box=None, queen=None)
        self.change(v, "2025-03-01", 409, queen=q)
        self.send("colony", 409, name="Überlappung", date="2025-01-31", box=b)
        self.send("colony", name="Frei", date="2025-02-01", box=b, queen=q)

    def test_unlimited_and_archive(self):
        for i in range(6):
            v = self.send("colony", name=f"Volk {i}", date="2025-01-01")
        self.record("2025-05-01", 6)
        self.send("end", id=v, date="2025-06-01", reason="loss", version=1)
        self.record("2025-06-02", 6, 400)
        self.record("2025-04-30", 6)
        self.assertEqual(len(self.read()["colonies"]), 6)
        self.assertEqual(self.read()["colonies"][-1]["reason"], "loss")

    def test_scope_and_validation(self):
        a, b, q, v = self.create()
        self.send("queen", 400, name="Fehler", year=19000)
        self.send("apiary", 409, name="garten")
        self.change(v, "2024-01-01", 409, box=None)
        self.client.force_login(get_user_model().objects.create_user("zwei"))
        self.assertFalse(self.read()["colonies"])
        for key, value in [("box", b), ("apiary", a), ("queen", q), ("parent", v)]:
            self.send("colony", 400, name="Fremd", date="2025-02-01", **{key: value})
        self.change(v, "2025-02-01", 400, box=None)
        self.client.logout()
        self.assertEqual(self.client.get("/api/stock/").status_code, 401)

    def test_split_merge_and_relocation(self):
        a, b, q, v = self.create()
        child = self.send("colony", name="Ableger", origin="split", parent=v, date="2025-03-01")
        new = self.send("apiary", name="Wiese")
        self.change(child, "2025-04-01", apiary=new)
        self.send("end", id=child, date="2025-05-01", version=2, reason="merge", target=v)
        item = self.read()["colonies"][1]
        self.assertEqual(item["parent"], v)
        self.assertEqual(item["target"], v)
        self.assertEqual(item["history"][0]["apiary"], new)

    def test_resource_updates(self):
        a, b, q, v = self.create()
        self.send("edit", kind="apiary", id=a, version=1, name="Wald")
        self.send("edit", 409, kind="apiary", id=a, version=1, name="Alt")
        self.send("archive", 409, kind="box", id=b, version=1)
        self.change(v, "2025-02-01", box=None)
        self.send("archive", kind="box", id=b, version=1)
        self.change(v, "2025-03-01", 400, version=2, box=b)
        self.assertEqual(self.read()["apiaries"][0]["name"], "Wald")
