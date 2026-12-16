"""Typed catalog proposals; never apply arbitrary model attributes."""
import math

from django.core.exceptions import PermissionDenied, ValidationError
from django.core.validators import URLValidator
from django.db import transaction

from .models import Machine, MachineSpec, SpecSuggestion
from .moderation import DecisionConflict, require_reviewer


SPEC_FIELDS = (
    'cpu_name', 'cpu_manufacturer', 'cpu_generation', 'cpu_series_tier',
    'gpu_name', 'gpu_manufacturer', 'gpu_generation', 'gpu_type',
    'ram_type', 'ram_speed_mhz', 'ram_base_gb', 'ram_max_gb',
    'storage_type', 'storage_base_gb', 'storage_max_gb',
    'display_size_inches', 'display_resolution', 'display_panel_type', 'battery_wh',
)


def validate_spec_value(field_name, raw):
    if field_name not in SPEC_FIELDS:
        raise ValidationError('This specification field cannot be proposed.')
    if not isinstance(raw, str) or not raw.strip() or len(raw) > 200:
        raise ValidationError('A value of 1 to 200 characters is required.')
    value = MachineSpec._meta.get_field(field_name).clean(raw.strip(), None)
    if isinstance(value, (int, float)) and (not math.isfinite(value) or value <= 0):
        raise ValidationError('Numeric specifications must be finite and greater than zero.')
    return value


def propose_spec(*, actor, machine, field_name, value, source_url=''):
    if not actor.is_authenticated or not actor.is_active:
        raise PermissionDenied
    validate_spec_value(field_name, value)
    if source_url:
        URLValidator(schemes=['https', 'http'])(source_url)
    proposal = SpecSuggestion(machine=machine, suggested_by=actor, field_name=field_name,
        suggested_value=value.strip(), source_url=source_url or '', status='PENDING')
    proposal.full_clean()
    proposal.save()
    return proposal


@transaction.atomic
def review_spec(*, actor, suggestion_id, verdict):
    require_reviewer(actor)
    if verdict not in ('ACCEPTED', 'REJECTED'):
        raise ValidationError('Invalid specification decision.')
    proposal = SpecSuggestion.objects.select_for_update().get(pk=suggestion_id)
    if proposal.suggested_by_id == actor.pk:
        raise PermissionDenied('You cannot review your own proposal.')
    if proposal.status != 'PENDING':
        if proposal.status == verdict:
            return proposal
        raise DecisionConflict('This proposal already has a different final decision.')
    if verdict == 'ACCEPTED':
        value = validate_spec_value(proposal.field_name, proposal.suggested_value)
        # Lock the parent even when its one-to-one spec does not yet exist.
        Machine.objects.select_for_update().get(pk=proposal.machine_id)
        spec, _ = MachineSpec.objects.get_or_create(machine_id=proposal.machine_id)
        setattr(spec, proposal.field_name, value)
        spec.full_clean()
        spec.save(update_fields=[proposal.field_name])
    SpecSuggestion.objects.filter(pk=proposal.pk).update(status=verdict, reviewed_by=actor)
    proposal.status = verdict
    return proposal
