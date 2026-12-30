from django.urls import path

from . import account_requests

urlpatterns = [
    path('', account_requests.AccountRequestCreateView.as_view(), name='account-request-create'),
    path('pending/', account_requests.PendingAccountRequestListView.as_view(), name='account-request-list'),
    path('<int:pk>/approve/', account_requests.AccountRequestApproveView.as_view(), name='account-request-approve'),
    path('<int:pk>/deny/', account_requests.AccountRequestDenyView.as_view(), name='account-request-deny'),
]
