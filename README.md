# Standbuch

**Am Stand** öffnet die mobile Durchsicht unter `/feld/`. Auf einem privaten Gerät mit Bildschirmsperre online anmelden und vor jedem Besuch „Offline vorbereiten“ wählen. Zuerst eine Probe im Flugmodus durchführen. Nur die Feldansicht arbeitet offline. Die App speichert Zuordnungen und offene Durchsichten lokal ohne eigene Verschlüsselung, auch nach Abmeldung. Websitedaten können vom Browser gelöscht werden. Nach dem Besuch anmelden, synchronisieren und die Bestätigung prüfen. Bei Konflikten den offenen Eintrag mit dem Verlauf vergleichen, gegebenenfalls manuell nachtragen und erst danach lokal entfernen. Bei Gerätewechsel auch die Zuordnungen entfernen.

Den NFC-Link in den Stammdaten der Beute als URL auf einen Tag schreiben. Dafür eine feste HTTPS-Adresse verwenden. Vor jeder Buchung die Volksnummer kontrollieren. Für Diktat nutzt die App lokale Spracherkennung, sofern verfügbar. Beim separaten Tastaturdiktat gelten die Datenschutz-Einstellungen des Betriebssystems.

Selbst gehostete Imkereiverwaltung im Aufbau. [Ziel und Abnahmekriterien](ZIEL.md) · [Bedienkonzept](Bedienkonzept.md) · [Sicherheit](SECURITY.md)

## Lokal starten

Docker Desktop mit Linux-Containern und PowerShell. Zwei voneinander getrennte Anwendungen.

- **Vorschau** mit `docker compose up -d --build` unter http://127.0.0.1:18764. Nur Stockkarten und Aufgaben bleiben in diesem Browser erhalten.
- **Testserver** mit `./scripts/init.ps1` unter http://127.0.0.1:18765. Das Skript erzeugt einmalig Schlüssel außerhalb des Projekts im Windows-Benutzerprofil. Beim ersten Start ein persönliches Testkonto einrichten.

```powershell
$cfg = Join-Path $env:LOCALAPPDATA 'Standbuch/server.env'
docker compose --env-file $cfg -f compose.server.yaml exec web python manage.py createsuperuser
```

Entwicklung nur mit Testdaten. Die Datenbank liegt im benannten Volume. Ein Containerneustart löscht sie nicht. Kein automatischer Import aus der Vorschau. Die Serverfassung speichert Durchsichten, Maßnahmen, Aufgabenstatus, Stockkarten und Buchentwürfe je Konto. Das Verkaufshäuschen führt ein Bewegungsjournal. Waagen und Klima benötigen eine Zuordnung. Die statische Vorschau bleibt eine Simulation.

## Architektur und Grenzen

Ein Django-Prozessverbund übernimmt Anmeldung, CSRF-Schutz und JSON-Endpunkte. PostgreSQL ist die gemeinsame Datenquelle. Ein Journaleintrag enthält typisierte Metadaten und die variablen Felder des Prototyps als JSON. Aufgabe und Auslöser werden in einer Transaktion gespeichert. Pro Konto und Anfrage-ID wird nur ein Eintrag angenommen. Änderungen am Aufgabenstatus erfordern die aktuelle Version. Bei Ausfall wird kein erfolgreicher Abschluss vorgetäuscht.

Kein öffentlicher Internetbetrieb und kein zertifiziertes Archiv. [Sicherung und Restore](BACKUP.md) und [Produktionsprofil](FREIGABE.md) separat einrichten. NAS-Restore, TLS, Betrieb ohne Benutzeranmeldung und physische iPhone-Tests sind offene Freigabekriterien. Unter **Stammdaten** lassen sich Stände, Beuten, Königinnen und beliebig viele Völker verwalten. Neue Konten beginnen leer. Die Migration 0003 überträgt für bestehende Konten die vier bisherigen Plätze samt Journal. Der Beginn und die Zuordnungen bleiben zunächst unbekannt. Vor dem Update einen wiederherstellbaren Dump erstellen. Der Rückweg erfolgt über die Wiederherstellung dieses Dumps mit der alten Version.

