from datetime import timedelta
from unittest.mock import Mock, patch
from uuid import uuid4

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.utils import timezone

from .models import Task
from .reminders import dispatch, telegram


class PlannerTests(TestCase):
    def setUp(self):
        self.user = get_user_model().objects.create_user("eins")
        self.client.force_login(self.user)
        self.client.post(
            "/api/stock/",
            {"action": "colony", "name": "A", "date": "2024-01-01"},
            content_type="application/json",
        )
        self.steps = [dict(task="A", days=1), dict(task="B", days=3, after=True)]
        self.plan()

    def plan(self):
        return self.client.post(
            "/api/entries/",
            dict(
                id=str(uuid4()),
                date="2025-01-01",
                hive=1,
                kind="plan",
                values={"method": "Käfigen", "steps": self.steps},
            ),
            content_type="application/json",
        )

    def toggle(self, t):
        return self.client.post(
            f"/api/tasks/{t.pk}/",
            {"version": t.version, "done": not t.done},
            content_type="application/json",
        ).status_code

    def test_wait_for_completion(self):
        a, b = Task.objects.get(task="A"), Task.objects.get(task="B")
        self.assertIsNone(b.due)
        self.assertEqual(self.toggle(b), 409)
        self.assertEqual(self.toggle(a), 200)
        b.refresh_from_db()
        self.assertEqual(b.due, timezone.localdate() + timedelta(days=3))
        a.refresh_from_db()
        self.assertEqual(self.toggle(a), 200)
        b.refresh_from_db()
        self.assertIsNone(b.due)
        self.toggle(a)  # stale version
        a.refresh_from_db()
        self.toggle(a)
        b.refresh_from_db()
        self.toggle(b)
        a.refresh_from_db()
        self.assertEqual(self.toggle(a), 409)

    def test_no_first_dependency(self):
        self.steps[0]["after"] = True
        self.assertEqual(self.plan().status_code, 400)

    def test_delivery_is_scoped_and_not_repeated(self):
        send = Mock()
        dispatch("other", send)
        send.assert_not_called()
        dispatch("eins", send)
        dispatch("eins", send)
        send.assert_called_once()
        self.assertNotIn("Käfigen", send.call_args.args[0])

    def test_retry_limit(self):
        send = Mock(side_effect=OSError())
        for _ in range(6):
            dispatch("eins", send)
        self.assertEqual(send.call_count, 3)

    @patch("standbuch.reminders.HTTPSConnection")
    def test_telegram(self, con):
        response = con.return_value.getresponse.return_value
        response.read.return_value = b'{"ok":true}'
        telegram("test", "123", "Beispiel")
        response.read.return_value = b'{"ok":false}'
        with self.assertRaises(OSError):
            telegram("test", "123", "Beispiel")

    def test_command_is_opt_in(self):
        from django.core.management import CommandError, call_command

        with (
            patch.dict("os.environ", {"TELEGRAM_ENABLED": "no"}),
            patch("standbuch.management.commands.reminders.dispatch") as send,
        ):
            call_command("reminders")
            send.assert_not_called()
        env = {"TELEGRAM_ENABLED": "yes", "TELEGRAM_OWNER": "eins", "TELEGRAM_CHAT": "-123"}
        with patch.dict("os.environ", env), patch("pathlib.Path.read_text", return_value="example"):
            with self.assertRaises(CommandError):
                call_command("reminders")
            with (
                patch.dict("os.environ", {"TELEGRAM_CHAT": "123"}),
                patch("standbuch.management.commands.reminders.dispatch") as send,
                patch("standbuch.management.commands.reminders.timezone.localtime") as clock,
            ):
                clock.return_value.hour = 9
                call_command("reminders")
                send.assert_called_once()
