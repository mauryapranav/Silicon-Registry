import hashlib
import json
import re
from datetime import date
from pathlib import Path

from django.core.exceptions import ValidationError
from django.core.management.base import BaseCommand, CommandError
from django.core.validators import URLValidator
from django.db import transaction
from django.utils import timezone

from registry.models import CatalogSource, Component, Distro, HardwareVariant, Machine


def field(row, name, limit=200):
    value = row.get(name) if isinstance(row, dict) else None
    if not isinstance(value, str) or not value.strip() or len(value.strip()) > limit:
        raise CommandError(f'{name} must contain 1 to {limit} characters.')
    return value.strip()


def checked_date(row, name):
    value = field(row, name, 10)
    try:
        parsed = date.fromisoformat(value)
    except ValueError as exc:
        raise CommandError(f'{name} must use YYYY-MM-DD.') from exc
    if parsed.isoformat() != value or parsed > timezone.localdate():
        raise CommandError(f'{name} must use YYYY-MM-DD and cannot be in the future.')


def check_source(source):
    url = field(source, 'url', 2048)
    try:
        URLValidator(schemes=['https', 'http'])(url)
    except ValidationError as exc:
        raise CommandError('Source URLs must be valid HTTP(S) URLs.') from exc
    field(source, 'title')
    checked_date(source, 'accessed_on')


def records(payload, name):
    rows = payload.get(name)
    if not isinstance(rows, list) or len(rows) > 1000 or not all(isinstance(row, dict) for row in rows):
        raise CommandError(f'{name} must be an array of at most 1,000 objects.')
    return rows


def validate(payload):
    if not isinstance(payload, dict):
        raise CommandError('Expected a JSON object from the research prompt.')
    catalog = records(payload, 'catalog')
    distributions = records(payload, 'distributions')
    observations = records(payload, 'observations')
    records(payload, 'gaps')
    ids = set()
    identities = set()
    distro_ids = set()
    for row in catalog:
        key = field(row, 'id', 150)
        if not re.fullmatch(r'[a-z0-9]+(?:-[a-z0-9]+)*', key) or key in ids:
            raise CommandError('Catalog IDs must be unique lowercase slugs.')
        ids.add(key)
        vendor = field(row, 'manufacturer', 100)
        model = field(row, 'model')
        kind = row.get('kind')
        if kind == 'computer_variant':
            identity = (kind, vendor.casefold(), model.casefold(), field(row, 'sku', 100).casefold())
        elif kind == 'component':
            category = field(row, 'component_category', 20).upper()
            if category not in Component.ComponentType.values:
                raise CommandError(f'Unknown component category for {key}: {category}.')
            identity = (kind, category, component_name(vendor, model).casefold())
        else:
            raise CommandError(f'Unknown catalog kind for {key}.')
        if identity in identities:
            raise CommandError(f'Duplicate catalog identity for {key}.')
        identities.add(identity)
        sources = row.get('sources')
        if not isinstance(sources, list) or not sources or len(sources) > 20:
            raise CommandError(f'{key} needs one to 20 source records.')
        for source in sources:
            check_source(source)
    for row in distributions:
        identity = (field(row, 'name', 100).casefold(), field(row, 'release', 50).casefold())
        if identity in distro_ids:
            raise CommandError('Duplicate distribution release.')
        distro_ids.add(identity)
        check_source(row.get('source'))
    for row in observations:
        if field(row, 'subject_id', 150) not in ids:
            raise CommandError('An observation refers to a subject outside this batch.')
        identity = (field(row, 'distribution', 100).casefold(), field(row, 'release', 50).casefold())
        if identity not in distro_ids:
            raise CommandError('An observation refers to a release outside this batch.')
        field(row, 'kernel', 300)
        checked_date(row, 'tested_on')
        field(row, 'feature', 80)
        field(row, 'summary', 2000)
        outcome = field(row, 'outcome', 20)
        if outcome not in ('works', 'workaround', 'issues', 'fails', 'not_tested', 'not_present'):
            raise CommandError(f'Unsupported observation outcome: {outcome}.')
        if outcome == 'workaround':
            field(row, 'workaround', 2000)
        check_source(row.get('source'))


def component_name(vendor, model):
    return model if model.casefold().startswith(vendor.casefold() + ' ') else f'{vendor} {model}'