Jedes Volk behält seine Nummer. Ein Wechsel eröffnet eine neue Zuordnung und beendet die bisherige. Einträge behalten ihre ursprüngliche Zuordnung. Nachträglich erfasste Durchsichten beziehen sich auf die letzte gültige Zuordnung des angegebenen Tages. Für mehrere Wechsel am selben Tag zählt die Reihenfolge der Speicherung. Eine Zuordnung darf keine bereits dokumentierte spätere Beobachtung überschreiben. Abgegangene Völker bleiben mit Stammbaum und Verlauf sichtbar. Stammdatenkorrekturen am Namen gelten für alle Verweise auf dieselbe Identität. Die freie Stockkartennotiz ersetzt keine Umweiselung unter Stammdaten.

## Tests und Auslieferung

```powershell
uv sync --locked
$env:DJANGO_SECRET_KEY = 'test-only'
$env:STANDBUCH_TEST_SQLITE = '1'
$env:BROWSER_TEST = '1'
uv run playwright install chromium
uv run ruff check
uv run coverage run manage.py test
uv run coverage report --fail-under=90
```

SQLite nur als schneller lokaler Test. GitHub Actions prüft PostgreSQL, Chromium, Migrationen, Python-Qualität, JavaScript-Syntax, Python-Abhängigkeiten, CodeQL und Container. Bei Pull Requests kommt die Abhängigkeitsprüfung hinzu. Bei Lockfile-Updates auch `uv export --no-dev --frozen --no-emit-project -o requirements.txt` ausführen. Für Releases veröffentlicht der Workflow das gescannte Image nach erfolgreichen Prüfjobs bei einem v-Tag in GHCR. Keine automatische Installation auf einem privaten Host.

## Maßnahmentermine

Schritte beziehen sich entweder auf das Startdatum oder auf die tatsächliche Erledigung ihres direkten Vorgängers (Berliner Kalendertag). Ohne bestätigten Vorgänger bleibt der Termin offen. Wiederöffnen sperrt den nächsten Schritt erneut. Ein bereits erledigter Nachfolger verhindert das Wiederöffnen.

Der optionale Dienst in compose.telegram.yaml benötigt in der privaten Umgebung TELEGRAM_OWNER (Benutzername), TELEGRAM_CHAT (private numerische Chat-ID), TELEGRAM_TOKEN_FILE (Pfad zur Token-Datei außerhalb des Projekts) und TELEGRAM_ENABLED=yes. Nur nach Freigabe mit beiden Compose-Dateien starten. Ab 08 Uhr prüft der Dienst alle fünf Minuten. Er übermittelt lediglich Volksnummer und Fälligkeitsdatum. Drei erfolglose Versuche werden im Planer angezeigt. Erledigte, blockierte und archivierte Völker erhalten keine Erinnerungen. Bei Verbindungsabbruch nach Annahme durch Telegram sind doppelte Nachrichten möglich. Ohne Dienst bleiben Aufgaben und Kalenderexport verfügbar.

## Sensoren

Mit zusätzlicher Compose-Datei compose.sensors.yaml startet der optionale Import alle fünf Minuten. HOME_ASSISTANT_FILE verweist auf eine private JSON-Datei außerhalb des Projekts mit owner (Standbuch-Benutzername), url (vertrauenswürdiger HTTPS-Ursprung), token (dediziertes Home-Assistant-Konto) und sensors (Zuordnung einzelner sensor.* IDs zu weight, temperature, humidity, rain oder wind). Nur GET auf explizit konfigurierte Zustände, keine Konfigurationsänderungen. Die erste Zuordnung im Standbuch wirkt erst für neue Messungen. Nach Belegungswechsel erneut prüfen. Daten älter als zwei Stunden sind als veraltet markiert. Unplausible Werte zählen als Lücke. Gleiche Zeitstempel werden nur einmal gespeichert.

## Arzneimittel

