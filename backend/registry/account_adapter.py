from allauth.account.adapter import DefaultAccountAdapter
from django.conf import settings


class RegistryAccountAdapter(DefaultAccountAdapter):
    def is_open_for_signup(self, request):
        return settings.REGISTRY_PUBLIC_SIGNUP and super().is_open_for_signup(request)
