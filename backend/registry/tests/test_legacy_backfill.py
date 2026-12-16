from io import StringIO

from django.core.management import call_command
from django.test import TestCase

from registry.models import Publication, Report, User


class LegacyBackfillTests(TestCase):
    def test_inventory_is_read_only_and_import_is_idempotent(self):
        owner = User.objects.create_user('archivist')
        approved = Report.objects.create(user=owner, title='Public legacy report', status='APPROVED')
        pending = Report.objects.create(user=owner, title='Private legacy report')
        call_command('backfill_legacy_publications', stdout=StringIO())
        self.assertFalse(Publication.objects.exists())
        for _ in range(2):
            call_command('backfill_legacy_publications', '--apply', stdout=StringIO())
        record = Publication.objects.get(report=approved)
        self.assertTrue(record.legacy_approved)
        self.assertIsNone(record.current_id)
        self.assertFalse(Publication.objects.filter(report=pending).exists())
