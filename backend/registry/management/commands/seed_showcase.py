from datetime import timedelta

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils import timezone

from registry.contributions import decide, open_draft, save_draft, submit
from registry.models import Distro, HardwareVariant, Machine, Report, User


FIXTURES = (
    ('Firline', 'Fieldbook 14', 'SREG-DEMO-F14', (
        ('Ubuntu 24.04', '6.8.0', ('works', 'works', 'works', 'fails', 'issues', 'works')),
        ('Ubuntu 24.04', '6.8.0', ('works', 'works', 'works', 'fails', 'works', 'works')),
        ('Fedora 43', '6.17.1', ('works', 'workaround', 'works', 'not_tested', 'works', 'works')),
    )),
    ('Moraine', 'Studio 15', 'SREG-DEMO-S15', (
        ('Ubuntu 24.04', '6.8.0', ('works', 'issues', 'works', 'works', 'works', 'not_tested')),
        ('Fedora 43', '6.17.1', ('works', 'works', 'works', 'works', 'issues', 'works')),
    )),
    ('Alder', 'Trailbook 13', 'SREG-DEMO-T13', (
        ('Ubuntu 24.04', '6.8.0', ('workaround', 'works', 'works', 'not_present', 'issues', 'fails')),
        ('Fedora 43', '6.17.1', ('works', 'works', 'works', 'not_present', 'works', 'works')),
    )),
)
FEATURES = ('wifi', 'bluetooth', 'graphics', 'fingerprint_reader', 'battery_management', 'webcam')


class Command(BaseCommand):
    help = 'Populate the dedicated, empty demo database with explicitly fictional data.'

    @transaction.atomic
    def handle(self, *args, **options):
        database = settings.DATABASES['default']
        if not settings.DEBUG or not getattr(settings, 'REGISTRY_DEMO_DATA', False) or database['NAME'] != 'silicon_registry_demo':
            raise CommandError('Use the dedicated demo Compose profile and database.')
        if Machine.objects.exists() or Report.objects.exists() or User.objects.exists() or Distro.objects.exists():
            raise CommandError('Demo seed requires an empty database. Existing data was preserved.')

        for name, release in (('Ubuntu', '24.04'), ('Fedora', '43')):
            Distro.objects.create(name=name, version=release)
        reviewer = User.objects.create_user('demo-reviewer', role_type='MAINTAINER')
        contributors = [User.objects.create_user(f'demo-tester-{i}') for i in range(1, 4)]
        date = (timezone.localdate() - timedelta(days=7)).isoformat()
        ids = []
        for vendor, model, sku, tests in FIXTURES:
            machine = Machine.objects.create(vendor=vendor, model_name=model, form_factor='LAPTOP')
            ids.append(f'machine:{machine.pk}')
            variant = HardwareVariant.objects.create(machine=machine, name='Demo configuration', sku=sku)
            for index, (release, kernel, outcomes) in enumerate(tests):
                actor = contributors[index]
                observations = []
                for feature, outcome in zip(FEATURES, outcomes, strict=True):
                    row = {'feature': feature, 'outcome': outcome,
                           'notes': 'Synthetic observation included to illustrate the interface.'}
                    if outcome == 'workaround':
                        row['workaround'] = 'Illustrative workaround placeholder for this fictional configuration.'
                    observations.append(row)
                document = {
                    'title': f'Demo: {vendor} {model} · {release} · test {index + 1}',
                    'subject': {'kind': 'oem', 'machine_id': machine.pk, 'variant_id': variant.pk},
                    'environment': {'distro_release': release, 'kernel': kernel, 'test_date': date},
                    'notes': 'All results on this report are synthetic demonstration data.',
                    'observations': observations,
                }
                draft = open_draft(actor=actor)
                draft = save_draft(actor=actor, draft_id=draft['id'], version=draft['version'], document=document)
                key = f'demo-{sku}-{index}'
                revision = submit(actor=actor, draft_id=draft['id'], version=draft['version'], operation_key=key)
                decide(actor=reviewer, revision_id=revision['id'], verdict='approve',
                       reason='Fictional demonstration fixture.', operation_key=key)
        self.stdout.write('Demo comparison: /compare?ids=' + ','.join(ids) + '&distribution=Ubuntu+24.04')
