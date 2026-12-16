from copy import deepcopy
from django.test import TestCase
from django.core.exceptions import PermissionDenied, ValidationError
from registry.models import User, Report, TrustEvent
from registry.contributions import open_draft, save_draft, preview, submit, decide, retract, published_document, Conflict

class ContributionTests(TestCase):
    def setUp(self):
        self.owner = User.objects.create_user(username='owner')
        self.other = User.objects.create_user(username='other')
        self.reviewer = User.objects.create_user(username='reviewer', role_type='MAINTAINER')
        self.doc = {'title':'Desktop test','subject':{'kind':'custom','label':'My desktop','configuration':[]}, 'environment':{'distro_release':'Fedora 43','kernel':'6.17.1','test_date':'2026-01-01'}, 'observations':[{'feature':'boot','outcome':'works'}]}
    def draft(self, report_id=None):
        draft = open_draft(actor=self.owner, report_id=report_id)
        return save_draft(actor=self.owner,draft_id=draft['id'],version=draft['version'],document=deepcopy(self.doc))
    def revision(self, report_id=None, key='submit'):
        draft = self.draft(report_id)
        return submit(actor=self.owner,draft_id=draft['id'],version=draft['version'],operation_key=key)
    def test_full_lifecycle_and_single_reward(self):
        revision = self.revision()
        report = Report.objects.get(pk=revision['report_id'])
        self.assertIsNone(published_document(report))
        decide(actor=self.reviewer,revision_id=revision['id'],verdict='approve',reason='Verified',operation_key='decision')
        self.assertEqual(published_document(report)['title'],'Desktop test')
        correction = self.revision(report.pk,'correction')
        self.assertEqual(published_document(report)['title'],'Desktop test')
        decide(actor=self.reviewer,revision_id=correction['id'],verdict='approve',reason='Correction',operation_key='decision2')
        self.assertEqual(TrustEvent.objects.filter(cause_key=f'report:{report.pk}:first-approval').count(),1)
        self.owner.refresh_from_db()
        self.assertEqual(self.owner.positive_score,1)
        retract(actor=self.owner,report_id=report.pk,reason='Withdraw',operation_key='retract')
        self.assertIsNone(published_document(report))
    def test_versions_permissions_and_validation(self):
        draft=self.draft()
        with self.assertRaises(Conflict):
            save_draft(actor=self.owner,draft_id=draft['id'],version=1,document=self.doc)
        with self.assertRaises(PermissionDenied):
            save_draft(actor=self.other,draft_id=draft['id'],version=2,document=self.doc)
        self.doc['environment']={}
        draft=save_draft(actor=self.owner,draft_id=draft['id'],version=2,document=self.doc)
        self.assertFalse(preview(actor=self.owner,draft_id=draft['id'],version=3)['valid'])
        with self.assertRaises(ValidationError):
            submit(actor=self.owner,draft_id=draft['id'],version=3,operation_key='bad')
    def test_retry_and_self_review(self):
        draft=self.draft()
        args=dict(actor=self.owner,draft_id=draft['id'],version=2,operation_key='retry')
        first=submit(**args)
        self.assertEqual(submit(**args),first)
        with self.assertRaises(Conflict):
            submit(**{**args,'version':3})
        self.owner.role_type='MAINTAINER'
        with self.assertRaises(PermissionDenied):
            decide(actor=self.owner,revision_id=first['id'],verdict='approve',reason='Mine',operation_key='self')

    def test_browser_api_keeps_pending_and_retracted_reports_private(self):
        from rest_framework.test import APIClient

        client = APIClient()
        document = deepcopy(self.doc)
        client.force_authenticate(self.owner)
        response = client.post('/api/v1/drafts/', {}, format='json')
        self.assertEqual(response.status_code, 201)
        draft = response.json()
        url = f"/api/v1/drafts/{draft['id']}/"
        client.force_authenticate(self.other)
        self.assertEqual(client.get(url).status_code, 404)
        self.assertEqual(client.put(url, {'version': 1, 'document': document}, format='json').status_code, 404)
        client.force_authenticate(self.owner)
        self.assertEqual(client.put(url, {'version': 1, 'document': document}, format='json').status_code, 200)
        from django.core.files.uploadedfile import SimpleUploadedFile

        upload = client.post(url + 'assets/', {'version': '2',
            'file': SimpleUploadedFile('test.txt', b'Test evidence')}, format='multipart')
        self.assertEqual(upload.status_code, 201)
        download = upload.json()['assets'][0]['url']
        self.assertEqual(client.get(download).status_code, 404)  # Django view needs session identity.
        self.client.force_login(self.owner)
        self.assertEqual(self.client.get(download).content, b'Test evidence')
        self.client.logout()
        self.assertEqual(self.client.get(download).status_code, 404)
        self.assertTrue(client.post(url + 'preview/', {'version': 3}, format='json').json()['valid'])
        reply = client.post(url + 'submit/', {'version': 3, 'operation_key': 'submit-api'}, format='json')
        self.assertEqual(reply.status_code, 201)
        revision = reply.json()
        public_url = f"/api/v1/reports/{revision['report_id']}/"
        client.force_authenticate(None)
        self.assertEqual(client.get(public_url).status_code, 404)
        client.force_authenticate(self.reviewer)
        queue = client.get('/api/v1/moderation/queue/')
        self.assertIn('no-store', queue['Cache-Control'])
        self.assertEqual(queue.json()[0]['id'], revision['id'])
        response = client.post(f"/api/v1/revisions/{revision['id']}/decision/",
            {'verdict': 'approve', 'reason': 'Checked', 'operation_key': 'approve-api'}, format='json')
        self.assertEqual(response.status_code, 200)
        client.force_authenticate(None)
        public = client.get(public_url).json()
        self.assertEqual(public['evidence'], document)
        self.assertEqual(public['evidence_files'][0]['url'], download)
        self.assertIn('attachment', self.client.get(download)['Content-Disposition'])
        client.force_authenticate(self.owner)
        self.assertEqual(client.post(public_url + 'retract/',
            {'reason': 'Withdrawn', 'operation_key': 'retract-api'}, format='json').status_code, 200)
        client.force_authenticate(None)
        self.assertEqual(client.get(public_url).status_code, 404)
        self.assertEqual(self.client.get(download).status_code, 404)

    def test_feature_summary_uses_latest_public_revision_per_contributor(self):
        from registry.models import Machine

        machine = Machine.objects.create(vendor='Test', series='Test', model_name='Test')
        self.doc['subject'] = {'kind': 'oem', 'machine_id': machine.pk}
        first = self.revision(key='first')
        decide(actor=self.reviewer, revision_id=first['id'], verdict='approve', reason='Checked', operation_key='first')
        self.doc['observations'][0]['outcome'] = 'fails'
        self.doc['environment']['test_date'] = '2026-01-02'
        second = self.revision(key='second')
        url = f'/api/v1/feature-summary/?kind=machine&id={machine.pk}'
        self.assertEqual(self.client.get(url).json()['groups'][0]['counts'], {'works': 1})
        decide(actor=self.reviewer, revision_id=second['id'], verdict='approve', reason='Checked', operation_key='second')
        groups = self.client.get(url).json()['groups']
        self.assertEqual(len(groups), 1)
        self.assertEqual(groups[0]['counts'], {'fails': 1})
        self.assertEqual(groups[0]['contributors'], 1)
        self.assertEqual(groups[0]['evidence'], [{
            'report_id': second['report_id'], 'outcome': 'fails', 'tested_on': '2026-01-02',
        }])

    def test_legacy_private_payload_is_not_published_by_new_revision(self):
        from django.core.files.uploadedfile import SimpleUploadedFile
        from registry.models import ReportAttachment, Comment

        report = Report.objects.create(user=self.owner, title='Legacy draft', description='Private legacy notes')
        asset = ReportAttachment.objects.create(report=report, file_type='LOG', original_filename='legacy.txt',
            file=SimpleUploadedFile('legacy.txt', b'private payload'))
        comment = Comment.objects.create(report=report, user=self.other, content='Private legacy comment')
        revision = self.revision(report.pk)
        decide(actor=self.reviewer, revision_id=revision['id'], verdict='approve', reason='Checked', operation_key='review')
        detail = self.client.get(f'/api/v1/reports/{report.pk}/').json()
        self.assertEqual(detail['description'], '')
        self.assertEqual(detail['attachments'], [])
        self.assertEqual(self.client.get(f'/attachments/{asset.pk}/download/').status_code, 404)
        self.assertEqual(self.client.get(f'/api/v1/comments/{comment.pk}/').status_code, 404)

    def test_catalog_proposal_requires_another_reviewer_and_a_canonical_match(self):
        from rest_framework.test import APIClient
        from registry.models import Machine

        client = APIClient()
        client.force_authenticate(self.owner)
        response = client.post('/api/v1/catalog/proposals/', {'kind': 'machine', 'label': 'Test T14'}, format='json')
        self.assertEqual(response.status_code, 201)
        proposal_id = response.json()['id']
        url = f'/api/v1/moderation/catalog/{proposal_id}/'
        machine = Machine.objects.create(vendor='Test', series='Laptop', model_name='Test T14')
        decision = {'verdict': 'accept', 'reason': 'Matched source', 'catalog_id': machine.pk}
        self.assertEqual(client.post(url, decision, format='json').status_code, 403)
        client.force_authenticate(self.reviewer)
        self.assertEqual(client.post(url, decision, format='json').json()['catalog_id'], machine.pk)
        client.force_authenticate(self.owner)
        self.assertEqual(client.get('/api/v1/catalog/proposals/').json()[0]['status'], 'accepted')

    def test_discussion_is_bound_to_current_revision_and_flags_retry_safely(self):
        from rest_framework.test import APIClient
        from registry.models import Flag

        revision = self.revision()
        report_id = revision['report_id']
        url = f'/api/v1/reports/{report_id}/'
        client = APIClient()
        client.force_authenticate(self.other)
        self.assertEqual(client.post(url+'discussion/', {'content': 'Private'}, format='json').status_code, 404)
        decide(actor=self.reviewer, revision_id=revision['id'], verdict='approve', reason='Checked', operation_key='first')
        self.assertEqual(client.post(url+'discussion/', {'content': 'Published test'}, format='json').status_code, 201)
        self.assertEqual(client.post(url+'flag/', {'reason': 'INCORRECT'}, format='json').status_code, 201)
        self.assertEqual(client.post(url+'flag/', {'reason': 'INCORRECT'}, format='json').status_code, 200)
        self.assertEqual(Flag.objects.count(), 1)
        self.assertEqual(client.get(url+'discussion/').json()['count'], 1)
        corrected = self.revision(report_id, 'corrected')
        decide(actor=self.reviewer, revision_id=corrected['id'], verdict='approve', reason='Updated', operation_key='second')
        self.assertEqual(client.get(url+'discussion/').json()['count'], 0)

    def test_hardware_variant_search_and_evidence_filters_keep_variants_separate(self):
        from registry.models import HardwareVariant, Machine

        machine = Machine.objects.create(vendor='Test', series='Laptop', model_name='One')
        first = HardwareVariant.objects.create(machine=machine, name='AMD', sku='UNIQUE-AMD')
        second = HardwareVariant.objects.create(machine=machine, name='Intel', sku='UNIQUE-INTEL')
        self.assertEqual(self.client.get('/api/v1/machines/?search=UNIQUE-AMD').json()['results'][0]['id'], machine.pk)
        for variant in (first, second):
            self.doc['subject'] = {'kind': 'oem', 'machine_id': machine.pk, 'variant_id': variant.pk}
            revision = self.revision(key=f'variant-{variant.pk}')
            decide(actor=self.reviewer, revision_id=revision['id'], verdict='approve',
                   reason='Matched SKU', operation_key=f'review-{variant.pk}')
        response = self.client.get(f'/api/v1/feature-summary/?kind=machine&id={machine.pk}')
        self.assertCountEqual([row['variant_id'] for row in response.json()['groups']], [first.pk, second.pk])
        response = self.client.get(f'/api/v1/hardware-reports/?kind=machine&id={machine.pk}&variant={first.pk}')
        self.assertEqual(response.json()['count'], 1)
        self.assertIn(first.sku, response.json()['results'][0]['evidence']['subject']['label'])
        summary_url = f'/api/v1/feature-summary/?kind=machine&id={machine.pk}'
        self.assertEqual(len(self.client.get(summary_url+'&distribution=fedora%2043&kernel=6.17.1').json()['groups']), 2)
        self.assertEqual(self.client.get(summary_url+'&tested_since=2026-01-02').json()['groups'], [])

    def test_draft_discard_requires_current_version_and_owner(self):
        from rest_framework.test import APIClient

        draft = self.draft()
        url = f"/api/v1/drafts/{draft['id']}/"
        client = APIClient()
        client.force_authenticate(self.other)
        self.assertEqual(client.delete(url, {'version': 2}, format='json').status_code, 404)
        client.force_authenticate(self.owner)
        self.assertEqual(client.delete(url, {'version': 1}, format='json').status_code, 409)
        self.assertEqual(client.delete(url, {'version': 2}, format='json').status_code, 204)
        self.assertEqual(client.get(url).status_code, 404)

    def test_component_scores_keep_distinct_host_configurations_separate(self):
        from registry.models import Component

        component = Component.objects.create(name='Test adapter', type='WIFI')
        for index, (host, outcome) in enumerate([('Desktop Alpha', 'works'), ('Desktop Beta', 'fails')]):
            self.doc['subject'] = {'kind': 'custom', 'label': host,
                'configuration': [{'slot':'Wi-Fi','component_id':component.pk}]}
            self.doc['observations'] = [{'feature':'Connection', 'slot':'Wi-Fi',
                'component_id':component.pk, 'outcome':outcome}]
            revision = self.revision(key=f'host-{index}')
            decide(actor=self.reviewer, revision_id=revision['id'], verdict='approve',
                reason='Checked independently', operation_key=f'host-review-{index}')
        response = self.client.get(f'/api/v1/feature-summary/?kind=component&id={component.pk}')
        scores = {row['subject_label']:row['compatibility']['score'] for row in response.json()['groups']}
        self.assertEqual(scores, {'Desktop Alpha':100, 'Desktop Beta':0})
