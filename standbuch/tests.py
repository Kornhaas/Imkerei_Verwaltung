from datetime import date
from uuid import uuid4

from django.contrib.auth import get_user_model
from django.test import Client, SimpleTestCase, TestCase

from .domain import follow_up
from .models import Entry, Task


class CalendarTests(SimpleTestCase):
    def test_calendar_boundaries(self):
        for start, days, end in [
            ("2028-02-28", 1, "2028-02-29"),
            ("2026-12-30", 3, "2027-01-02"),
            ("2027-03-27", 1, "2027-03-28"),
        ]:
            self.assertEqual(follow_up(date.fromisoformat(start), days), date.fromisoformat(end))

    def test_invalid_interval(self):
        for n in [-1, True, 0, "3", 3660]:
            with self.assertRaises(ValueError):
                follow_up(date.today(), n)


class JournalTests(TestCase):
    def setUp(self):
        self.user = get_user_model().objects.create_user("eins")
        self.client.force_login(self.user)
        for n in range(1, 5):
            self.client.post(
                "/api/stock/",
                {"action": "colony", "name": f"Volk {n:02}", "date": "2025-01-01"},
                content_type="application/json",
            )
        self.data = dict(
            id=str(uuid4()),
            hive=1,
            kind="inspection",
            date="2026-12-30",
            values={"Eier": "Nein", "In Tagen": "3"},
        )

    def send(self, **changes):
        return self.client.post(
            "/api/entries/", self.data | changes, content_type="application/json"
        )

    def test_atomic_follow_up(self):
        self.assertEqual(self.send().status_code, 201)
        state = self.client.get("/api/state/").json()
        self.assertEqual(state["entries"][0]["values"]["Eier"], "Nein")
        self.assertNotIn("Schwarmzellen", state["entries"][0]["values"])
        self.assertEqual(state["tasks"][0]["due"], "2027-01-02")
        self.assertEqual(Task.objects.get().entry, Entry.objects.get())

    def test_replay(self):
        self.send()
        self.assertEqual(self.send().status_code, 200)
        self.assertEqual(self.send(hive=2).status_code, 409)
        self.assertEqual(Task.objects.count(), 1)
        self.assertEqual(Entry.objects.count(), 1)

    def test_validation(self):
        for changes in [
            dict(hive=0),
            dict(hive=True),
            dict(hive=5),
            dict(date="2026-02-30"),
            dict(kind="fake"),
            dict(values={}),
            dict(values={"In Tagen": "-1"}),
            dict(values={"Stärke": "7"}),
            dict(id="x"),
        ]:
            self.assertEqual(self.send(**changes).status_code, 400, changes)
        self.assertFalse(Entry.objects.exists())

    def test_access(self):
        self.send()
        other = Client()
        self.assertEqual(other.get("/api/state/").status_code, 401)
        self.assertEqual(other.post("/api/entries/").status_code, 401)
        other.force_login(get_user_model().objects.create_user("zwei"))
        self.assertEqual(other.get("/api/state/").json(), dict(entries=[], tasks=[]))
        csrf = Client(enforce_csrf_checks=True)
        csrf.force_login(self.user)
        self.assertEqual(csrf.post("/api/entries/").status_code, 403)

    def test_task_version(self):
        self.send()
        path = f"/api/tasks/{Task.objects.get().pk}/"
        payload = {"version": 0, "done": True}
        other = Client()
        other.force_login(get_user_model().objects.create_user("drei"))
        for client, code in [(other, 404), (self.client, 200), (self.client, 409)]:
            self.assertEqual(
                client.post(path, payload, content_type="application/json").status_code, code
            )
        self.assertTrue(Task.objects.get().done)

    def test_manual_plan(self):
        self.assertEqual(
            self.send(
                kind="plan",
                values={
                    "method": "Kontrolle",
                    "steps": [{"days": 3, "task": "Prüfen"}, {"days": 5, "task": "Notieren"}],
                },
            ).status_code,
            201,
        )
        self.assertEqual(Task.objects.count(), 2)
        self.assertEqual(
            self.send(
                id=str(uuid4()),
                kind="plan",
                values={
                    "method": "a",
                    "steps": [{"days": 1, "task": "gut"}, {"days": -1, "task": "Fehler"}],
                },
            ).status_code,
            400,
        )
        self.assertEqual(Task.objects.count(), 2)
