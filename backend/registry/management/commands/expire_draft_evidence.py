from datetime import timedelta

from django.core.management.base import BaseCommand
from django.db import transaction
from django.utils import timezone

from registry.models import Draft, RevisionAsset


class Command(BaseCommand):
    help = 'List or remove evidence uploads from drafts untouched for seven days.'

    def add_arguments(self, parser):
        parser.add_argument('--apply', action='store_true')

    def handle(self, *args, **options):
        cutoff = timezone.now() - timedelta(days=7)
        drafts = Draft.objects.filter(updated_at__lt=cutoff, assets__isnull=False).distinct()
        if not options['apply']:
            count = RevisionAsset.objects.filter(draft__in=drafts).count()
            self.stdout.write(f'{count} expired draft evidence files (dry run).')
            return
        removed = 0
        with transaction.atomic():
            ids = list(drafts.values_list('pk', flat=True))
            for draft in Draft.objects.filter(pk__in=ids, updated_at__lt=cutoff).select_for_update():
                count, _ = draft.assets.all().delete()
                if count:
                    draft.version += 1
                    draft.save(update_fields=['version', 'updated_at'])
                removed += count
        self.stdout.write(f'Removed {removed} expired draft evidence files.')
