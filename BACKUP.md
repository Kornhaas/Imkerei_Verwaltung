# Sicherung und Wiederanlauf

Für Windows mit Docker Desktop, Python 3.13 und restic 0.20. Ausschließlich ein dediziertes Verzeichnis verwenden. Das Windows-Konto braucht Zugriff auf die UNC-Freigabe. Kennwörter weder in Git noch in der Aufgabenplanung ablegen.

```powershell
$env:RESTIC_BIN = (Get-Command restic.exe).Source
$env:STANDBUCH_BACKUP = '\\NAS\Standbuch'
python -m scripts.backup init
python -m scripts.backup save
python -m scripts.backup verify
.\scripts\schedule-backup.ps1 -Repository $env:STANDBUCH_BACKUP -Restic $env:RESTIC_BIN
```

Der Schlüssel liegt unter %LOCALAPPDATA%\Standbuch\restic.key. Vor dem Betrieb eine unabhängige geschützte Kopie hinterlegen. Ohne ihn sind die Sicherungen nicht nutzbar. Separat die Konfiguration, verwendete Git-Version, Zugang zum NAS und zum externen Speicher im Notfallordner verwahren. Das Repository enthält die Datenbank inklusive Benutzern, Sitzungen und gespeicherten Anlagen. Browserdaten und lokale Dateien sind ausgeschlossen.

Die beiden Windows-Aufgaben sichern stündlich und prüfen sonntags bei angemeldetem Benutzer. Nach einem Neustart ohne Anmeldung kann die Sicherung ausfallen. Die Zeitstempel last-save.json und last-verify.json unabhängig überwachen. NAS-Snapshots mit gesperrtem Löschzugriff und externe Kopie separat einrichten. Der Befehl rotate zeigt die geplante Aufbewahrung nur an und löscht keine Snapshots.

## Wiederherstellung

1. Rechner bzw. leere Umgebung mit derselben PostgreSQL-Version und passendem Code bereitstellen. server.env und restic.key unabhängig wiederherstellen. Keine Benachrichtigungsdienste starten.
2. Mit `python -m scripts.backup list` den Stand wählen. `verify` kontrolliert alle Daten und stellt den ausgewählten Dump isoliert wieder her. Für eine konkrete Version die vollständige ID über --snapshot übergeben.
3. `python -m scripts.backup recover` erzeugt ein neues Volume ohne Zugriff auf bestehende Daten. Das ausgegebene Volume als STANDBUCH_VOLUME in einer separaten server.env setzen. Auf dem Ersatzrechner mit diesem Profil zuerst nur db starten. Sitzungen vor Freigabe löschen und Passwörter bei Verdacht auf Fremdzugriff erneuern.
4. Journal, letzte Behandlungen, Aufgaben, Zuordnungen, Lagerbestand und Anhänge mit unabhängigen Belegen vergleichen. Erst danach Webdienst und zuletzt Versand aktivieren. Vorherigen Stand für Rückfall behalten.

Ein erfolgreiches lokales Restore ist kein Nachweis für eine funktionierende externe Sicherung.
