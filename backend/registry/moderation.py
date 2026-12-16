"""Transactional legacy moderation boundary, shared by views and admin.

Revision-based publication will replace this report-level transition later.
No signal, serializer, or admin form should write accounting fields directly.
"""
from django.core.cache import cache
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import transaction
from django.db.models import F
from django.utils import timezone

from .models import Report, ReportDecision, TrustEvent, User


class DecisionConflict(Exception):
    pass


def require_reviewer(actor):
    if not actor.is_authenticated or not actor.is_active or not (
        actor.is_superuser or actor.role_type in (User.RoleType.ADMIN, User.RoleType.MAINTAINER)
    ):
        raise PermissionDenied('Moderator access required.')


@transaction.atomic
def decide_report(*, actor, report_id, verdict, reason):
    require_reviewer(actor)
    if verdict not in ('APPROVED', 'REJECTED'):
        raise ValidationError('Invalid report decision.')
    reason = reason.strip()
    if not reason or len(reason) > 2000:
        raise ValidationError('A decision reason of 1 to 2000 characters is required.')
    report = Report.objects.select_for_update().get(pk=report_id)
    if hasattr(report, 'publication'):
        raise DecisionConflict('Review this report through the revision queue.')
    if report.user_id == actor.pk:
        raise PermissionDenied('You cannot review your own report.')
    if report.status != Report.ModerationStatus.PENDING:
        if report.status == verdict:
            return report  # Existing final states never earn a new reward.
        raise DecisionConflict('This report already has a different final decision.')
    if ReportDecision.objects.filter(report=report).exists():
        raise DecisionConflict('A decision already exists for this report.')
    ReportDecision.objects.create(report=report, reviewer=actor, verdict=verdict, reason=reason)
    Report.objects.filter(pk=report.pk).update(status=verdict, updated_at=timezone.now())
    if verdict == 'APPROVED' and report.user_id:
        event, created = TrustEvent.objects.get_or_create(
            cause_key=f'report:{report.pk}:first-approval',
            defaults={'user_id': report.user_id, 'event_type': 'REPORT_APPROVED',
                      'points_delta': 1, 'accounted': True, 'approved_by': actor,
                      'notes': f'First approval of report #{report.pk}.'},
        )
        if created:
            User.objects.filter(pk=report.user_id).update(positive_score=F('positive_score') + 1)
    report.status = verdict
    transaction.on_commit(lambda: cache.delete('homepage_stats'))
    return report


@transaction.atomic
def approve_penalty(*, actor, event_id):
    require_reviewer(actor)
    event = TrustEvent.objects.select_for_update().get(pk=event_id)
    if event.points_delta >= 0:
        raise ValidationError('Only negative trust events can be approved as penalties.')
    if event.user_id == actor.pk:
        raise PermissionDenied('You cannot review your own trust event.')
    if event.accounted:
        return event
    TrustEvent.objects.filter(pk=event.pk).update(
        mod_penalty_approved=True, approved_by=actor, accounted=True,
    )
    User.objects.filter(pk=event.user_id).update(negative_score=F('negative_score') - event.points_delta)
    event.mod_penalty_approved = True
    event.accounted = True
    event.approved_by = actor
    return event
