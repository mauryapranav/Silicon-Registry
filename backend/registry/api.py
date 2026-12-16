from datetime import date

from rest_framework import viewsets, permissions, filters, status, pagination
from rest_framework.decorators import action, api_view
from rest_framework.response import Response
from django.db import transaction
from django.db.models import Case, Count, Exists, F, OuterRef, Q, Value, When, Window
from django.db.models.functions import RowNumber
from django.db.models.fields.json import KeyTextTransform
from django.contrib.contenttypes.models import ContentType
from .scores import compatibility_score
from .models import (
    User, Machine, CatalogSource, HardwareVariant, Distro, Component, Report, Comment, Vote, Flag, DriverFix
)
from .serializers import (
    UserSerializer, MachineSerializer, DistroSerializer, ComponentSerializer, 
    ReportSerializer, CommentSerializer, VoteSerializer, DriverFixSerializer
)

class SmallResultsPagination(pagination.PageNumberPagination):
    page_size = 5
    page_size_query_param = 'limit'
    max_page_size = 20

class UserViewSet(viewsets.ReadOnlyModelViewSet):
    queryset = User.objects.filter(is_active=True)
    serializer_class = UserSerializer
    filter_backends = [filters.SearchFilter]
    search_fields = ['username']

@api_view(['GET'])
def contributor_scores(request):
    scores = User.objects.filter(is_active=True, positive_score__gt=0).annotate(
        public_reports=Count('reports', filter=Q(reports__status='APPROVED')),
        net_score=F('positive_score') - F('negative_score'),
    ).order_by('-net_score', '-public_reports', 'username')[:50]
    return Response([{
        'id': user.pk, 'username': user.username, 'positive_score': user.positive_score,
        'negative_score': user.negative_score, 'net_score': user.net_score,
        'public_reports': user.public_reports,
    } for user in scores])


@api_view(['GET'])
def user_profile(request, pk):
    user = User.objects.filter(pk=pk, is_active=True).first()
    if user is None:
        return Response(status=404)
    reports = user.reports.filter(status='APPROVED').order_by('-created_at', '-pk')
    return Response({
        'id': user.pk, 'username': user.username, 'bio': user.bio or '',
        'positive_score': user.positive_score, 'negative_score': user.negative_score,
        'net_score': user.positive_score - user.negative_score,
        'public_reports': reports.count(), 'reports': list(reports.values('id', 'title')[:20]),
    })


class MachineViewSet(viewsets.ReadOnlyModelViewSet):
    queryset = Machine.objects.annotate(
        report_count=Count('reports', filter=Q(reports__status='APPROVED'))
    ).prefetch_related('variants').order_by('-report_count', 'pk')
    serializer_class = MachineSerializer
    filter_backends = [filters.SearchFilter]
    search_fields = ['vendor', 'model_name', 'series', 'variants__sku', 'variants__name']
    pagination_class = SmallResultsPagination

    def filter_queryset(self, queryset):
        queryset = super().filter_queryset(queryset)
        term = self.request.query_params.get('search', '').strip()
        if not term:
            return queryset
        sku = HardwareVariant.objects.filter(machine_id=OuterRef('pk'), sku__iexact=term)
        return queryset.annotate(search_rank=Case(
            When(Exists(sku), then=Value(2)),
            When(model_name__iexact=term, then=Value(1)),
            default=Value(0),
        )).order_by('-search_rank', '-report_count', 'pk')


class DistroViewSet(viewsets.ReadOnlyModelViewSet):
    queryset = Distro.objects.annotate(
        report_count=Count('reports', filter=Q(reports__status='APPROVED'))
    ).order_by('-report_count')
    serializer_class = DistroSerializer
    filter_backends = [filters.SearchFilter]
    search_fields = ['name', 'version']

