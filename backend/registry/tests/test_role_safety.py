from django.test import TestCase

from registry.models import User


class RoleAssignmentTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.member = User.objects.create_user('member')
        cls.maintainer = User.objects.create_user('maintainer', role_type='MAINTAINER')
        cls.admin = User.objects.create_user('administrator', role_type='ADMIN')

    def test_maintainer_cannot_promote_member(self):
        self.client.force_login(self.maintainer)
        response = self.client.post('/mod/users/', {'user_id': self.member.pk, 'role_type': 'ADMIN'})
        self.assertEqual(response.status_code, 403)
        self.member.refresh_from_db()
        self.assertEqual(self.member.role_type, 'CONTRIBUTOR')

    def test_maintainer_cannot_promote_self(self):
        self.client.force_login(self.maintainer)
        response = self.client.post('/mod/users/', {'user_id': self.maintainer.pk, 'role_type': 'ADMIN'})
        self.assertEqual(response.status_code, 403)
        self.maintainer.refresh_from_db()
        self.assertEqual(self.maintainer.role_type, 'MAINTAINER')

    def test_admin_can_assign_valid_role(self):
        self.client.force_login(self.admin)
        response = self.client.post('/mod/users/', {'user_id': self.member.pk, 'role_type': 'MAINTAINER'})
        self.assertEqual(response.status_code, 302)
        self.member.refresh_from_db()
        self.assertEqual(self.member.role_type, 'MAINTAINER')
