"""Populate an empty disposable PostgreSQL database and time public API reads."""
from concurrent.futures import ThreadPoolExecutor
from math import ceil
from time import perf_counter

from django.conf import settings
from django.db import connections, transaction
from django.test import Client

from registry.models import Machine, Observation, Publication, Report, Revision, User


def seed():
    db = settings.DATABASES['default']
    if (db['NAME'], db['HOST'], db['USER']) != ('silicon_ci', '127.0.0.1', 'silicon_ci'):
        raise RuntimeError('Use the disposable PostgreSQL verification profile.')
    if Report.objects.exists() or User.objects.exists() or Machine.objects.exists():
        raise RuntimeError('Benchmark requires an empty database.')

    with transaction.atomic():
        machines = Machine.objects.bulk_create([
            Machine(vendor='Fixture', series='Notebook', model_name=f'Bench-{i}', slug=f'fixture-bench-{i}')
            for i in range(25)
        ])
        authors = User.objects.bulk_create([
            User(username=f'benchmark-{i}', password='!disabled') for i in range(50)
        ])
        reports = Report.objects.bulk_create([
            Report(machine=machines[i % 25], user=authors[(i // 25) % 50],
                title='Synthetic Linux test', description='', report_type='MACHINE_ONLY', status='APPROVED')
            for i in range(10_000)
        ], batch_size=1000)
        revisions = Revision.objects.bulk_create([
            Revision(report=report, tested_machine_id=report.machine_id, document={
                'title': report.title, 'subject': {'kind': 'oem', 'machine_id': report.machine_id},
                'environment': {'distro_release': 'Fixture 1', 'kernel': '6.12', 'test_date': '2026-01-01'},
                'observations': [{'feature': 'Wi-Fi', 'outcome': 'works'}],
            }) for report in reports
        ], batch_size=1000)
        from uuid import uuid5, NAMESPACE_OID

        Publication.objects.bulk_create([
            Publication(report=report, current=revision,
                        contributor_key=uuid5(NAMESPACE_OID, str(report.user_id)))
            for report, revision in zip(reports, revisions, strict=True)
        ], batch_size=1000)
        Observation.objects.bulk_create([
            Observation(revision=revision, feature='Wi-Fi', outcome='works', document={})
            for revision in revisions
        ], batch_size=1000)
    return machines[0].pk


def time_path(path):
    client = Client()
    start = perf_counter()
    response = client.get(path)
    milliseconds = (perf_counter() - start) * 1000
    if response.status_code != 200:
        raise RuntimeError(f'Expected 200 for {path}, got {response.status_code}.')
    return milliseconds


def run():
    machine_id = seed()
    urls = [
        '/api/v1/machines/?search=Bench',
        f'/api/v1/hardware-reports/?kind=machine&id={machine_id}',
        f'/api/v1/feature-summary/?kind=machine&id={machine_id}',
    ]
    for path in urls:
        time_path(path)

    def client(_):
        try:
            return [[time_path(path) for _ in range(10)] for path in urls]
        finally:
            connections.close_all()

    with ThreadPoolExecutor(max_workers=10) as pool:
        timings = list(pool.map(client, range(10)))
    for index, path in enumerate(urls):
        values = sorted(value for sample in timings for value in sample[index])
        p95 = values[ceil(len(values) * .95) - 1]
        print(f'{path} p95={p95:.1f} ms ({len(values)} requests)')