class ComponentViewSet(viewsets.ReadOnlyModelViewSet):
    queryset = Component.objects.order_by('name', 'pk')
    serializer_class = ComponentSerializer
    filter_backends = [filters.SearchFilter]
    search_fields = ['name', 'driver']
    pagination_class = SmallResultsPagination

    def filter_queryset(self, queryset):
        queryset = super().filter_queryset(queryset)
        term = self.request.query_params.get('search', '').strip()
        if not term:
            return queryset
        return queryset.annotate(search_rank=Case(
            When(name__iexact=term, then=Value(2)),
            When(name__istartswith=term, then=Value(1)),
            default=Value(0),
        )).order_by('-search_rank', 'name', 'pk')


class ReportViewSet(viewsets.ReadOnlyModelViewSet):
    """Legacy public reads; writes await the authorized contribution workflow."""
    queryset = Report.objects.filter(status='APPROVED').select_related(
        'user', 'machine', 'distro', 'component', 'publication__current'
    ).prefetch_related(
        'comp_statuses', 'attachments', 'benchmarks'
    ).annotate(
        upvotes=Count('votes', filter=Q(votes__vote_type='UPVOTE'), distinct=True),
        downvotes=Count('votes', filter=Q(votes__vote_type='DOWNVOTE'), distinct=True)
    )
    serializer_class = ReportSerializer
    permission_classes = [permissions.IsAuthenticatedOrReadOnly]
    filter_backends = [filters.SearchFilter, filters.OrderingFilter]
    search_fields = ['title']
    ordering_fields = ['created_at', 'upvotes']

    @action(detail=True, methods=['post'], permission_classes=[permissions.IsAuthenticated])
    def vote(self, request, pk=None):
        report = self.get_object()
        vote_type = request.data.get('vote_type')
        if vote_type not in ['UPVOTE', 'DOWNVOTE']:
            return Response({'error': 'Invalid vote type'}, status=status.HTTP_400_BAD_REQUEST)
        
        content_type = ContentType.objects.get_for_model(Report)
        vote, created = Vote.objects.update_or_create(
            user=request.user,
            content_type=content_type,
            object_id=report.id,
            defaults={'vote_type': vote_type}
        )
        return Response({'status': 'voted', 'vote_type': vote_type})

def public_comments():
    legacy = Q(revision__isnull=True) & (
        Q(report__publication__isnull=True) | Q(report__publication__legacy_approved=True))
    current = Q(revision_id=F('report__publication__current_id'), report__publication__retracted=False)
    return Comment.objects.filter(legacy | current, report__status='APPROVED').select_related('user')


class CommentViewSet(viewsets.ReadOnlyModelViewSet):
    queryset = public_comments()
    serializer_class = CommentSerializer
    permission_classes = [permissions.IsAuthenticatedOrReadOnly]


@api_view(['GET', 'POST'])
def report_discussion(request, pk):
    if request.method == 'GET':
        if not Report.objects.filter(pk=pk, status='APPROVED').exists():
            return Response(status=404)
        rows = public_comments().filter(report_id=pk).order_by('-created_at', '-pk')
        pager = SmallResultsPagination()
        page = pager.paginate_queryset(rows, request)
        return pager.get_paginated_response(CommentSerializer(page, many=True).data)
    if not request.user.is_authenticated:
        return Response({'error': 'Sign in to comment.'}, status=403)
    content = request.data.get('content') if isinstance(request.data, dict) else None
    if not isinstance(content, str) or not 1 <= len(content.strip()) <= 4000:
        return Response({'error': 'Enter a comment of 1 to 4,000 characters.'}, status=400)
    with transaction.atomic():
        report = Report.objects.select_for_update().filter(pk=pk, status='APPROVED').first()
        if report is None:
            return Response(status=404)
        publication = getattr(report, 'publication', None)
        comment = Comment.objects.create(user=request.user, report=report,
                    revision_id=publication.current_id if publication else None, content=content.strip())
    return Response(CommentSerializer(comment).data, status=201)


