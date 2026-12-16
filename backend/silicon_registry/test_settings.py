"""Isolated regression settings: never connect to the configured application DB.

SQLite verifies request/validation behavior only, not PostgreSQL locking.
"""
import os

os.environ.setdefault('SECRET_KEY', 'isolated-tests-only-not-a-deployment-secret')
from .settings import *  # noqa: F403,E402

SECRET_KEY = 'isolated-tests-only-not-a-deployment-secret'
DEBUG = False
ALLOWED_HOSTS = ['testserver', 'localhost']
DATABASES = {'default': {'ENGINE': 'django.db.backends.sqlite3', 'NAME': ':memory:'}}
PASSWORD_HASHERS = ['django.contrib.auth.hashers.MD5PasswordHasher']
EMAIL_BACKEND = 'django.core.mail.backends.locmem.EmailBackend'
STORAGES = {
    'default': {'BACKEND': 'django.core.files.storage.InMemoryStorage'},
    'staticfiles': {'BACKEND': 'django.contrib.staticfiles.storage.StaticFilesStorage'},
}
ALLOW_DEMO_SEED = False
SESSION_COOKIE_SECURE = False
CSRF_COOKIE_SECURE = False
