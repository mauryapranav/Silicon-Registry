import json
from django.test import Client, TestCase, override_settings
from registry.models import User


class BrowserSessionTests(TestCase):
    def test_login_logout_and_csrf(self):
        User.objects.create_user('reader', password='test-password-strong-123')
        client = Client(enforce_csrf_checks=True)
        response = client.get('/api/v1/session/')
        self.assertEqual(response.status_code, 200)
        self.assertFalse(response.json()['authenticated'])
        token = response.json()['csrf_token']
        path = '/_allauth/browser/v1/auth/login'
        body = json.dumps({'username':'reader', 'password':'test-password-strong-123'})
        self.assertEqual(client.post(path, body, content_type='application/json').status_code, 403)
        response = client.post(path, body, content_type='application/json', HTTP_X_CSRFTOKEN=token)
        self.assertEqual(response.status_code, 200)
        session = client.get('/api/v1/session/').json()
        self.assertTrue(session['authenticated'])
        self.assertEqual(session['user']['username'], 'reader')
        response = client.delete('/_allauth/browser/v1/auth/session', HTTP_X_CSRFTOKEN=session['csrf_token'])
        self.assertIn(response.status_code, (200, 401))
        self.assertFalse(client.get('/api/v1/session/').json()['authenticated'])

    @override_settings(REGISTRY_PUBLIC_SIGNUP=False)
    def test_closed_pilot_blocks_public_signup(self):
        client = Client(enforce_csrf_checks=True)
        session = client.get('/api/v1/session/').json()
        self.assertFalse(session['signup_available'])
        response = client.post('/_allauth/browser/v1/auth/signup', json.dumps({
            'username':'candidate', 'email':'candidate@example.org', 'password':'long-valid-test-password',
        }), content_type='application/json', HTTP_X_CSRFTOKEN=session['csrf_token'])
        self.assertEqual(response.status_code, 403)
        self.assertFalse(User.objects.filter(username='candidate').exists())
