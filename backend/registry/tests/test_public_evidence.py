from django.test import TestCase
from registry.models import Component, CompStatus, Report, User


class PublicEvidenceTests(TestCase):
    def test_component_counts_exclude_private_observations_and_include_direct_reports(self):
        author = User.objects.create_user('author')
        component = Component.objects.create(type='WIFI', name='Test adapter')
        for status in ('APPROVED', 'PENDING', 'REJECTED'):
            report = Report.objects.create(user=author, component=component,
                report_type='COMPONENT_ONLY', title=status, description='Evidence', status=status)
            CompStatus.objects.create(report=report, component=component, status='WORKING')
        direct = Report.objects.create(user=author, component=component,
            report_type='COMPONENT_ONLY', title='Direct', description='Evidence', status='APPROVED')
        response = self.client.get(f'/components/{component.slug}/')
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context['status_counts']['working'], 1)
        self.assertEqual(response.context['report_count'], 2)
        self.assertIn(direct, response.context['reports'])
