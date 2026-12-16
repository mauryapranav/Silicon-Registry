import os
from .test_settings import *  # noqa: F403

# This profile targets only the disposable service started by the CI job.
DATABASES = {'default': {
    'ENGINE': 'django.db.backends.postgresql',
    'NAME': 'silicon_ci',
    'USER': 'silicon_ci',
    'PASSWORD': os.environ['SILICON_CI_DB_PASSWORD'],
    'HOST': '127.0.0.1',
    'PORT': os.environ.get('SILICON_CI_DB_PORT', '5432'),
    'TEST': {'NAME': 'test_silicon_ci'},
}}
