import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from infra import backup_restore


class BackupSafetyTests(TestCase):
    def test_live_restore_name_is_rejected_before_database_commands(self):
        with patch.object(backup_restore, 'run') as run:
            with self.assertRaises(ValueError):
                backup_restore.restore(Path('unused'), 'silicon_registry_local', Path('unused'))
            run.assert_not_called()

    def test_changed_dump_is_rejected(self):
        with TemporaryDirectory() as directory:
            root = Path(directory)
            (root / 'media').mkdir()
            dump = root / 'database.dump'
            dump.write_bytes(b'original')
            manifest = {'format': 1, 'files': {'database.dump': backup_restore.digest(dump)}}
            (root / 'manifest.json').write_text(json.dumps(manifest), encoding='utf8')
            self.assertEqual(backup_restore.verify_backup(root), root.resolve())
            dump.write_bytes(b'changed')
            with self.assertRaisesRegex(ValueError, 'checksum'):
                backup_restore.verify_backup(root)