Behandlungen und Einträge aus dem Bestandsbuch sind zunächst Entwürfe. Im Bestandsbuch je betroffenem Volk konkretisieren und mit Beleg abschließen. Jede Berichtigung benötigt Begründung und Beleg. Eine neue Fassung macht die bisherige Freigabe unwirksam. Die manuelle Freigabe erfolgt erst nach fachlicher Prüfung sämtlicher Vorgaben. Die Anwendung gibt keine Dosierungen oder Wartezeiten vor.

PostgreSQL-Trigger verhindern Änderungen und Löschungen der Originale durch reguläre Datenoperationen. Datenbankadministratoren können diese Sicherung technisch außer Kraft setzen. ZIP-Export mit Originalbelegen und Prüfsummen regelmäßig in ein separat geschütztes Archiv mit Aufbewahrungssperre übernehmen und Lesbarkeit prüfen. Die Software allein garantiert keine rechtskonforme Langzeitarchivierung.

## Warenfluss

Im Honigbuch die Schleuderung mit allen beteiligten Völkern erfassen. Ein Stockkarteneintrag zur Honigentnahme ist keine zweite Lagerbuchung. Mengen in Gramm aus einer oder mehreren Quellen entnehmen. Den Behälter bei jeder neuen Füllung mit einem neuen Code verknüpfen. Beim Abfüllen tatsächliche Entnahme, begründeten Verlust, Anzahl, Nenngewicht, Preis in Cent und MHD erfassen. Im Häuschen Nachfüllen, Abgabe, Verkauf und Zählbestand getrennt buchen. Verkäufe liefern eine Auswertung, keine Fiskalkasse.

Suche nach Los oder Los-007 zeigt mögliche Herkünfte und Folgechargen. Einzelnummern bezeichnen Positionen innerhalb des Loses, einzelne Käufer werden nicht identifiziert. Bei einer dauerhaften Sperre sind alle Folgechargen betroffen. Ungeklärte Altbestände bleiben gesperrt. Mit „Altbestand zuordnen“ die belegte frühere Abfüllung aus dem Lager zuordnen. Arzneimittelsperren werden anhand der dokumentierten Herkunft beim Lesen und vor jeder Buchung geprüft. Eine manuelle Freigabe wirkt erst ab ihrem Datum. Fehlende Fachprüfung, physische Sperrung, Rückholung und Behördenmeldung bleiben Aufgaben des Betriebs.

## Nachweise am Stand

Unter **Völkerkontrolle → Behandlung → Biotechnisch** eine durchgeführte Maßnahme ohne Arzneimittel dokumentieren. Eine optionale Nachkontrolle erscheint zusammen mit der Buchung im Planer. Bei kombinierter Behandlung jede Arzneimittelanwendung zusätzlich unter **Arzneimittel** dokumentieren. Für mehrstufige Termine den Planer verwenden. Eine Planung allein dokumentiert keine Durchführung.

Im **Honigbuch** öffnet die Druckansicht einen Bericht zu Ernten, Behältern, Mischungen, Abfüllungen und weiteren Bewegungen. Die Erntemenge steht einmal pro Ernte. Für jede Abfüllung sind unmittelbare Quellen und ursprüngliche Erntechargen getrennt erkennbar. Ergänzende freie Notizen außerhalb des Bewegungsjournals ändern keine Bestände und gehören nicht zum Bericht. Das ZIP enthält eine eigenständig lesbare HTML-Datei und die Buchungen mit Beständen als JSON. Exporte enthalten Betriebsdaten und müssen separat geschützt werden.

Als Feldreferenzen dienen die Vorlagen der LWG für [Honigbuch](https://www.lwg.bayern.de/mam/cms06/bienen/dateien/ibi_infoschriften_vorlage_honigbuch.pdf) und [Bestandsbuch](https://www.lwg.bayern.de/mam/cms06/bienen/dateien/bestandsbuch.pdf). Die eigenständigen Ausgaben benötigen eine fachliche Abnahme. Für das Update ist keine Schemaänderung erforderlich. Vor einem Rückwechsel auf eine ältere Version die neuen biotechnischen Einträge sichern, da ältere Oberflächen diesen Typ nicht kennen.
