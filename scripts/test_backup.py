from pathlib import Path
from unittest import TestCase

from scripts.backup import backup_args, config, restore_args


class BackupTests(TestCase):
    def test_isolated_repository(self):
        for path in [Path("."), Path("demo/backups"), Path.home() / "OneDrive" / "Standbuch"]:
            with self.assertRaises(ValueError):
                config(path, Path.home() / "key")
        with self.assertRaises(ValueError):
            config(Path.home() / "backups", Path.home() / "backups" / "secret")

    def test_dump_failure_not_silently_accepted(self):
        args = backup_args(Path("/env"))
        self.assertIn("--stdin-from-command", args)
        self.assertIn("-T", args)
        self.assertIn("pg_dump", args)
        self.assertNotIn("--stdin", args)

    def test_no_production_restore_target(self):
        for target in ["db", "standbuch-db-1", "--help", ""]:
            with self.assertRaises(ValueError):
                restore_args(target)
        self.assertIn("--exit-on-error", restore_args("standbuch-probe-" + "a" * 32))
