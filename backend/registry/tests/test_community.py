from django.test import TestCase
from rest_framework.test import APIClient

from registry.models import Component, Distro, HelpGroup, User
from registry.scores import compatibility_score


class CompatibilityScoreTests(TestCase):
    def test_weighted_score_preserves_untested_and_missing_coverage(self):
        counts = {'works': 1, 'workaround': 1, 'issues': 1, 'fails': 1,
                  'not_tested': 5, 'not_present': 6}
        self.assertEqual(compatibility_score(counts),
            {'score': 56.2, 'tested': 4, 'not_tested': 5, 'not_present': 6})
        self.assertIsNone(compatibility_score({'not_tested': 2})['score'])
        self.assertEqual(compatibility_score({'fails': 1})['score'], 0)

    def test_leaderboard_and_profile_separate_reputation_from_private_identity(self):
        user = User.objects.create_user('laptop-tester', email='private@example.com',
                                       positive_score=5, negative_score=2)
        User.objects.create_user('inactive', is_active=False, positive_score=99)
        response = self.client.get('/api/v1/contributors/')
        self.assertEqual(response.json()[0]['net_score'], 3)
        self.assertEqual(len(response.json()), 1)
        profile = self.client.get(f'/api/v1/contributors/{user.pk}/').json()
        self.assertNotIn('email', profile)
        self.assertEqual(profile['public_reports'], 0)


class SupportGroupTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.owner = User.objects.create_user('group-owner')
        self.member = User.objects.create_user('group-member')
        self.reviewer = User.objects.create_user('group-reviewer', role_type='MAINTAINER')
        self.component = Component.objects.create(name='Test Wi-Fi', type='WIFI')
        self.distro = Distro.objects.create(name='Test Linux', version='1.0')
        self.groups = '/api/v1/help-groups/'

    def propose(self):
        self.client.force_authenticate(self.owner)
        response = self.client.post(self.groups, {'component': self.component.pk,
            'distribution': self.distro.pk, 'title': 'Wi-Fi reconnect issue',
            'description': 'The connection drops after resuming the test computer.'}, format='json')
        self.assertEqual(response.status_code, 201)
        return f"{self.groups}{response.json()['id']}/"

    def review(self, url, status, expected='SUGGESTED'):
        return self.client.post(url+'review/', {'status':status, 'expected_status':expected, 'reason':'Reviewed issue details'}, format='json')

    def test_private_proposal_to_public_resolved_discussion(self):
        url = self.propose()
        self.client.force_authenticate(self.member)
        self.assertEqual(self.client.get(url).status_code, 404)
        self.assertEqual(self.client.get(url+'messages/').status_code, 404)
        response = self.client.get(f'/components/{self.component.slug}/')
        self.assertNotContains(response, 'Wi-Fi reconnect issue')
        self.assertEqual(self.review(url, 'OPEN').status_code, 403)
        self.client.force_authenticate(self.reviewer)
        self.assertEqual(len(self.client.get(self.groups+'review-queue/').json()), 1)
        self.assertEqual(self.review(url, 'OPEN').status_code, 200)
        self.client.force_authenticate(self.member)
        message = {'content':'The adapter remains detached after resume.'}
        self.assertEqual(self.client.post(url+'messages/', message, format='json').status_code, 403)
        for _ in range(2):
            self.assertEqual(self.client.post(url+'membership/', {}, format='json').status_code, 200)
        self.assertEqual(self.client.get(url).json()['members'], 1)
        self.assertEqual(self.client.post(url+'messages/', message, format='json').status_code, 201)
        self.client.force_authenticate(self.reviewer)
        self.assertEqual(self.review(url, 'RESOLVED', 'OPEN').status_code, 200)
        self.assertEqual(self.review(url, 'OPEN').status_code, 409)
        self.client.force_authenticate(self.member)
        self.assertEqual(self.client.post(url+'messages/', message, format='json').status_code, 409)
        self.assertEqual(self.client.get(url+'messages/').json()['count'], 1)
        self.assertEqual(self.client.delete(url+'membership/').status_code, 200)
        group = HelpGroup.objects.get()
        self.assertEqual(group.reviewed_by, self.reviewer)
        self.assertTrue(group.review_reason)

    def test_decline_reason_is_visible_only_to_proposer(self):
        url = self.propose()
        self.client.force_authenticate(self.reviewer)
        self.assertEqual(self.review(url, 'DECLINED').status_code, 200)
        self.client.force_authenticate(self.member)
        self.assertEqual(self.client.get(url).status_code, 404)
        self.assertEqual(self.client.get(self.groups+'my-proposals/').json(), [])
        self.client.force_authenticate(self.owner)
        proposal = self.client.get(self.groups+'my-proposals/').json()[0]
        self.assertEqual(proposal['status'], 'DECLINED')
        self.assertEqual(proposal['review_reason'], 'Reviewed issue details')

    def test_admin_form_cannot_set_group_state_or_replay_stale_state(self):
        from django.contrib import admin
        from django.test import RequestFactory
        from types import SimpleNamespace

        url = self.propose()
        stale = HelpGroup.objects.get()
        self.client.force_authenticate(self.reviewer)
        self.assertEqual(self.review(url, 'OPEN').status_code, 200)
        request = RequestFactory().post('/admin/')
        request.user = self.reviewer
        group_admin = admin.site._registry[HelpGroup]
        self.assertIn('status', group_admin.get_readonly_fields(request, stale))
        stale.title = 'Updated description heading'
        group_admin.save_model(request, stale, SimpleNamespace(changed_data=['title']), change=True)
        self.assertEqual(HelpGroup.objects.get().status, 'OPEN')
