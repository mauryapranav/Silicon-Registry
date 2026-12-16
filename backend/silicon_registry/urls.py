from django.contrib import admin
from django.urls import path, include
from django.conf import settings
from django.conf.urls.static import static
from registry.session import live, ready

urlpatterns = [
    path('health/live/', live),
    path('health/ready/', ready),
    path('_allauth/', include('allauth.headless.urls')),
    path('admin/', admin.site.urls),
    path('accounts/', include('allauth.urls')),
    path('', include('registry.urls')),
] + static(settings.MEDIA_URL + 'avatars/', document_root=settings.MEDIA_ROOT / 'avatars')

handler404 = 'registry.views.error_404'
handler500 = 'registry.views.error_500'
