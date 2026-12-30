from datetime import timedelta
from unittest.mock import patch

from django.contrib.auth.models import User
from django.core.cache import cache
from django.test import override_settings
from django.urls import URLPattern, URLResolver, get_resolver
from django.utils import timezone
from rest_framework.permissions import AllowAny
from rest_framework.test import APITestCase

from .account_requests import REQUEST_MAX_AGE
from .models import AccountRequest

REQUEST_URL = '/api/account-requests/'
PENDING_URL = '/api/account-requests/pending/'
PASSWORD = 'plum-Kettle-93'
VALID = {'name': 'Aunt Sue', 'username': 'sue', 'password': PASSWORD}


def api_views(patterns, prefix=''):
    for pattern in patterns:
        route = prefix + str(pattern.pattern)
        if isinstance(pattern, URLResolver):
            if not route.startswith('admin/'):
                yield from api_views(pattern.url_patterns, route)
        elif isinstance(pattern, URLPattern) and hasattr(pattern.callback, 'cls'):
            yield route, pattern.callback.cls


@override_settings(PASSWORD_HASHERS=['django.contrib.auth.hashers.MD5PasswordHasher'])
class AccountRequestTests(APITestCase):
    def setUp(self):
        cache.clear()
        self.admin = User.objects.create_superuser('katie', password=PASSWORD)
        self.member = User.objects.create_user('member', password=PASSWORD)

    def submit(self, **changes):
        return self.client.post(REQUEST_URL, {**VALID, **changes}, format='json')

    def log_in(self, username='sue', **headers):
        return self.client.post(
            '/api/token/', {'username': username, 'password': PASSWORD}, format='json', headers=headers
        )

    def approve(self, account_request):
        return self.client.post(f'{REQUEST_URL}{account_request.id}/approve/')

    def test_request_does_not_create_a_login(self):
        response = self.submit()
        self.assertEqual(response.status_code, 201)
        self.assertFalse(User.objects.filter(username='sue').exists())
        self.assertEqual(self.log_in().status_code, 401)

    def test_password_is_stored_hashed_and_never_returned(self):
        self.submit()
        self.assertNotIn(PASSWORD, AccountRequest.objects.get().password_hash)
        self.client.force_authenticate(self.admin)
        listed = self.client.get(PENDING_URL).data[0]
        self.assertEqual(
            set(listed), {'id', 'name', 'username', 'created_at'}
        )

    def test_approved_person_can_log_in_as_a_regular_user(self):
        self.submit(is_superuser=True, is_staff=True)
        self.client.force_authenticate(self.admin)
        self.assertEqual(self.approve(AccountRequest.objects.get()).status_code, 201)
        self.client.force_authenticate(None)

        self.assertEqual(self.log_in().status_code, 200)
        user = User.objects.get(username='sue')
        self.assertFalse(user.is_superuser)
        self.assertFalse(user.is_staff)
        self.assertFalse(AccountRequest.objects.exists())

    def test_denied_person_cannot_log_in(self):
        self.submit()
        self.client.force_authenticate(self.admin)
        account_request = AccountRequest.objects.get()
        self.assertEqual(self.client.delete(f'{REQUEST_URL}{account_request.id}/deny/').status_code, 204)
        self.assertEqual(self.approve(account_request).status_code, 404)
        self.client.force_authenticate(None)
        self.assertEqual(self.log_in().status_code, 401)

    def test_only_superusers_can_review_requests(self):
        self.submit()
        url = f'{REQUEST_URL}{AccountRequest.objects.get().id}'
        for user, status in [(None, 401), (self.member, 403)]:
            self.client.force_authenticate(user)
            self.assertEqual(self.client.get(PENDING_URL).status_code, status)
            self.assertEqual(self.client.post(f'{url}/approve/').status_code, status)
            self.assertEqual(self.client.delete(f'{url}/deny/').status_code, status)
        self.assertEqual(AccountRequest.objects.count(), 1)

    def test_taken_username_is_rejected_before_reaching_the_admin(self):
        self.submit()
        for username in ['Member', 'SUE']:
            with self.subTest(username):
                response = self.submit(username=username)
                self.assertEqual(response.status_code, 400)
                self.assertEqual(response.data['username'], ['That username is already taken'])
        self.assertEqual(AccountRequest.objects.count(), 1)

    def test_simultaneous_requests_cannot_share_a_username(self):
        self.submit()
        with patch('recipes.account_requests.username_unavailable', return_value=False):
            self.assertEqual(self.submit(username='Sue').status_code, 400)
        self.assertEqual(AccountRequest.objects.count(), 1)

    def test_username_is_free_again_after_denial_or_expiry(self):
        self.submit()
        AccountRequest.objects.all().delete()
        self.assertEqual(self.submit().status_code, 201)
        AccountRequest.objects.update(created_at=timezone.now() - REQUEST_MAX_AGE - timedelta(days=1))
        self.assertEqual(self.submit().status_code, 201)

    def test_approval_never_replaces_a_user_added_in_the_meantime(self):
        self.submit()
        User.objects.create_user('Sue', password='different-Pass-55')
        self.client.force_authenticate(self.admin)
        self.assertEqual(self.approve(AccountRequest.objects.get()).status_code, 409)
        self.assertEqual(User.objects.filter(username__iexact='sue').count(), 1)

    def test_bad_details_are_rejected(self):
        for changes in [
            {'password': 'password'},
            {'password': 'x' * 129},
            {'name': ' '},
            {'username': 'two words'},
            {'username': 'k\u0430tie'},
            {'username': 'demo_sue'},
            {'username': ['sue']},
        ]:
            with self.subTest(changes):
                cache.clear()
                self.assertEqual(self.submit(**changes).status_code, 400)
        self.assertFalse(AccountRequest.objects.exists())

    def test_requests_are_rate_limited_per_client(self):
        with patch('recipes.throttling.AccountRequestThrottle.rate', '2/hour', create=True):
            self.submit()
            self.submit()
            self.assertEqual(self.submit().status_code, 429)

    def test_forged_forwarded_header_does_not_avoid_login_limit(self):
        with patch('recipes.throttling.LoginThrottle.rate', '2/min', create=True):
            statuses = [
                self.log_in('nobody', **{'X-Real-IP': '203.0.113.5', 'X-Forwarded-For': f'10.0.0.{i}'}).status_code
                for i in range(3)
            ]
        self.assertEqual(statuses, [401, 401, 429])

    def test_pending_requests_are_capped(self):
        with patch('recipes.account_requests.MAX_PENDING_REQUESTS', 1):
            self.assertEqual(self.submit().status_code, 201)
            self.assertEqual(self.submit(username='other').status_code, 503)

    def test_expired_request_cannot_be_approved(self):
        self.submit()
        AccountRequest.objects.update(created_at=timezone.now() - REQUEST_MAX_AGE - timedelta(days=1))
        self.client.force_authenticate(self.admin)
        self.assertEqual(self.client.get(PENDING_URL).data, [])
        self.assertEqual(self.approve(AccountRequest.objects.get()).status_code, 404)

    def test_only_expected_endpoints_are_public(self):
        public = {
            route for route, view in api_views(get_resolver().url_patterns)
            if not view.permission_classes or AllowAny in view.permission_classes
        }
        self.assertEqual(
            public, {'api/token/', 'api/token/refresh/', 'api/demo-login/', 'api/account-requests/'}
        )
