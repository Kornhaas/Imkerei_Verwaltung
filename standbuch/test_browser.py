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
        self.client.login(username="tester", password=password)
        for n in range(1, 5):
            self.client.post(
                "/api/stock/",
                {"action": "colony", "name": f"Volk {n:02}", "date": "2025-01-01"},
                content_type="application/json",
            )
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
            page.get_by_role("button", name="Stammdaten").click()
            page.get_by_role("button", name="Stände", exact=True).click()
            page.get_by_role("button", name="+ Stand").click()
            page.get_by_label("Bezeichnung").fill("Testwiese")
            page.get_by_role("button", name="Speichern", exact=True).click()
            page.get_by_role("heading", name="Testwiese").wait_for()
            page.locator("#view").get_by_role("button", name="Völker", exact=True).click()
            page.get_by_role("button", name="+ Volk").click()
            page.get_by_label("Bezeichnung").fill("Neues Volk")
            page.locator("select[name=apiary]").select_option(label="Testwiese")
            page.get_by_role("button", name="Speichern", exact=True).click()
            page.get_by_role("heading", name="Neues Volk").wait_for()
            page.get_by_role("button", name="Völkerkontrolle").click()
            page.get_by_role("button", name="Volk 05").click()
            self.assertIn("Testwiese", page.locator(".stock").inner_text())
            page.get_by_role("button", name="Honigbuch").click()
            page.get_by_role("button", name="Schleuderung", exact=True).click()
            page.fill("[name=code]", "s01")
            page.fill("[name=variety]", "Wald")
            page.fill("[name=grams]", "1000")
            page.get_by_role("button", name="Buchen").click()
            page.get_by_text("S01 · Wald · 1000 g").wait_for()
            page.get_by_role("button", name="Abfüllen", exact=True).click()
            page.fill("[name=code]", "L01")
            page.fill("[name=mhd]", "2035-01-01")
            page.fill("[name=count]", "2")
            page.fill("[name=price]", "800")
            page.fill("[data-source=S01]", "1000")
            page.get_by_role("button", name="Buchen").click()
            page.get_by_text("L01 · Wald · 2 Lager", exact=False).wait_for()
            page.get_by_role("button", name="Häuschen").click()
            page.get_by_role("button", name="Nachfüllen").click()
            page.fill("[name=count]", "2")
            page.get_by_role("button", name="Buchen").click()
            page.get_by_text("2 Gläser im Häuschen").wait_for()
            page.goto(self.live_server_url + "/feld/")
            page.get_by_text("bitte online vorbereiten", exact=False).wait_for()
            page.click("#prepare")
            page.get_by_role("button", name="Volk 1", exact=True).wait_for()
            page.context.set_offline(True)
            page.reload()
            page.fill("textarea", "Feldtest")
            page.get_by_role("button", name="Lokal speichern").click()
            page.get_by_text("Synchronisieren (1)").wait_for()
            page.reload()
            page.locator("#queue").get_by_text("Feldtest", exact=False).wait_for()
            page.context.set_offline(False)
            page.click("#sync")
            page.get_by_text("Synchronisieren (0)").wait_for()
            self.assertFalse(errors)
            browser.close()
