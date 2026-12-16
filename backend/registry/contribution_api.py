from django.core.exceptions import ObjectDoesNotExist, ValidationError
from django.db import transaction
from rest_framework import permissions
from rest_framework.response import Response
from rest_framework.views import APIView

from . import contributions as workflow
from .models import Draft, Revision, RevisionState
from .moderation import require_reviewer


class PrivateView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def initial(self, request, *args, **kwargs):
        super().initial(request, *args, **kwargs)
        if request.method in ('POST', 'PUT', 'DELETE') and not hasattr(request.data, 'get'):
            raise ValidationError('Request body must be an object.')

    def finalize_response(self, request, response, *args, **kwargs):
        response = super().finalize_response(request, response, *args, **kwargs)
        response['Cache-Control'] = 'private, no-store'
        return response

    def handle_exception(self, exc):
        if isinstance(exc, ObjectDoesNotExist):
            return Response({'error': 'Contribution not found.'}, status=404)
        if isinstance(exc, ValidationError):
            return Response({'error': ' '.join(exc.messages)}, status=400)
        if isinstance(exc, workflow.Conflict):
            return Response({'error': str(exc)}, status=409)
        return super().handle_exception(exc)


class DraftListView(PrivateView):
    def post(self, request):
        report_id = request.data.get('report_id')
        if report_id is not None and (type(report_id) is not int or report_id < 1):
            raise ValidationError('Invalid report ID.')
        return Response(workflow.open_draft(actor=request.user, report_id=report_id), status=201)


class DraftDetailView(PrivateView):
    def get(self, request, pk):
        draft = Draft.objects.get(pk=pk, owner=request.user)
        return Response(workflow.draft_data(draft))

    def put(self, request, pk):
        Draft.objects.get(pk=pk, owner=request.user)
        return Response(workflow.save_draft(actor=request.user, draft_id=pk,
            version=request.data.get('version'), document=request.data.get('document')))


    @transaction.atomic
    def delete(self, request, pk):
        draft = Draft.objects.select_for_update().get(pk=pk, owner=request.user)
        workflow.version_check(draft, request.data.get('version'))
        draft.delete()
        return Response(status=204)

class DraftPreviewView(PrivateView):
    def post(self, request, pk):
        Draft.objects.get(pk=pk, owner=request.user)
        return Response(workflow.preview(actor=request.user, draft_id=pk,
            version=request.data.get('version')))


class DraftSubmitView(PrivateView):
    def post(self, request, pk):
        return Response(workflow.submit(actor=request.user, draft_id=pk,
            version=request.data.get('version'), operation_key=request.data.get('operation_key')), status=201)


class ContributionsView(PrivateView):
    def get(self, request):
        drafts = Draft.objects.filter(owner=request.user).order_by('-updated_at')[:50]
        revisions = Revision.objects.filter(report__user=request.user).select_related('report__publication').order_by('-pk')[:50]
        return Response({'drafts': [workflow.draft_data(row) for row in drafts],
                         'revisions': [workflow.revision_data(row) | {'status': 'retracted'}
                                       if row.report.publication.retracted else workflow.revision_data(row)
                                       for row in revisions]})


class ModerationQueueView(PrivateView):
    def get(self, request):
        require_reviewer(request.user)
        pending = RevisionState.objects.exclude(report__user=request.user).select_related(
            'revision', 'report__publication__current').order_by('pk')[:50]
        return Response([workflow.revision_data(row.revision) | {
            'previous_publication': row.report.publication.current.document if row.report.publication.current_id else None,
        } for row in pending])


class RevisionDecisionView(PrivateView):
    def post(self, request, pk):
        return Response(workflow.decide(actor=request.user, revision_id=pk,
            verdict=request.data.get('verdict'), reason=request.data.get('reason'),
            operation_key=request.data.get('operation_key')))


class ReportRetractView(PrivateView):
    def post(self, request, pk):
        return Response(workflow.retract(actor=request.user, report_id=pk,
            reason=request.data.get('reason'), operation_key=request.data.get('operation_key')))
