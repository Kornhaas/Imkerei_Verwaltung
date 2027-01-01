from datetime import timedelta
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.utils import timezone

from .models import Reading
from .sensors import capture, poll


class Sensors(TestCase):
    def setUp(self):
        self.user = get_user_model().objects.create_user("eins")
        self.client.force_login(self.user)
        self.now = timezone.now()
        self.data = {
            "entity_id": "sensor.stock",
            "state": "33200",
            "attributes": {"unit_of_measurement": "g"},
            "last_updated": self.now.isoformat(),
        }

    def ingest(self, **changes):
        return capture(self.user, "weight", self.data | changes)

    def test_ingest(self):
        self.ingest()
        self.ingest()
        self.assertEqual(Reading.objects.get().value, 33.2)
        self.assertIsNone(Reading.objects.get().placement)
        self.assertFalse(self.client.get("/api/sensors/").json()["sensors"][0]["stale"])
        self.client.force_login(get_user_model().objects.create_user("zwei"))
        self.assertFalse(self.client.get("/api/sensors/").json()["sensors"])

    def test_outlier_missing_stale(self):
        capture(
            self.user,
            "temperature",
            self.data
            | {
                "state": "150",
                "attributes": {"unit_of_measurement": "°C"},
                "last_updated": (self.now - timedelta(days=1)).isoformat(),
            },
        )
        item = self.client.get("/api/sensors/").json()["sensors"][0]
        self.assertTrue(item["stale"])
        self.assertIsNone(item["value"])
        self.assertEqual(item["quality"], "range")
        for v in ["NaN", "unavailable", "unknown", "Infinity"]:
            self.assertIsNone(self.ingest(entity_id="sensor.b", state=v).value)

    def test_assignment(self):
        r = self.ingest()
        c = self.client.post(
            "/api/stock/",
            {"action": "colony", "name": "A", "date": "2024-01-01"},
            content_type="application/json",
        ).json()["id"]
        params = {"sensor": str(r.sensor_id), "colony": c, "version": 0}
        for code in [200, 409]:
            self.assertEqual(
                self.client.post(
                    "/api/sensors/", params, content_type="application/json"
                ).status_code,
                code,
            )
        newer = self.ingest(last_updated=(timezone.now() + timedelta(seconds=1)).isoformat())
        self.assertEqual(str(newer.placement.colony_id), c)
        r.refresh_from_db()
        self.assertIsNone(r.placement)

    @patch("standbuch.sensors.HTTPSConnection")
    def test_read_only(self, connection):
        import json

        client = connection.return_value
        client.getresponse.return_value.status = 200
        client.getresponse.return_value.read.return_value = json.dumps(self.data).encode()
        poll(self.user, "https://ha.example.org", "sample", {"sensor.stock": "weight"})
        self.assertEqual(client.request.call_args.args[:2], ("GET", "/api/states/sensor.stock"))
        self.assertEqual(Reading.objects.count(), 1)
        with self.assertRaises(ValueError):
            poll(self.user, "http://invalid", "", {"sensor.stock": "weight"})
        with self.assertRaises(ValueError):
            poll(self.user, "https://ha.example.org", "sample", {"../not-a-sensor": "weight"})

    @patch("standbuch.management.commands.import_sensors.poll", return_value=[])
    def test_import_command(self, fetch):
        import json

        from django.core.management import call_command

        config = dict(
            owner="eins",
            url="https://ha.example.org",
            token="test",
            sensors={"sensor.example": "weight"},
        )
        with patch("pathlib.Path.read_text", return_value=json.dumps(config)):
            call_command("import_sensors")
        fetch.assert_called_once_with(self.user, config["url"], config["token"], config["sensors"])
