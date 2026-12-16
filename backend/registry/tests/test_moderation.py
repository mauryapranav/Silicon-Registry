from django.test import TestCase
from django.contrib import admin
from django.core.exceptions import PermissionDenied
from django.test import RequestFactory
from unittest.mock import patch

from registry.models import Component, Report, ReportDecision, TrustEvent, User
from registry.moderation import decide_report
from registry.admin import approve_reports, approve_penalties


class ModerationTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.author = User.objects.create_user('author')
        cls.reviewer = User.objects.create_user('reviewer', role_type='MAINTAINER')
        cls.component = Component.objects.create(type='WIFI', name='Test chip')

    def setUp(self):
        self.report = Report.objects.create(user=self.author, component=self.component,
            report_type='COMPONENT_ONLY', title='Evidence', description='Actual test')
        self.client.force_login(self.reviewer)

    def decide(self, verdict='approve', reason='Evidence checked'):
        return self.client.post(f'/mod/reports/{self.report.pk}/{verdict}/', {'reason': reason})

    def test_low_trust_report_can_be_approved_and_awarded_once(self):
        for _ in range(2):
            self.assertEqual(self.decide().status_code, 302)
        self.report.refresh_from_db()
        self.author.refresh_from_db()
        self.assertEqual(self.report.status, 'APPROVED')
        self.assertEqual(self.author.positive_score, 1)
        self.assertEqual(TrustEvent.objects.filter(user=self.author).count(), 1)

    def test_rejection_stays_rejected_without_penalty(self):
        self.assertEqual(self.decide('reject').status_code, 302)
        self.report.refresh_from_db()
        self.assertEqual(self.report.status, 'REJECTED')
        self.assertFalse(TrustEvent.objects.exists())

    def test_conflicting_final_decision_is_rejected(self):
        self.decide()
        self.assertEqual(self.decide('reject').status_code, 409)
        self.report.refresh_from_db()
        self.assertEqual(self.report.status, 'APPROVED')

    def test_self_review_is_denied(self):
        Report.objects.filter(pk=self.report.pk).update(user=self.reviewer)
        self.assertEqual(self.decide().status_code, 403)
        self.report.refresh_from_db()
        self.assertEqual(self.report.status, 'PENDING')

    def test_reason_required(self):
        self.assertEqual(self.decide(reason='  ').status_code, 400)
        self.report.refresh_from_db()
        self.assertEqual(self.report.status, 'PENDING')

    def test_legacy_approved_record_does_not_get_another_award(self):
        Report.objects.filter(pk=self.report.pk).update(status='APPROVED')
        self.decide()
        self.assertFalse(TrustEvent.objects.exists())

    def test_penalty_retries_and_later_save_do_not_double_charge(self):
        event = TrustEvent.objects.create(user=self.author,
            event_type='REPORT_REJECTED_PENALTY', points_delta=-3)
        for _ in range(2):
            response = self.client.post('/mod/trust/', {'event_id': event.pk})
            self.assertEqual(response.status_code, 302)
        event.refresh_from_db()
        event.notes = 'Audit annotation'
        event.save()
        self.author.refresh_from_db()
        self.assertEqual(self.author.negative_score, 3)

    def test_positive_event_cannot_be_used_as_penalty(self):
        event = TrustEvent.objects.create(user=self.author,
            event_type='REPORT_APPROVED', points_delta=3)
        self.assertEqual(self.client.post('/mod/trust/', {'event_id': event.pk}).status_code, 400)
        self.author.refresh_from_db()
        self.assertEqual(self.author.negative_score, 0)

    def test_regular_model_save_has_no_accounting_side_effects(self):
        TrustEvent.objects.create(user=self.author, event_type='REPORT_APPROVED', points_delta=5)
        self.author.refresh_from_db()
        self.assertEqual(self.author.positive_score, 0)

    def test_decision_records_reviewer_and_original_reason(self):
        self.decide(reason='Checked kernel and chip identity')
        self.decide(reason='Retry must not rewrite the original reason')
        decision = ReportDecision.objects.get(report=self.report)
        self.assertEqual(decision.reviewer, self.reviewer)
        self.assertEqual(decision.reason, 'Checked kernel and chip identity')

    def test_service_enforces_permissions_without_view(self):
        with self.assertRaises(PermissionDenied):
            decide_report(actor=self.author, report_id=self.report.pk,
                          verdict='APPROVED', reason='Unauthorized')

    def test_accounting_failure_rolls_back_decision_and_status(self):
        with patch('registry.moderation.TrustEvent.objects.get_or_create', side_effect=RuntimeError('Storage failed')):
            with self.assertRaises(RuntimeError):
                decide_report(actor=self.reviewer, report_id=self.report.pk,
                              verdict='APPROVED', reason='Checked')
        self.report.refresh_from_db()
        self.author.refresh_from_db()
        self.assertEqual(self.report.status, 'PENDING')
        self.assertFalse(ReportDecision.objects.exists())
        self.assertEqual(self.author.positive_score, 0)

    def test_admin_report_action_uses_same_workflow(self):
        request = RequestFactory().post('/admin/')
        request.user = self.reviewer
        for _ in range(2):
            approve_reports(admin.site._registry[Report], request, Report.objects.filter(pk=self.report.pk))
        self.author.refresh_from_db()
        self.assertEqual(self.author.positive_score, 1)
        self.assertEqual(ReportDecision.objects.count(), 1)

    def test_admin_penalty_action_uses_same_workflow(self):
        event = TrustEvent.objects.create(user=self.author,
            event_type='REPORT_REJECTED_PENALTY', points_delta=-2)
        request = RequestFactory().post('/admin/')
        request.user = self.reviewer
        for _ in range(2):
            approve_penalties(admin.site._registry[TrustEvent], request, TrustEvent.objects.filter(pk=event.pk))
        self.author.refresh_from_db()
        self.assertEqual(self.author.negative_score, 2)

    def test_admin_cannot_edit_accounting_or_final_decision_fields(self):
        request = RequestFactory().get('/admin/')
        request.user = self.reviewer
        user_fields = admin.site._registry[User].get_readonly_fields(request, self.author)
        self.assertIn('positive_score', user_fields)
        self.assertIn('negative_score', user_fields)
        report_fields = admin.site._registry[Report].get_readonly_fields(request, self.report)
        self.assertIn('status', report_fields)
        self.assertFalse(admin.site._registry[TrustEvent].has_add_permission(request))
        self.assertFalse(admin.site._registry[ReportDecision].has_delete_permission(request))

    def test_stale_profile_save_cannot_erase_new_accounting(self):
        stale = User.objects.get(pk=self.author.pk)
        self.decide()
        stale.bio = 'Unrelated profile edit'
        stale.save()
        stale.refresh_from_db()
        self.assertEqual(stale.positive_score, 1)
        self.assertEqual(stale.bio, 'Unrelated profile edit')

    def test_stale_admin_report_save_cannot_reset_decision(self):
        stale = Report.objects.get(pk=self.report.pk)
        self.decide()
        request = RequestFactory().post('/admin/')
        request.user = self.reviewer
        stale.title = 'Unrelated title edit'
        admin.site._registry[Report].save_model(request, stale, None, change=True)
        stale.refresh_from_db()
        self.assertEqual(stale.status, 'APPROVED')
        self.assertEqual(self.decide().status_code, 302)
        self.author.refresh_from_db()
        self.assertEqual(self.author.positive_score, 1)

    def test_stale_admin_user_save_cannot_erase_penalty(self):
        stale = User.objects.get(pk=self.author.pk)
        event = TrustEvent.objects.create(user=self.author, event_type='REPORT_REJECTED_PENALTY', points_delta=-2)
        self.client.post('/mod/trust/', {'event_id': event.pk})
        request = RequestFactory().post('/admin/')
        request.user = self.reviewer
        stale.bio = 'Unrelated edit'
        admin.site._registry[User].save_model(request, stale, None, change=True)
        stale.refresh_from_db()
        self.assertEqual(stale.negative_score, 2)

    def test_stale_event_annotation_cannot_reopen_accounted_penalty(self):
        event = TrustEvent.objects.create(user=self.author, event_type='REPORT_REJECTED_PENALTY', points_delta=-3)
        stale = TrustEvent.objects.get(pk=event.pk)
        self.client.post('/mod/trust/', {'event_id': event.pk})
        stale.notes = 'Annotation from an old form'
        stale.save()
        self.client.post('/mod/trust/', {'event_id': event.pk})
        self.author.refresh_from_db()
        self.assertEqual(self.author.negative_score, 3)
        event.refresh_from_db()
        self.assertTrue(event.accounted)
