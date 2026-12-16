from django.core.management.base import BaseCommand
from django.db import transaction

from registry.models import Publication, Report


class Command(BaseCommand):
    help = 'Inventory legacy reports and optionally mark existing approvals. No historical test facts are inferred.'

    def add_arguments(self, parser):
        parser.add_argument('--apply', action='store_true', help='Record legacy approval provenance.')

    def handle(self, *args, **options):
        legacy = Report.objects.exclude(pk__in=Publication.objects.values("report_id")).order_by('pk')
        scope = legacy.filter(status=Report.ModerationStatus.APPROVED)
        self.stdout.write(f'Legacy reports without publication metadata: {legacy.count()}')
        self.stdout.write(f'Existing public reports eligible for markers: {scope.count()}')
        self.stdout.write(f'Eligible reports with no recorded kernel: {scope.filter(kernel_version__isnull=True).count() + scope.filter(kernel_version="").count()}')
        self.stdout.write('Pending and rejected reports remain private in their existing state.')
        if not options['apply']:
            self.stdout.write('Dry run. No changes written.')
            return
        created = 0
        with transaction.atomic():
            for report in scope.select_for_update().iterator(chunk_size=500):
                if report.status != Report.ModerationStatus.APPROVED:
                    continue
                _, inserted = Publication.objects.get_or_create(report=report, defaults={'legacy_approved': True})
                created += int(inserted)
        self.stdout.write(f'Created {created} legacy approval markers.')
