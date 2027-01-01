from uuid import uuid4

from django.contrib.auth import get_user_model
from django.test import TestCase


class HoneyTests(TestCase):
    def setUp(self):
        self.user = get_user_model().objects.create_user("eins")
        self.client.force_login(self.user)
        for i in range(4):
            self.client.post(
                "/api/stock/",
                {"action": "colony", "name": str(i), "date": "2024-01-01"},
                content_type="application/json",
            )
        self.post("harvest", "S01", grams=24000, hives=[1, 2], variety="Frühtracht")
        self.post("harvest", "S02", grams=8000, hives=[3], variety="Spättracht")

    def post(self, action, code, status=201, **args):
        data = {
            "date": "2025-06-01",
            "request": str(uuid4()),
            "action": action,
            "code": code,
            **args,
        }
        r = self.client.post("/api/honey/", data, content_type="application/json")
        self.assertEqual(r.status_code, status, r.content[:180])
        return r.json()

    def read(self):
        return self.client.get("/api/honey/").json()

    def mix(self):
        for i, src, n in [(1, "S01", 14000), (2, "S01", 10000), (3, "S02", 8000)]:
            self.post("bulk", f"F0{i}", bucket=f"E0{i}", sources={src: n})
        self.post("bulk", "M01", bucket="M", sources={"F01": 6000, "F03": 4000})
        self.post(
            "fill",
            "L-27-001",
            sources={"M01": 9700},
            count=19,
            size=500,
            loss=200,
            note="Rest im Sieb",
            mhd="2027-01-01",
            price=800,
        )

    def test_biotechnical_action_without_drug_record(self):
        from datetime import date

        from .models import Task

        payload = dict(id=str(uuid4()), date="2025-05-01", kind="biotech", hive=1)

        def post(**fields):
            return self.client.post(
                "/api/entries/", payload | dict(values=fields), content_type="application/json"
            ).status_code

        for bad in [
            {"Methode": "Schwammtuch"},
            {"Methode": "Königin käfigen", "Präparat": "X"},
            {"Methode": "Totale Brutentnahme", "Folgetermin": "0"},
        ]:
            self.assertEqual(post(**bad), 400)
        for status in [201, 200]:
            self.assertEqual(post(Methode="Königin käfigen", Folgetermin="3"), status)
        self.assertEqual(Task.objects.get().due, date(2025, 5, 4))
        self.assertFalse(self.read()["lots"]["S01"]["blocked"])
        self.assertFalse(self.client.get("/api/medicines/").json()["records"])

    def test_trace_and_balance(self):
        self.mix()
        code = "L-27-001"
        self.post("stock", code, count=11)
        self.post("sale", code, count=6, note="Laden")
        self.post("sale", code, count=5)
        s = self.read()
        lots = s["lots"]
        self.assertEqual(sum(r["remaining"] for r in lots.values()), 22300)
        self.assertEqual(lots[code]["hives"], [1, 2, 3])
        self.assertEqual(lots[code]["store"], 8)
        self.assertEqual(lots[code]["shelf"], 0)
        self.assertEqual(s["sales"], 8800)
        self.assertIn("L-27-001", lots["S01"]["descendants"])
        self.assertNotIn("F03", lots["S01"]["descendants"])
        self.post("block", "S01", note="Prüfung")
        self.post("stock", code, 409, count=1)
        self.assertFalse(self.read()["lots"]["F03"]["blocked"])

    def test_dedup_and_overdraft(self):
        key = str(uuid4())
        self.post("bulk", "F01", sources={"S01": 24000}, bucket="E1", request=key)
        self.post("bulk", "F01", 200, sources={"S01": 24000}, bucket="E1", request=key)
        self.post("bulk", "F01", 409, sources={"S01": 2}, bucket="E1", request=key)
        self.post("bulk", "F02", 409, sources={"S01": 1}, bucket="E2")
        self.post("bulk", "F02", 409, sources={"S02": 1}, bucket="E1")
        self.post("bulk", "F02", 400, sources={"S02": -1}, bucket="E2")
        self.assertEqual(self.read()["lots"]["S02"]["remaining"], 8000)

    def test_count_is_not_sale(self):
        self.mix()
        code = "L-27-001"
        self.post("stock", code, count=4)
        self.post("count", code, count=2)
        self.post("sale", code, 409, count=3)
        s = self.read()
        self.assertEqual(s["sales"], 0)
        self.assertEqual(s["lots"][code]["difference"], -2)
        self.client.force_login(get_user_model().objects.create_user("zwei"))
        self.assertFalse(self.read()["lots"])

    def test_hold_after_late_entry(self):
        self.mix()
        self.client.post(
            "/api/entries/",
            {
                "id": str(uuid4()),
                "hive": 1,
                "kind": "treatment",
                "date": "2025-05-01",
                "values": {"Präparat": "X"},
            },
            content_type="application/json",
        )
        self.assertTrue(self.read()["lots"]["M01"]["blocked"])
        self.post("stock", "L-27-001", 409, count=1)
        self.post("harvest", "S03", grams=2000, hives=[4], variety="Sommer")
        self.assertFalse(self.read()["lots"]["S03"]["blocked"])

    def test_reject_bad_water_and_date(self):
        for value in [-1, 101, True, "abc"]:
            self.post("harvest", "S03", 400, grams=250, hives=[1], variety="A", water=value)
        self.post("bulk", "F01", 409, bucket="B", sources={"S01": 200}, date="2024-06-01")

    def test_match_opening_to_filled_lot_without_double_count(self):
        self.post("opening", "ALT", count=2, size=500, price=750, variety="Frühtracht")
        self.post("sale", "ALT", 409, count=1)
        self.post(
            "fill", "LOS", sources={"S01": 1500}, size=500, count=3, price=750, mhd="2030-01-01"
        )
        self.post("match", "ALT", 409, count=3, target="LOS", note="Beleg")
        self.post("match", "ALT", count=2, target="LOS", note="Beleg")
        lots = self.read()["lots"]
        self.assertEqual(
            (lots["ALT"]["shelf"], lots["LOS"]["shelf"], lots["LOS"]["store"]), (0, 2, 1)
        )
        self.post("sale", "LOS", count=1)
        self.assertEqual(self.read()["sales"], 750)

    def test_move_before_recorded_harvest_fails(self):
        colony = self.client.get("/api/stock/").json()["colonies"][0]
        box = self.client.post(
            "/api/stock/", dict(action="box", name="A"), content_type="application/json"
        ).json()["id"]
        r = self.client.post(
            "/api/stock/",
            dict(
                action="move",
                box=box,
                id=colony["id"],
                version=colony["version"],
                date="2025-05-01",
            ),
            content_type="application/json",
        )
        self.assertEqual(r.status_code, 409)

    def test_print_and_export(self):
        import io
        import json
        import zipfile

        self.mix()
        self.post("harvest", "S03", grams=1000, hives=[4], water=17.2, variety="Wald")
        self.post(
            "fill",
            "L02",
            sources={"S03": 1000},
            count=2,
            size=500,
            mhd="2027-01-01",
            price=750,
            labels="QE-1 bis QE-2",
        )
        self.post("block", "S01", note="<Sperre>")
        url = "/honigbuch/"
        r = self.client.get(url)
        self.assertContains(r, "24000 g", count=1)
        for label in [
            "S01, S02",
            "17,2 %",
            "QE-1 bis QE-2",
            "Rest im Sieb",
            "&lt;Sperre&gt;",
            "Gesperrt",
            "19 × 500 g",
            "01.01.2027",
        ]:
            self.assertContains(r, label)
        self.assertIn("no-store", r["Cache-Control"])
        out = self.client.get(url + "export/")
        with zipfile.ZipFile(io.BytesIO(out.content)) as z:
            self.assertIn("Honigbuch.html", z.namelist())
            self.assertEqual(json.loads(z.read("Honigbuch.json"))["events"], self.read()["events"])
        self.client.force_login(get_user_model().objects.create_user("zwei"))
        self.assertNotContains(self.client.get(url), "S01")
        self.client.logout()
        for path in [url, url + "export/"]:
            self.assertEqual(self.client.get(path).status_code, 302)
