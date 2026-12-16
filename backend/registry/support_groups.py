"""Public support threads and authenticated group actions."""
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import transaction
from django.db.models import Count, Q
from django.utils import timezone
from rest_framework import pagination, permissions, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response

from .models import Component, Distro, HelpGroup, HelpGroupMembership, HelpGroupMessage, User
from .moderation import require_reviewer


class GroupPage(pagination.PageNumberPagination):
    page_size = 20


def group_text(data, key, maximum, minimum=1):
    value = data.get(key) if hasattr(data, 'get') else None
    if not isinstance(value, str) or not minimum <= len(value.strip()) <= maximum:
        raise ValidationError(f'Enter {key} with {minimum} to {maximum} characters.')
    return value.strip()


def catalog_entry(data, key, model):
    value = data.get(key)
    if type(value) is not int or not 1 <= value < 10**15:
        raise ValidationError(f'Choose an existing {key}.')
    entry = model.objects.filter(pk=value).first()
    if entry is None:
        raise ValidationError(f'Choose an existing {key}.')
    return entry


def group_data(group, actor):
    return {
        'id': group.pk, 'title': group.title, 'description': group.description,
        'status': group.status, 'component': {'id': group.component_id, 'name': group.component.name},
        'distribution': str(group.distro),
        'members': getattr(group, 'member_count', None),
        'joined': actor.is_authenticated and group.memberships.filter(
            user=actor, invite_status=HelpGroupMembership.InviteStatus.ACCEPTED,
        ).exists(),
    }


def message_data(message):
    return {
        'id': message.pk, 'content': message.content, 'created_at': message.created_at,
        'author': {'id': message.user_id, 'username': message.user.username} if message.user_id else None,
    }


class SupportGroupViewSet(viewsets.ViewSet):
    permission_classes = [permissions.IsAuthenticatedOrReadOnly]
    pagination_class = GroupPage
    lookup_value_regex = r"[0-9]{1,15}"

    def handle_exception(self, exc):
        if isinstance(exc, ValidationError):
            return Response({'error': ' '.join(exc.messages)}, status=400)
        if isinstance(exc, HelpGroup.DoesNotExist):
            return Response(status=404)
        return super().handle_exception(exc)

    def finalize_response(self, request, response, *args, **kwargs):
        response = super().finalize_response(request, response, *args, **kwargs)
        response['Cache-Control'] = 'private, no-store'
        return response

    def public_groups(self):
        return HelpGroup.objects.filter(status__in=('OPEN', 'RESOLVED')).select_related('component', 'distro')

    def list(self, request):
        groups = self.public_groups().annotate(member_count=Count('memberships',
            filter=Q(memberships__invite_status='ACCEPTED'))).order_by('-pk')
        query = request.query_params.get('search', '').strip()[:160]
        if query:
            groups = groups.filter(Q(title__icontains=query) | Q(component__name__icontains=query))
        pager = self.pagination_class()
        return pager.get_paginated_response([group_data(row, request.user)
            for row in pager.paginate_queryset(groups, request)])

    def retrieve(self, request, pk=None):
        group = self.public_groups().annotate(member_count=Count('memberships',
            filter=Q(memberships__invite_status='ACCEPTED'))).get(pk=pk)
        return Response(group_data(group, request.user))

    def create(self, request):
        title = group_text(request.data, 'title', 200, minimum=8)
        description = group_text(request.data, 'description', 4000, minimum=20)
        component = catalog_entry(request.data, 'component', Component)
        distro = catalog_entry(request.data, 'distribution', Distro)
        with transaction.atomic():
            User.objects.select_for_update().get(pk=request.user.pk)
            proposed = HelpGroup.objects.filter(created_by=request.user, status='SUGGESTED')
            if proposed.count() >= 5:
                raise ValidationError('Wait for review of a pending proposal before starting another one.')
            if proposed.filter(title__iexact=title, component=component, distro=distro).exists():
                raise ValidationError('You already have a matching proposal awaiting review.')
            group = HelpGroup.objects.create(created_by=request.user, title=title, description=description,
                component=component, distro=distro)
        return Response(group_data(group, request.user), status=201)

    @action(detail=True, methods=['post', 'delete'])
    @transaction.atomic
    def membership(self, request, pk=None):
        group = self.public_groups().select_for_update().get(pk=pk)
        if request.method == 'DELETE':
            group.memberships.filter(user=request.user).delete()
            return Response({'joined': False})
        if group.status != 'OPEN':
            return Response({'error': 'This thread is resolved.'}, status=409)
        HelpGroupMembership.objects.update_or_create(group=group, user=request.user,
            defaults={'invite_status': HelpGroupMembership.InviteStatus.ACCEPTED})
        return Response({'joined': True})

    @action(detail=True, methods=['get', 'post'])
    def messages(self, request, pk=None):
        if request.method == 'GET':
            group = self.public_groups().get(pk=pk)
            pager = self.pagination_class()
            rows = group.messages.select_related('user').order_by('-created_at', '-pk')
            return pager.get_paginated_response([message_data(row) for row in pager.paginate_queryset(rows, request)])
        content = group_text(request.data, 'content', 4000)
        with transaction.atomic():
            group = self.public_groups().select_for_update().get(pk=pk)
            if group.status != 'OPEN':
                return Response({'error': 'This thread is resolved.'}, status=409)
            if not group.memberships.filter(user=request.user, invite_status='ACCEPTED').exists():
                raise PermissionDenied('Join the group before posting.')
            row = HelpGroupMessage.objects.create(group=group, user=request.user, content=content)
        return Response(message_data(row), status=201)

    @action(detail=False, methods=['get'], url_path='my-proposals',
            permission_classes=[permissions.IsAuthenticated])
    def my_proposals(self, request):
        groups = HelpGroup.objects.filter(created_by=request.user)
        return Response([{**group_data(row, request.user), 'review_reason': row.review_reason}
            for row in groups.select_related('component', 'distro').order_by('-pk')[:50]])

    @action(detail=False, methods=['get'], url_path='review-queue')
    def review_queue(self, request):
        require_reviewer(request.user)
        groups = HelpGroup.objects.filter(status='SUGGESTED').exclude(created_by=request.user)
        return Response([group_data(group, request.user)
            for group in groups.select_related('component', 'distro').order_by('pk')[:50]])

    @action(detail=True, methods=['post'])
    @transaction.atomic
    def review(self, request, pk=None):
        require_reviewer(request.user)
        group = HelpGroup.objects.select_for_update().get(pk=pk)
        requested = group_text(request.data, 'status', 10)
        expected = group_text(request.data, 'expected_status', 10)
        if group.status != expected:
            return Response({'error': 'The group changed. Reload before making another decision.'}, status=409)
        if group.status == 'SUGGESTED' and group.created_by_id == request.user.pk:
            raise PermissionDenied('A different reviewer must open this proposal.')
        transitions = {'SUGGESTED': ('OPEN', 'DECLINED'), 'DECLINED': (),
                       'OPEN': ('RESOLVED',), 'RESOLVED': ('OPEN',)}
        if requested == group.status:
            return Response(group_data(group, request.user))
        if requested not in transitions[group.status]:
            return Response({'error': 'That group state change is unavailable.'}, status=409)
        group.review_reason = group_text(request.data, 'reason', 2000)
        group.reviewed_by = request.user
        group.reviewed_at = timezone.now()
        group.status = requested
        group.save(update_fields=['status', 'review_reason', 'reviewed_by', 'reviewed_at'])
        return Response(group_data(group, request.user))
