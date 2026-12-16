from django.core.exceptions import PermissionDenied, ValidationError
from django.db import transaction
from django.db.models import Q
from rest_framework.response import Response

from .contribution_api import PrivateView
from .contributions import Conflict
from .models import CatalogProposal, Component, Machine
from .moderation import require_reviewer


def text_field(data, key, limit, required=True):
    value = data.get(key, '')
    if not isinstance(value, str) or len(value.strip()) > limit or (required and not value.strip()):
        raise ValidationError(f'Enter a valid {key.replace("_", " ")}.')
    return value.strip()


def serialize(proposal):
    return {'id': proposal.pk, 'kind': proposal.kind, 'label': proposal.label,
            'source_notes': proposal.source_notes, 'status': proposal.status,
            'catalog_id': proposal.machine_id or proposal.component_id, 'reason': proposal.reason}


class CatalogProposalsView(PrivateView):
    def get(self, request):
        proposals = CatalogProposal.objects.filter(owner=request.user).order_by('-pk')[:50]
        return Response([serialize(row) for row in proposals])

    @transaction.atomic
    def post(self, request):
        kind = request.data.get('kind')
        if kind not in ('machine', 'component'):
            raise ValidationError('Choose a computer or component.')
        label = text_field(request.data, 'label', 200)
        notes = text_field(request.data, 'source_notes', 2000, required=False)
        if CatalogProposal.objects.filter(owner=request.user, status='pending').count() >= 20:
            raise ValidationError('Wait for review of one of your pending proposals.')
        proposal, created = CatalogProposal.objects.get_or_create(
            owner=request.user, status='pending', kind=kind, label=label, defaults={'source_notes': notes},
        )
        if kind == 'machine':
            matches = Machine.objects.filter(Q(model_name__icontains=label) | Q(slug__iexact=label))[:5]
        else:
            matches = Component.objects.filter(Q(name__icontains=label) | Q(slug__iexact=label))[:5]
        return Response({**serialize(proposal), 'possible_matches': [{'id': item.pk, 'label': str(item)} for item in matches]},
                        status=201 if created else 200)


class CatalogProposalQueueView(PrivateView):
    def get(self, request):
        require_reviewer(request.user)
        rows = CatalogProposal.objects.filter(status='pending').exclude(owner=request.user).order_by('pk')[:50]
        return Response([serialize(row) for row in rows])


class CatalogProposalDecisionView(PrivateView):
    @transaction.atomic
    def post(self, request, pk):
        require_reviewer(request.user)
        proposal = CatalogProposal.objects.select_for_update().get(pk=pk)
        if proposal.owner_id == request.user.pk:
            raise PermissionDenied('You cannot review your own catalog proposal.')
        if proposal.status != 'pending':
            raise Conflict('This proposal already has a decision.')
        verdict = request.data.get('verdict')
        if verdict not in ('accept', 'reject'):
            raise ValidationError('Choose an accept or reject decision.')
        reason = text_field(request.data, 'reason', 2000)
        if verdict == 'accept':
            catalog_id = request.data.get('catalog_id')
            if type(catalog_id) is not int or not 0 < catalog_id < 10**15:
                raise ValidationError('Choose an existing catalog ID.')
            model = Machine if proposal.kind == 'machine' else Component
            item = model.objects.get(pk=catalog_id)
            setattr(proposal, proposal.kind, item)
        proposal.status = 'accepted' if verdict == 'accept' else 'rejected'
        proposal.reviewer = request.user
        proposal.reason = reason
        proposal.save(update_fields=['status', 'reviewer', 'reason', 'machine', 'component'])
        return Response(serialize(proposal))
