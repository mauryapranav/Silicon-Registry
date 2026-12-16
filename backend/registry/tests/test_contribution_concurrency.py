from concurrent.futures import ThreadPoolExecutor
from threading import Barrier

from django.db import close_old_connections, connections
from django.test import TransactionTestCase, skipUnlessDBFeature

from registry.contributions import Conflict, decide, open_draft, save_draft, submit
from registry.models import ReviewDecision, TrustEvent, User


class ConcurrentReviewTests(TransactionTestCase):
    @skipUnlessDBFeature('has_select_for_update')
    def test_competing_reviewers_record_one_decision_and_one_reward(self):
        owner = User.objects.create_user('owner')
        reviewers = [User.objects.create_user(f'reviewer-{i}', role_type='MAINTAINER') for i in range(2)]
        draft = open_draft(actor=owner)
        draft = save_draft(actor=owner, draft_id=draft['id'], version=draft['version'], document={
            'title': 'Test desktop', 'subject': {'kind':'custom', 'label':'Test configuration'},
            'environment': {'distro_release':'Fedora 43', 'kernel':'6.17.1', 'test_date':'2026-01-01'},
            'observations': [{'feature':'boot', 'outcome':'works'}],
        })
        revision = submit(actor=owner, draft_id=draft['id'], version=draft['version'], operation_key='submit')
        barrier = Barrier(2)

        def review(actor):
            close_old_connections()
            try:
                barrier.wait(timeout=5)
                decide(actor=actor, revision_id=revision['id'], verdict='approve',
                       reason='Reviewed evidence', operation_key='review')
                return 'approved'
            except Conflict:
                return 'conflict'
            finally:
                connections.close_all()

        with ThreadPoolExecutor(max_workers=2) as pool:
            self.assertCountEqual(pool.map(review, reviewers), ['approved', 'conflict'])
        self.assertEqual(ReviewDecision.objects.filter(revision_id=revision['id']).count(), 1)
        self.assertEqual(TrustEvent.objects.filter(user=owner, points_delta=1).count(), 1)
        owner.refresh_from_db()
        self.assertEqual(owner.positive_score, 1)
