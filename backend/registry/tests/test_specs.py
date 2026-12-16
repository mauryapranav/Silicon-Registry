from django.test import TestCase
from registry.models import Machine, MachineSpec, SpecSuggestion, User


class SpecSafetyTests(TestCase):
    def setUp(self):
        self.owner = User.objects.create_user('owner')
        self.mod = User.objects.create_user('mod', role_type='MAINTAINER')
        self.machine = Machine.objects.create(vendor='Test', model_name='Laptop', series='One')
        self.client.force_login(self.owner)

    def test_submission_rejects_privileged_fields_and_invalid_values(self):
        for field, value in [('is_verified','True'), ('machine_id','2'), ('id','9'),
                             ('ram_base_gb','-2'), ('ram_base_gb','lots'), ('battery_wh','nan'),
                             ('cpu_manufacturer','OTHER')]:
            with self.subTest(field=field, value=value):
                response = self.client.post(f'/machines/pk/{self.machine.pk}/suggest-spec/',
                    {'field_name': field, 'suggested_value': value})
                self.assertEqual(response.status_code, 400)
        self.assertFalse(SpecSuggestion.objects.exists())

    def test_review_revalidates_existing_malicious_suggestion(self):
        suggestion = SpecSuggestion.objects.create(machine=self.machine, suggested_by=self.owner,
            field_name='is_verified', suggested_value='True')
        self.client.force_login(self.mod)
        response = self.client.post('/mod/specs/', {'suggestion_id': suggestion.pk, 'action': 'accept'})
        self.assertEqual(response.status_code, 400)
        self.assertFalse(MachineSpec.objects.exists())

    def test_review_applies_typed_value_and_is_idempotent(self):
        suggestion = SpecSuggestion.objects.create(machine=self.machine, suggested_by=self.owner,
            field_name='ram_base_gb', suggested_value='16')
        self.client.force_login(self.mod)
        for _ in range(2):
            self.assertEqual(self.client.post('/mod/specs/', {'suggestion_id': suggestion.pk, 'action': 'accept'}).status_code, 302)
        self.assertEqual(MachineSpec.objects.get(machine=self.machine).ram_base_gb, 16)
        suggestion.refresh_from_db()
        self.assertEqual(suggestion.reviewed_by, self.mod)
        self.assertEqual(self.client.post('/mod/specs/', {'suggestion_id': suggestion.pk, 'action': 'reject'}).status_code, 409)

    def test_self_review_denied(self):
        suggestion = SpecSuggestion.objects.create(machine=self.machine, suggested_by=self.mod,
            field_name='ram_base_gb', suggested_value='16')
        self.client.force_login(self.mod)
        self.assertEqual(self.client.post('/mod/specs/', {'suggestion_id': suggestion.pk, 'action': 'accept'}).status_code, 403)
