from django.test import TestCase
from rest_framework.test import APIClient

from registry.models import Comment, Component, Report, User, Vote


class PublicAPISafetyTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.owner = User.objects.create_user('owner', email='private@example.test')
        cls.other = User.objects.create_user('other')
        cls.component = Component.objects.create(type='WIFI', name='Test adapter')
        cls.public = Report.objects.create(
            user=cls.owner, component=cls.component, report_type='COMPONENT_ONLY',
            title='Public test', description='Test evidence',
        )
        # Establish legacy fixtures independently of the broken model save hook.
        Report.objects.filter(pk=cls.public.pk).update(status='APPROVED')
        cls.private = Report.objects.create(
            user=cls.owner, component=cls.component, report_type='COMPONENT_ONLY',
            title='Private test', description='Private evidence',
        )
        cls.public_comment = Comment.objects.create(user=cls.owner, report=cls.public, content='Public')
        cls.private_comment = Comment.objects.create(user=cls.owner, report=cls.private, content='Private')

    def setUp(self):
        self.api = APIClient()

    def test_public_user_response_excludes_email(self):
        response = self.api.get(f'/api/v1/users/{self.owner.pk}/')
        self.assertEqual(response.status_code, 200)
        self.assertNotIn('email', response.data)

    def test_nested_report_identity_excludes_email(self):
        response = self.api.get(f'/api/v1/reports/{self.public.pk}/')
        self.assertEqual(response.status_code, 200)
        self.assertNotIn('email', response.data['user_details'])

    def test_private_report_is_unavailable(self):
        self.assertEqual(self.api.get(f'/api/v1/reports/{self.private.pk}/').status_code, 404)

    def test_private_comments_are_not_listed(self):
        response = self.api.get('/api/v1/comments/')
        self.assertEqual(response.status_code, 200)
        self.assertEqual([row['id'] for row in response.data], [self.public_comment.pk])

    def test_private_comment_cannot_be_read_directly(self):
        self.assertEqual(self.api.get(f'/api/v1/comments/{self.private_comment.pk}/').status_code, 404)

    def test_nested_comment_identity_excludes_email(self):
        response = self.api.get(f'/api/v1/comments/{self.public_comment.pk}/')
        self.assertNotIn('email', response.data['user_details'])

    def test_legacy_report_create_is_disabled(self):
        self.api.force_authenticate(self.other)
        response = self.api.post('/api/v1/reports/', {
            'title': 'Injected', 'description': 'Unsafe CRUD', 'user': self.owner.pk,
            'report_type': 'COMPONENT_ONLY', 'component': self.component.pk,
        })
        self.assertEqual(response.status_code, 405)
        self.assertEqual(Report.objects.count(), 2)

    def test_legacy_report_update_and_delete_are_disabled_for_every_user(self):
        for actor in (self.owner, self.other):
            self.api.force_authenticate(actor)
            for method in ('patch', 'put', 'delete'):
                with self.subTest(actor=actor.username, method=method):
                    response = getattr(self.api, method)(
                        f'/api/v1/reports/{self.public.pk}/', {'title': 'Changed'}, format='json',
                    )
                    self.assertEqual(response.status_code, 405)
        self.public.refresh_from_db()
        self.assertEqual(self.public.title, 'Public test')

    def test_legacy_comment_writes_are_disabled(self):
        self.api.force_authenticate(self.other)
        self.assertEqual(self.api.post('/api/v1/comments/', {
            'report': self.public.pk, 'user': self.owner.pk, 'content': 'Forged', 'is_verified': True,
        }).status_code, 405)
        for method in ('patch', 'put', 'delete'):
            with self.subTest(method=method):
                response = getattr(self.api, method)(
                    f'/api/v1/comments/{self.public_comment.pk}/', {'content': 'Changed'}, format='json',
                )
                self.assertEqual(response.status_code, 405)

    def test_authenticated_vote_still_works_and_retries_do_not_duplicate(self):
        self.api.force_authenticate(self.other)
        for _ in range(2):
            response = self.api.post(f'/api/v1/reports/{self.public.pk}/vote/', {'vote_type': 'UPVOTE'})
            self.assertEqual(response.status_code, 200)
        self.assertEqual(Vote.objects.count(), 1)

    def test_private_report_vote_is_unavailable(self):
        self.api.force_authenticate(self.other)
        response = self.api.post(f'/api/v1/reports/{self.private.pk}/vote/', {'vote_type': 'UPVOTE'})
        self.assertEqual(response.status_code, 404)
        self.assertFalse(Vote.objects.exists())
