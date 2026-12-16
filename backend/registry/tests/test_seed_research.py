import json
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory

from django.core.management import call_command
from django.core.management.base import CommandError
from django.test import TestCase

from registry.models import CatalogSource, Component, Distro, HardwareVariant, Report, User


class SeedResearchTests(TestCase):
    def setUp(self):
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)
        source = {'url': 'https://example.com/test-fixture', 'title': 'Isolated test source',
                  'accessed_on': '2026-01-01'}
        self.payload = {
            'catalog': [
                {'id': 'fixture-laptop', 'kind': 'computer_variant', 'manufacturer': 'Fixture',
                 'model': 'Laptop', 'sku': 'LAB-01', 'sources': [source]},
                {'id': 'fixture-adapter', 'kind': 'component', 'manufacturer': 'Fixture',
                 'model': 'Adapter', 'component_category': 'WIFI', 'sources': [source]},
            ],
            'distributions': [{'name': 'Fixture Linux', 'release': '1', 'source': source}],
            'observations': [{'subject_id': 'fixture-adapter', 'distribution': 'Fixture Linux',
                              'release': '1', 'kernel': '6.12', 'tested_on': '2026-01-01',
                              'feature': 'Wi-Fi', 'outcome': 'works', 'summary': 'Test fixture',
                              'source': source}],
            'gaps': [],
        }

    def intake(self, *args):
        path = self.root / 'research.json'
        path.write_text(json.dumps(self.payload), encoding='utf8')
        call_command('intake_seed_research', str(path), *args, stdout=StringIO())

    def test_preview_is_read_only_and_import_is_repeatable_without_publishing(self):
        self.intake()
        self.assertFalse(HardwareVariant.objects.exists())
        self.assertFalse(Component.objects.exists())
        self.assertFalse(Distro.objects.exists())
        for index in range(2):
            archive = self.root / f'review-{index}.json'
            self.intake('--apply-catalog', '--review-output', str(archive))
            review = json.loads(archive.read_text(encoding='utf8'))
            self.assertEqual(review['research']['observations'], self.payload['observations'])
            self.assertTrue(all(row['catalog_id'] for row in review['catalog_matches']))
        self.assertEqual(HardwareVariant.objects.count(), 1)
        self.assertEqual(Component.objects.count(), 1)
        self.assertEqual(Distro.objects.count(), 1)
        self.assertEqual(CatalogSource.objects.count(), 3)
        component = Component.objects.get()
        variant = HardwareVariant.objects.get()
        self.assertEqual(self.client.get(f'/api/v1/catalog/component/{component.pk}/sources/').json()[0]['title'], 'Isolated test source')
        path = f'/api/v1/catalog/machine/{variant.machine_id}/sources/'
        self.assertEqual(self.client.get(path, {'variant':variant.pk}).json()[0]['sku'], 'LAB-01')
        self.assertEqual(self.client.get(path, {'variant':variant.pk+1}).json(), [])
        self.assertFalse(Report.objects.exists())
        self.assertFalse(User.objects.exists())

    def test_invalid_research_and_existing_review_file_block_writes(self):
        with self.assertRaises(CommandError):
            self.intake('--apply-catalog')
        occupied = self.root / 'review.json'
        occupied.write_text('keep me', encoding='utf8')
        with self.assertRaises(CommandError):
            self.intake('--apply-catalog', '--review-output', str(occupied))
        self.assertEqual(occupied.read_text(encoding='utf8'), 'keep me')
        self.payload['observations'][0]['subject_id'] = 'unmatched'
        with self.assertRaisesRegex(CommandError, 'subject outside'):
            self.intake()
        self.assertFalse(Component.objects.exists())