def lookup(queryset, label):
    matches = list(queryset.order_by('pk')[:2])
    if len(matches) > 1:
        raise CommandError(f'Ambiguous existing catalog match for {label}. Resolve it before import.')
    return matches[0] if matches else None


def preserve_sources(sources, **identity):
    for source in sources:
        CatalogSource.objects.get_or_create(url=source['url'].strip(), **identity, defaults={
            'title': source['title'].strip(), 'accessed_on': source['accessed_on'].strip(),
        })


def catalog_plan(payload, apply=False):
    plan = []
    for row in payload['catalog']:
        key = row['id'].strip()
        vendor, model = row['manufacturer'].strip(), row['model'].strip()
        if row['kind'] == 'computer_variant':
            sku = row['sku'].strip()
            machine = lookup(Machine.objects.filter(vendor__iexact=vendor, model_name__iexact=model), key)
            variant = lookup(machine.variants.filter(sku__iexact=sku), key) if machine else None
            if apply and not variant:
                if machine is None:
                    machine, _ = Machine.objects.get_or_create(vendor=vendor, series='', model_name=model)
                variant, _ = HardwareVariant.objects.get_or_create(machine=machine, sku=sku, defaults={'name': model})
            if apply:
                preserve_sources(row['sources'], variant=variant)
            plan.append({'subject_id': key, 'kind': 'computer_variant', 'label': f'{vendor} {model} ({sku})',
                         'catalog_id': variant.pk if variant else None})
        else:
            category = row['component_category'].strip().upper()
            label = component_name(vendor, model)
            if len(label) > 200:
                raise CommandError(f'Combined component name is too long for {key}.')
            item = lookup(Component.objects.filter(type=category, name__iexact=label), key)
            if apply and not item:
                item, _ = Component.objects.get_or_create(type=category, name=label)
            if apply:
                preserve_sources(row['sources'], component=item)
            plan.append({'subject_id': key, 'kind': 'component', 'label': label,
                         'catalog_id': item.pk if item else None})
    for row in payload['distributions']:
        name, release = row['name'].strip(), row['release'].strip()
        distro = lookup(Distro.objects.filter(name__iexact=name, version__iexact=release), f'{name} {release}')
        if apply and not distro:
            distro, _ = Distro.objects.get_or_create(name=name, version=release)
        if apply:
            preserve_sources([row['source']], distro=distro)
        plan.append({'kind': 'distribution', 'label': f'{name} {release}', 'catalog_id': distro.pk if distro else None})
    return plan


class Command(BaseCommand):
    help = 'Validate research JSON and preview or add only reviewed catalog identities.'

    def add_arguments(self, parser):
        parser.add_argument('input', type=Path)
        parser.add_argument('--review-output', type=Path)
        parser.add_argument('--apply-catalog', action='store_true')

    def handle(self, *args, **options):
        try:
            with options['input'].open('rb') as source:
                raw = source.read(2 * 1024 * 1024 + 1)
            if len(raw) > 2 * 1024 * 1024:
                raise CommandError('Research input exceeds 2 MiB.')
            payload = json.loads(raw.decode('utf-8-sig'))
        except (OSError, UnicodeError, ValueError, RecursionError) as exc:
            raise CommandError(f'Cannot read research JSON: {exc}') from exc
        validate(payload)
        output = options['review_output']
        if options['apply_catalog'] and output is None:
            raise CommandError('--apply-catalog requires a fresh --review-output file for provenance.')
        preview = catalog_plan(payload)
        for item in preview:
            action = 'Reuse' if item['catalog_id'] is not None else 'Add'
            self.stdout.write(f"{action} {item['kind']}: {item['label']}")
        self.stdout.write(f"{len(payload['observations'])} observation candidates remain in review.")
        if output:
            try:
                # Exclusive creation prevents overwriting earlier research or the input itself.
                with output.open('x', encoding='utf-8') as destination, transaction.atomic():
                    result = catalog_plan(payload, apply=True) if options['apply_catalog'] else preview
                    json.dump({'source_sha256': hashlib.sha256(raw).hexdigest(),
                               'mode': 'catalog-only' if options['apply_catalog'] else 'preview',
                               'catalog_matches': result, 'research': payload}, destination, indent=2)
                    destination.write('\n')
                    destination.flush()
            except OSError as exc:
                raise CommandError(f'Cannot write review output: {exc}') from exc
        if not options['apply_catalog']:
            self.stdout.write('Dry run. No database changes.')
