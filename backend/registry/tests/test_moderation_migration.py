from django.db import connection
from django.db.migrations.executor import MigrationExecutor
from django.test import TransactionTestCase


class AccountingMigrationTests(TransactionTestCase):
    def test_legacy_balances_are_preserved_and_accounted_events_not_replayed(self):
        old = [('registry', '0003_component_spec_slugs_indexes')]
        new = [('registry', '0004_moderation_accounting')]
        executor = MigrationExecutor(connection)
        executor.migrate(old)
        try:
            apps = executor.loader.project_state(old).apps
            user = apps.get_model('registry', 'User').objects.create(
                username='legacy', positive_score=17, negative_score=11,
            )
            events = apps.get_model('registry', 'TrustEvent').objects
            reward = events.create(user=user, event_type='REPORT_APPROVED', points_delta=5)
            applied = events.create(user=user, event_type='REPORT_REJECTED_PENALTY',
                                    points_delta=-3, mod_penalty_approved=True)
            pending = events.create(user=user, event_type='REPORT_REJECTED_PENALTY', points_delta=-2)
            executor = MigrationExecutor(connection)
            executor.migrate(new)
            apps = executor.loader.project_state(new).apps
            migrated = apps.get_model('registry', 'User').objects.get(pk=user.pk)
            self.assertEqual((migrated.positive_score, migrated.negative_score), (17, 11))
            events = apps.get_model('registry', 'TrustEvent').objects
            self.assertTrue(events.get(pk=reward.pk).accounted)
            self.assertTrue(events.get(pk=applied.pk).accounted)
            self.assertFalse(events.get(pk=pending.pk).accounted)
            self.assertFalse(apps.get_model('registry', 'ReportDecision').objects.exists())
        finally:
            executor = MigrationExecutor(connection)
            executor.migrate(executor.loader.graph.leaf_nodes())
