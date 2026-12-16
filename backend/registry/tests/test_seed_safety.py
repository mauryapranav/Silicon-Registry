from io import StringIO

from django.core.management import call_command
from django.core.management.base import CommandError
from django.test import TestCase, override_settings

from registry.management.commands.seed_data import Command
from registry.models import User


class SeedSafetyTests(TestCase):
    def test_seed_is_disabled_by_default(self):
        with self.assertRaises(CommandError):
            call_command('seed_data', stdout=StringIO())
        self.assertFalse(User.objects.exists())

    @override_settings(ALLOW_DEMO_SEED=True, DEBUG=False)
    def test_opt_in_does_not_enable_seed_in_production(self):
        with self.assertRaises(CommandError):
            call_command('seed_data', stdout=StringIO())
        self.assertFalse(User.objects.exists())

    def test_existing_accounts_are_not_reset(self):
        user = User.objects.create_user('tuxlover', password='original-secret', positive_score=7)
        command = Command(stdout=StringIO())
        command._seed_users()
        user.refresh_from_db()
        self.assertTrue(user.check_password('original-secret'))
        self.assertEqual(user.positive_score, 7)

    def test_demo_users_do_not_get_shared_passwords(self):
        users = Command(stdout=StringIO())._seed_users()
        self.assertTrue(all(not user.has_usable_password() for user in users.values()))
