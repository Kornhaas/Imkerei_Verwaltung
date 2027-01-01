# Freigabe für den privaten Betrieb

Status des Codes und Abnahme einer Installation getrennt dokumentieren. Eine bestandene Pipeline allein reicht für den Echtbetrieb nicht aus.

## Vorbereitung und Installation

1. Dedizierten PostgreSQL-Cluster verwenden. Betrieb nur im privaten Netz oder VPN. Docker und lokale Administratoren können auf Daten und Konfiguration zugreifen. Systemlaufwerk verschlüsseln, Docker-Zugang einschränken und den Rechner aktuell halten.
2. Vor einem Update Schreibzugriffe und Worker anhalten. [Sicherung und Wiederherstellung](BACKUP.md) mit dem bisherigen Stand prüfen. Altes Image samt Digest, Konfiguration und gültigem Backup für Rückkehr aufbewahren. Bei Erstinstallation zunächst mit Testdaten abnehmen.
3. In der privaten Datei `%LOCALAPPDATA%\Standbuch\server.env` die Variablen POSTGRES_PASSWORD, RUNTIME_PASSWORD und DJANGO_SECRET_KEY mit drei verschiedenen zufälligen Werten aus jeweils mindestens 48 Zufallsbytes belegen. Bestehende Datenbankkennwörter bei Updates beibehalten. STANDBUCH_HOST auf den einzelnen DNS-Namen ohne Port setzen. STANDBUCH_IMAGE auf den geprüften Image-Digest setzen. STANDBUCH_VOLUME explizit setzen und vor Start kontrollieren. Für eine neue Installation ein eigenes Volume wählen. Kein Testkonto übernehmen.
4. Lokalen Reverse-Proxy mit vertrauenswürdigem Zertifikat für den Host und HTTPS auf Port 443 konfigurieren. Nur den festgelegten Host akzeptieren, Host-Header erhalten und X-Forwarded-Proto auf https **überschreiben**. Zugang zum Loopback-Port nur für vertrauenswürdige lokale Benutzer. Kein Portforwarding. Das Profil setzt HSTS für einen Tag nur für diesen Host. Die Django-Hinweise W005 und W021 sind bewusst ausgenommen, da hier weder untergeordnete Domains noch öffentliches Preloading vorgesehen sind.
5. Mit PowerShell auf dem Zielrechner installieren. Die Migration läuft einmalig mit administrativen Rechten. Der Webdienst wartet auf ihren Erfolg und nutzt die eingeschränkte Rolle runtime. Bei Updates dieselben Compose-Dateien einschließlich aktivierter Worker verwenden.

```powershell
$cfg = @('--env-file', "$env:LOCALAPPDATA/Standbuch/server.env", '-f', 'compose.server.yaml', '-f', 'compose.production.yaml')
docker compose @cfg config --quiet
docker compose @cfg up -d
docker compose @cfg ps -a
```

Für ein neues Konto interaktiv über `docker compose @cfg run --rm migrate python manage.py shell` mit `from django.contrib.auth import get_user_model` und `import getpass` ein normales Konto mittels `get_user_model().objects.create_user(input("Konto "), password=getpass.getpass())` und langem zufälligem Passwort anlegen. Den Migrationscontainer nur für Verwaltung verwenden. Keine Zugangsdaten ins Protokoll schreiben.

## Abnahme je Zielinstallation

- Git-Commit, Image-Digest, Zeitpunkt und Prüfer erfassen. Tests, Abhängigkeiten, CodeQL samt offenen Warnungen und Containerprüfung sichten.
- Login über den echten DNS-Namen auf dem iPhone, Abmeldung, fremde Konten, Sitzungscookies und Zugriffsbeschränkung prüfen. Browserdaten des Testkontos löschen.
- Am Stand Zuordnung, Königinnenwechsel, Durchsicht, Flugmodus, NFC, Diktat und Konflikt nach Wechsel testen. Auf dem Zielgerät Datenschutz beim Diktat prüfen.
- Maßnahmenkette mit tatsächlichem Erledigungstag prüfen. Bei aktiviertem Telegram privaten Empfänger und genau eine erlaubte Testnachricht bestätigen. Bei aktivierten Waagen Einheiten, Zuordnung und Zeitstempel mit dem Display vergleichen.
- Musterbehandlung, Berichtigung, Beleg und Sperre prüfen. Nachweise fachlich gegen geltende Anforderungen prüfen lassen. Unabhängige, gegen Löschen geschützte Archivkopie einschließlich Belegen und deren Lesbarkeit nachweisen.
- Testlos vom Volk über Mischbehälter ins Glas und zurück verfolgen. Rückholprobe, Verkauf, Zähldifferenz und Anfangsbestände abgleichen.
- NAS-Ausfall, Neustart ohne Anmeldung, unabhängige Überwachung, Schlüsselwiederherstellung und Rücksicherung auf ein neues Volume testen. Die mitgelieferten interaktiven Windows-Aufgaben benötigen eine angemeldete Sitzung. Unbeaufsichtigten Betrieb separat nachweisen.
- `python -m scripts.readiness` prüft die lokalen Erfolgsprotokolle auf die konfigurierte UNC-Freigabe, das laufende Volume, eine Sicherung unter zwei Stunden und einen Restore unter acht Tagen. Nur die Prüfung des neuesten, maximal zwei Stunden alten Snapshots aktualisiert den Restore-Nachweis. Diese Prüfung ersetzt keine echte Ausfallprobe.

Bei fehlendem Nachweis den betroffenen Dienst deaktiviert lassen. Ohne abgesicherte Wiederherstellung oder sichere Erreichbarkeit keine Freigabe. Bei fehlerhafter Migration mit abgeschalteten Workern das bisherige Image und ein separat wiederhergestelltes Volume verwenden. Das gescheiterte Volume aufbewahren und neuere Buchungen abgleichen.
