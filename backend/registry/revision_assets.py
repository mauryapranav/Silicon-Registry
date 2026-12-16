import io
from pathlib import Path

from django.core.exceptions import PermissionDenied, ValidationError
from django.db import transaction
from django.http import Http404, HttpResponse
from PIL import Image, ImageOps, UnidentifiedImageError
from rest_framework.parsers import MultiPartParser
from rest_framework.response import Response

from . import contributions as workflow
from .contribution_api import PrivateView
from .models import Draft, RevisionAsset
from .moderation import require_reviewer
from django.utils.http import content_disposition_header
from django.views.decorators.http import require_GET


MAX_BYTES = 5 * 1024 * 1024
IMAGE_FORMATS = {'PNG': '.png', 'JPEG': '.jpg', 'WEBP': '.webp'}


def sanitize(upload):
    if not upload or not 0 < upload.size <= MAX_BYTES:
        raise ValidationError('Choose a file no larger than 5 MiB.')
    filename = "".join(character for character in Path(upload.name).name if character.isprintable())
    content = upload.read(MAX_BYTES + 1)
    if len(content) > MAX_BYTES:
        raise ValidationError('Maximum file size is 5 MiB.')
    if Path(filename).suffix.lower() == '.txt':
        try:
            text = content.decode('utf-8')
        except UnicodeDecodeError as exc:
            raise ValidationError('Text evidence must use UTF-8.') from exc
        if '\x00' in text:
            raise ValidationError('Text evidence contains binary data.')
        return filename[:195], 'text/plain', content
    try:
        with Image.open(io.BytesIO(content)) as image:
            source_format = image.format
            if source_format not in IMAGE_FORMATS or image.width * image.height > 12_000_000:
                raise ValidationError('Choose a PNG, JPEG, or WebP image smaller than 12 megapixels.')
            normalized = ImageOps.exif_transpose(image).convert('RGB')
            normalized.info.clear()
            output = io.BytesIO()
            normalized.save(output, format=source_format)
    except (OSError, UnidentifiedImageError, Image.DecompressionBombError) as exc:
        raise ValidationError('Choose a valid PNG, JPEG, WebP or UTF-8 text file.') from exc
    content = output.getvalue()
    if len(content) > MAX_BYTES:
        raise ValidationError('The processed image exceeds 5 MiB.')
    return Path(filename).stem[:190] + IMAGE_FORMATS[source_format], 'image/' + source_format.lower(), content


class DraftAssetsView(PrivateView):
    parser_classes = [MultiPartParser]

    @transaction.atomic
    def post(self, request, pk):
        draft = Draft.objects.select_for_update().get(pk=pk, owner=request.user)
        try:
            version = int(request.data.get('version', ''))
        except ValueError as exc:
            raise ValidationError('Provide the saved draft version.') from exc
        workflow.version_check(draft, version)
        if draft.assets.count() >= 5:
            raise ValidationError('A draft can contain at most five files.')
        filename, media_type, content = sanitize(request.FILES.get('file'))
        RevisionAsset.objects.create(draft=draft, filename=filename, media_type=media_type,
                                     content=content, size=len(content))
        draft.version += 1
        draft.save(update_fields=['version', 'updated_at'])
        return Response(workflow.draft_data(draft), status=201)


class DraftAssetDeleteView(PrivateView):
    @transaction.atomic
    def delete(self, request, pk, asset_id):
        draft = Draft.objects.select_for_update().get(pk=pk, owner=request.user)
        workflow.version_check(draft, request.data.get('version'))
        draft.assets.get(pk=asset_id).delete()
        draft.version += 1
        draft.save(update_fields=['version', 'updated_at'])
        return Response(workflow.draft_data(draft))


@require_GET
def revision_asset(request, pk):
    fields = RevisionAsset.objects.defer('content').select_related(
        'draft', 'revision__report__publication',
    )
    try:
        asset = fields.get(pk=pk)
    except RevisionAsset.DoesNotExist as exc:
        raise Http404 from exc
    actor = request.user
    if asset.draft_id:
        permitted = actor.is_authenticated and actor.is_active and asset.draft.owner_id == actor.pk
    else:
        report = asset.revision.report
        publication = report.publication
        permitted = (publication.current_id == asset.revision_id and not publication.retracted)
        permitted = permitted or (actor.is_authenticated and actor.is_active and report.user_id == actor.pk)
        if not permitted:
            try:
                require_reviewer(actor)
                permitted = True
            except PermissionDenied:
                pass
    if not permitted:
        raise Http404
    response = HttpResponse(bytes(asset.content), content_type='application/octet-stream')
    response['Content-Disposition'] = content_disposition_header(True, asset.filename)
    response['Cache-Control'] = 'private, no-store'
    response['X-Content-Type-Options'] = 'nosniff'
    return response
