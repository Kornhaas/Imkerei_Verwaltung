import os
import secrets
from unittest import skipUnless

from django.contrib.auth import get_user_model
from django.contrib.staticfiles.testing import StaticLiveServerTestCase


@skipUnless(os.getenv("BROWSER_TEST") == "1", "Browser test opt-in")
class Journey(StaticLiveServerTestCase):
    def test_mobile(self):
        from playwright.sync_api import sync_playwright

        password = secrets.token_urlsafe(24)
        get_user_model().objects.create_user("tester", password=password)
        with sync_playwright() as pw:
            browser = pw.chromium.launch(channel=os.getenv("PW_CHANNEL"))
            page = browser.new_page(viewport={"width": 375, "height": 812})
            page.set_default_timeout(5000)
            errors = []
            page.on("pageerror", lambda error: errors.append(str(error)))
            page.goto(self.live_server_url)
            page.fill("#id_username", "tester")
            page.fill("#id_password", password)
            page.click("form button")
            page.locator(".card").nth(1).click()
            page.click(".heading button")
            page.locator(".binary button").first.click()
            page.locator("details summary").nth(2).click()
            page.locator("details").nth(2).locator("button").first.click()
            page.locator(".save button").first.click()
            page.locator("#history article").wait_for()
            page.reload()
            page.get_by_role("button", name="Volk 02", exact=True).click()
            self.assertIn("Königin gesehen", page.locator("#history").inner_text())
            page.get_by_role("button", name="Planer", exact=True).click()
            page.locator("#agenda article button").first.click()
            page.get_by_text("Wieder öffnen").wait_for()
            page.reload()
            page.get_by_text("Wieder öffnen").wait_for()
            self.assertFalse(errors)
            browser.close()
