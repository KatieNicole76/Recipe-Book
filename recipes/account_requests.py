import logging
from datetime import timedelta

from django.contrib.auth.hashers import make_password
from django.contrib.auth.models import User
from django.contrib.auth.password_validation import validate_password
from django.contrib.auth.validators import ASCIIUsernameValidator
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.shortcuts import get_object_or_404
from django.utils import timezone

from rest_framework import serializers
from rest_framework.permissions import AllowAny, BasePermission
from rest_framework.response import Response
from rest_framework.views import APIView

from .models import AccountRequest
from .throttling import AccountRequestThrottle

logger = logging.getLogger(__name__)

MAX_PENDING_REQUESTS = 50
REQUEST_MAX_AGE = timedelta(days=30)
USERNAME_TAKEN = 'That username is already taken'


class IsSuperuser(BasePermission):
    message = 'Superuser access required'

    def has_permission(self, request, view):
        return bool(request.user and request.user.is_authenticated and request.user.is_superuser)


class AccountRequestSerializer(serializers.Serializer):
    name = serializers.CharField(max_length=100)
    username = serializers.CharField(max_length=150, validators=[ASCIIUsernameValidator()])
    password = serializers.CharField(max_length=128, trim_whitespace=False)

    def validate_username(self, value):
        if value.lower().startswith('demo_'):
            raise serializers.ValidationError('Usernames can\'t start with "demo_"')
        if username_unavailable(value):
            raise serializers.ValidationError(USERNAME_TAKEN)
        return value

    def validate(self, attrs):
        applicant = User(username=attrs['username'], first_name=attrs['name'])
        try:
            validate_password(attrs['password'], user=applicant)
        except ValidationError as error:
            raise serializers.ValidationError({'password': error.messages}) from error
        return attrs


def pending_requests():
    return AccountRequest.objects.filter(created_at__gte=timezone.now() - REQUEST_MAX_AGE)


def delete_expired_requests():
    AccountRequest.objects.filter(created_at__lt=timezone.now() - REQUEST_MAX_AGE).delete()


def username_exists(username):
    return User.objects.filter(username__iexact=username).exists()


def username_unavailable(username):
    return username_exists(username) or pending_requests().filter(username__iexact=username).exists()


def serialize_request(account_request):
    return {
        'id': account_request.id,
        'name': account_request.name,
        'username': account_request.username,
        'created_at': account_request.created_at,
    }


class AccountRequestCreateView(APIView):
    authentication_classes = []
    permission_classes = [AllowAny]
    throttle_classes = [AccountRequestThrottle]

    def post(self, request):
        serializer = AccountRequestSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        delete_expired_requests()
        if AccountRequest.objects.count() >= MAX_PENDING_REQUESTS:
            logger.warning('Account request refused: too many pending requests')
            return Response({'error': 'New accounts can\'t be requested right now'}, status=503)

        fields = serializer.validated_data
        try:
            with transaction.atomic():
                AccountRequest.objects.create(
                    name=fields['name'],
                    username=fields['username'],
                    password_hash=make_password(fields['password']),
                )
        except IntegrityError:
            return Response({'username': [USERNAME_TAKEN]}, status=400)
        return Response(status=201)


class PendingAccountRequestListView(APIView):
    permission_classes = [IsSuperuser]

    def get(self, request):
        return Response([serialize_request(r) for r in pending_requests().order_by('created_at')])


class AccountRequestApproveView(APIView):
    permission_classes = [IsSuperuser]

    def post(self, request, pk):
        try:
            with transaction.atomic():
                account_request = get_object_or_404(pending_requests().select_for_update(), pk=pk)
                if username_exists(account_request.username):
                    return Response({'error': USERNAME_TAKEN}, status=409)
                user = User.objects.create(
                    username=account_request.username,
                    first_name=account_request.name,
                    password=account_request.password_hash,
                )
                account_request.delete()
        except IntegrityError:
            return Response({'error': USERNAME_TAKEN}, status=409)

        logger.info('Account request %s approved by user %s', pk, request.user.id)
        return Response({'id': user.id, 'username': user.username}, status=201)


class AccountRequestDenyView(APIView):
    permission_classes = [IsSuperuser]

    def delete(self, request, pk):
        get_object_or_404(AccountRequest, pk=pk).delete()
        logger.info('Account request %s denied by user %s', pk, request.user.id)
        return Response(status=204)