@api_view(['POST'])
def report_flag(request, pk):
    if not request.user.is_authenticated:
        return Response({'error': 'Sign in to flag a report.'}, status=403)
    if not isinstance(request.data, dict):
        return Response({'error': 'Expected a flag object.'}, status=400)
    reason = request.data.get('reason')
    details = request.data.get('details', '')
    if reason not in Flag.FlagReason.values or not isinstance(details, str) or len(details) > 2000:
        return Response({'error': 'Choose a flag reason and use at most 2,000 characters.'}, status=400)
    with transaction.atomic():
        report = Report.objects.select_for_update().filter(pk=pk, status='APPROVED').first()
        if report is None:
            return Response(status=404)
        flags = Flag.objects.filter(user=request.user, content_type=ContentType.objects.get_for_model(Report),
                                    object_id=pk, status=Flag.FlagStatus.PENDING)
        if flags.exists():
            return Response({'status': 'pending'})
        flags.create(user=request.user, content_type=ContentType.objects.get_for_model(Report), object_id=pk,
                     status=Flag.FlagStatus.PENDING, reason=reason, details=details.strip())
    return Response({'status': 'pending'}, status=201)


class DriverFixViewSet(viewsets.ReadOnlyModelViewSet):
    queryset = DriverFix.objects.filter(status='ACCEPTED')
    serializer_class = DriverFixSerializer

@api_view(['GET'])
def catalog_sources(request, kind, pk):
    if kind == 'machine':
        sources = CatalogSource.objects.filter(variant__machine_id=pk)
        variant = request.query_params.get('variant', '')
        if variant:
            if not variant.isascii() or not variant.isdecimal() or len(variant) > 15:
                return Response({'error': 'Invalid variant ID.'}, status=400)
            sources = sources.filter(variant_id=variant)
    elif kind == 'component':
        sources = CatalogSource.objects.filter(component_id=pk)
    else:
        return Response(status=404)
    rows = sources.values('url', 'title', 'accessed_on', 'variant__sku')[:100]
    return Response([{'url': row['url'], 'title': row['title'], 'accessed_on': row['accessed_on'],
                      'sku': row['variant__sku']} for row in rows])


def environment_scope(request, document_path):
    """Filters apply to recorded test context only."""
    values = {}
    for label, key in (('distribution', 'distro_release'), ('kernel', 'kernel')):
        value = request.query_params.get(label, '').strip()[:300]
        if value:
            values[f'{document_path}__environment__{key}__iexact'] = value
    raw_date = request.query_params.get('tested_since', '')
    if raw_date:
        try:
            tested_since = date.fromisoformat(raw_date).isoformat()
        except ValueError:
            return None
        values[f'{document_path}__environment__test_date__gte'] = tested_since
    return Q(**values)


@api_view(['GET'])
def hardware_reports(request):
    kind = request.query_params.get('kind')
    hardware_id = request.query_params.get('id', '')
    if kind not in ('machine', 'component') or not hardware_id.isascii() or not hardware_id.isdecimal() or len(hardware_id) > 15:
        return Response({'error': 'Choose a hardware type and ID.'}, status=400)
    if kind == 'machine':
        scope = Q(machine_id=hardware_id)
        variant = request.query_params.get('variant')
        if variant and variant.isascii() and variant.isdecimal() and len(variant) <= 15:
            scope &= Q(publication__current__tested_variant_id=variant)
    else:
        scope = Q(component_id=hardware_id) | Q(
            publication__current__observations__component_id=hardware_id,
        ) | Q(publication__current__isnull=True, comp_statuses__component_id=hardware_id)
    environment = environment_scope(request, 'publication__current__document')
    if environment is None:
        return Response({'error': 'Invalid tested-since date.'}, status=400)
    reports = ReportViewSet.queryset.filter(scope & environment).distinct().order_by('-created_at', '-pk')
    paginator = SmallResultsPagination()
    rows = paginator.paginate_queryset(reports, request)
    return paginator.get_paginated_response(ReportSerializer(rows, many=True).data)

