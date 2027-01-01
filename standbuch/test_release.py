from datetime import timedelta
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.utils import timezone


class ReleaseTests(TestCase):
    def test_limit_is_shared_between_sessions_and_expires(self):
        get_user_model().objects.create_user("test", password="correct")

        def attempt(pw):
            return self.client.post("/login/", {"username": "test", "password": pw})

        for _ in range(5):
            self.assertEqual(attempt("wrong").status_code, 200)
        self.client.cookies.clear()
        self.assertEqual(attempt("correct").status_code, 429)
        with patch(
            "django.utils.timezone.now", return_value=timezone.now() + timedelta(minutes=16)
        ):
            self.assertEqual(attempt("correct").status_code, 302)

    def test_secure_configuration(self):
        import secrets

        from django.core.exceptions import ImproperlyConfigured

        from .production import secure

        for host in ["*", "https://bad", "localhost", ".example.org", "host:123"]:
            with self.assertRaises(ImproperlyConfigured):
                secure(host, secrets.token_urlsafe(64), "runtime")
        with self.assertRaises(ImproperlyConfigured):
            secure("stand.example.org", "weak", "runtime")
        with self.assertRaises(ImproperlyConfigured):
            secure("stand.example.org", secrets.token_urlsafe(64), "standbuch")
        config = secure("stand.example.org", secrets.token_urlsafe(64), "runtime")
        self.assertTrue(config["SESSION_COOKIE_SECURE"] and config["CSRF_COOKIE_SECURE"])
        self.assertEqual(config["ALLOWED_HOSTS"], ["stand.example.org"])

    def test_profile_not_labelled_test(self):
        self.client.force_login(get_user_model().objects.create_user("abc"))
        with self.settings(SECURE_SSL_REDIRECT=True):
            self.assertNotContains(self.client.get("/", secure=True), "Testserver")
            self.assertNotContains(self.client.get("/login/", secure=True), "Testserver")
