from django.test import TestCase
from registry.models import Component, HardwareVariant, Machine, Report


class CatalogSearchTests(TestCase):
    def test_exact_sku_beats_more_popular_partial_match(self):
        partial = Machine.objects.create(vendor='Example', model_name='Popular laptop')
        exact = Machine.objects.create(vendor='Example', model_name='Different laptop')
        HardwareVariant.objects.create(machine=partial, sku='SKU-10#X-PLUS', name='Plus')
        HardwareVariant.objects.create(machine=exact, sku='SKU-10#X', name='Exact')
        Report.objects.create(machine=partial, status='APPROVED', title='Published report')
        result = self.client.get('/api/v1/machines/', {'search':'sku-10#x'}).json()
        rows = result['results']
        self.assertEqual([row['id'] for row in rows], [exact.pk, partial.pk])
        self.assertEqual([row['report_count'] for row in rows], [0, 1])
        self.assertEqual(rows[0]['variants'][0]['sku'], 'SKU-10#X')

    def test_exact_component_name_beats_earlier_partial_name(self):
        Component.objects.create(name='Adapter Orion Pro', type='WIFI')
        Component.objects.create(name='Adapter Orion', type='WIFI')
        result = self.client.get('/api/v1/components/', {'search':'adapter orion'}).json()
        self.assertEqual([row['name'] for row in result['results']], ['Adapter Orion','Adapter Orion Pro'])
