from pathlib import Path

from django.http import FileResponse, Http404
from django.shortcuts import get_object_or_404

from .models import ReportAttachment


def download_attachment(request, pk):
    asset = get_object_or_404(ReportAttachment.objects.select_related('report__publication'), pk=pk)
    actor = request.user
    can_review = actor.is_authenticated and actor.is_active and (
        actor.is_superuser or actor.role_type in ('ADMIN', 'MAINTAINER'))
    owns = actor.is_authenticated and actor.is_active and asset.report.user_id == actor.pk
    publication = getattr(asset.report, 'publication', None)
    legacy_visible = asset.report.status == 'APPROVED' and (
        publication is None or (publication.legacy_approved and not publication.retracted))
    if not legacy_visible and not (owns or can_review):
        raise Http404
    try:
        handle = asset.file.open('rb')
    except (FileNotFoundError, OSError) as exc:
        raise Http404 from exc
    response = FileResponse(handle, as_attachment=True,
        filename=Path(asset.original_filename).name or 'evidence', content_type='application/octet-stream')
    response['Cache-Control'] = 'private, no-store'
    response['X-Content-Type-Options'] = 'nosniff'
    return response
