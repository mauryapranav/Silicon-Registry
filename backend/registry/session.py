from django.conf import settings
from django.db import connection
from django.http import JsonResponse
from django.middleware.csrf import get_token
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_GET


@require_GET
@never_cache
def session_info(request):
    actor = request.user
    authenticated = actor.is_authenticated and actor.is_active
    return JsonResponse({'authenticated': authenticated, 'csrf_token': get_token(request), 'signup_available': settings.REGISTRY_PUBLIC_SIGNUP,
        'user': {'id': actor.pk, 'username': actor.username, 'role_type': actor.role_type} if authenticated else None})


@require_GET
def live(request):
    return JsonResponse({'status': 'ok'})


@require_GET
@never_cache
def ready(request):
    try:
        with connection.cursor() as cursor:
            cursor.execute('SELECT 1')
            cursor.fetchone()
    except Exception:
        return JsonResponse({'status': 'unavailable'}, status=503)
    return JsonResponse({'status': 'ok'})