@api_view(['GET'])
def legacy_hardware(request, kind, slug):
    model = {'machines': Machine, 'components': Component}.get(kind)
    if model is None:
        return Response(status=404)
    hardware = model.objects.filter(slug=slug).values('id').first()
    return Response(hardware) if hardware else Response(status=404)


@api_view(['GET'])
def feature_summary(request):
    from .contributions import published_observations

    kind = request.query_params.get('kind')
    hardware_id = request.query_params.get('id', '')
    if kind not in ('machine', 'component') or not hardware_id.isascii() or not hardware_id.isdecimal() or len(hardware_id) > 15:
        return Response({'error': 'Choose a hardware type and ID.'}, status=400)
    scope = (Q(revision__report__machine_id=hardware_id) if kind == 'machine' else
             Q(component_id=hardware_id) | Q(revision__report__component_id=hardware_id))
    variant = request.query_params.get('variant')
    if kind == 'machine' and variant and variant.isascii() and variant.isdecimal() and len(variant) <= 15:
        scope &= Q(revision__tested_variant_id=variant)
    environment = environment_scope(request, 'revision__document')
    if environment is None:
        return Response({'error': 'Invalid tested-since date.'}, status=400)
    observations = published_observations().filter(scope & environment).annotate(
        test_date=KeyTextTransform('test_date', 'revision__document__environment'),
    ).annotate(
        repeat=Window(expression=RowNumber(), partition_by=[
            F('revision__report__publication__contributor_key'),
            F('revision__document__subject'), F('revision__document__environment__distro_release'),
            F('revision__document__environment__kernel'), F('revision__document__environment__drivers'),
            F('revision__document__environment__firmware'), F('revision__document__environment__session'),
            F('feature'), F('component_id'), F('slot'),
        ], order_by=[F('test_date').desc(), F('revision_id').desc(), F('pk').desc()]),
    ).filter(repeat=1).order_by('-test_date', '-revision_id', '-pk')
    rows = list(observations.values('feature', 'slot', 'outcome', 'component_id', 'test_date',
        'revision__report__publication__contributor_key', 'revision__document__environment',
        'revision__tested_variant_id', 'revision__document__subject', 'revision__report_id')[:1001])
    groups = {}
    for row in rows[:1000]:
        env = row['revision__document__environment']
        context = tuple(env.get(field, '') for field in ('distro_release', 'kernel', 'drivers', 'firmware', 'session'))
        variant_id = row['revision__tested_variant_id']
        subject = row['revision__document__subject']
        config = sorted(subject.get('configuration', []), key=lambda item: item['slot'])
        custom_label = subject.get('label', '').strip().casefold() if subject.get('kind') == 'custom' else ''
        host = (subject.get('kind'), subject.get('machine_id'), subject.get('component_id'),
                variant_id, custom_label, tuple((item['slot'], item['component_id']) for item in config))
        key = (row['feature'], row['slot'], row['component_id'], host, context)
        group = groups.setdefault(key, {'feature': row['feature'], 'slot': row['slot'], 'component_id': row['component_id'],
            'variant_id': variant_id, 'subject_label': subject.get('label', ''),
            'configuration': [f"{item['slot']}: {item.get('label') or item['component_id']}" for item in config],
            'environment': {field: value for field, value in env.items() if field != 'test_date'},
            'latest_test_date': row['test_date'], 'counts': {}, 'contributors': set(), 'evidence': []})
        author = row['revision__report__publication__contributor_key']
        if author in group['contributors']:
            continue
        outcome = row['outcome']
        group['counts'][outcome] = group['counts'].get(outcome, 0) + 1
        group['contributors'].add(author)
        if len(group['evidence']) < 10:
            group['evidence'].append({
                'report_id': row['revision__report_id'], 'outcome': outcome, 'tested_on': row['test_date'],
            })
    for group in groups.values():
        group['contributors'] = len(group['contributors'])
        group['compatibility'] = compatibility_score(group['counts'])
    return Response({'groups': list(groups.values()), 'truncated': len(rows) > 1000})
