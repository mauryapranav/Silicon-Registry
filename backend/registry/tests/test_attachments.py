from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase
from registry.models import Component, Report, ReportAttachment, User


class AttachmentAccessTests(TestCase):
    def setUp(self):
        self.owner = User.objects.create_user('owner')
        self.other = User.objects.create_user('other')
        component = Component.objects.create(type='WIFI', name='Adapter')
        self.report = Report.objects.create(user=self.owner, component=component,
            report_type='COMPONENT_ONLY', title='Private', description='Evidence')
        self.asset = ReportAttachment.objects.create(report=self.report, file_type='LOG',
            original_filename='evidence.txt', file=SimpleUploadedFile('evidence.txt', b'private data'))
        self.url = f'/attachments/{self.asset.pk}/download/'

    def test_private_file_only_available_to_owner(self):
        self.assertEqual(self.client.get(self.url).status_code, 404)
        self.client.force_login(self.other)
        self.assertEqual(self.client.get(self.url).status_code, 404)
        self.client.force_login(self.owner)
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 200)
        self.assertIn('attachment;', response['Content-Disposition'])
        self.assertIn('no-store', response['Cache-Control'])

    def test_public_file_is_downloaded_without_inline_execution(self):
        Report.objects.filter(pk=self.report.pk).update(status='APPROVED')
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response['X-Content-Type-Options'], 'nosniff')

    def test_raw_file_url_not_public(self):
        self.assertEqual(self.client.get(self.asset.file.url).status_code, 404)
