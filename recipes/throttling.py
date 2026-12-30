from rest_framework.throttling import SimpleRateThrottle


class ClientIpThrottle(SimpleRateThrottle):
    def get_ident(self, request):
        return request.META.get('HTTP_X_REAL_IP') or request.META.get('REMOTE_ADDR')

    def get_cache_key(self, request, view):
        return self.cache_format % {'scope': self.scope, 'ident': self.get_ident(request)}


class LoginThrottle(ClientIpThrottle):
    scope = 'login'


class AccountRequestThrottle(ClientIpThrottle):
    scope = 'account_request'
