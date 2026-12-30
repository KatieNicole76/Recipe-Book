"""
URL configuration for recipeapp project.
"""
from django.contrib import admin
from django.urls import path, include
from django.conf import settings
from django.conf.urls.static import static
from rest_framework_simplejwt.views import TokenObtainPairView, TokenRefreshView

from recipes import views
from recipes.demo import demo_login
from recipes.alexa import alexa_endpoint
from recipes.throttling import LoginThrottle

urlpatterns = [
    path('admin/', admin.site.urls),
    path('api/recipes/', include('recipes.urls')),
    path('api/users/', include('recipes.user_urls')),
    path('api/account-requests/', include('recipes.account_request_urls')),
    path('api/token/', TokenObtainPairView.as_view(throttle_classes=[LoginThrottle]), name='token_obtain_pair'),
    path('api/token/refresh/', TokenRefreshView.as_view(), name='token_refresh'),
    path('api/demo-login/', demo_login, name='demo-login'),
    path('api/alexa/', alexa_endpoint, name='alexa'),
    path('<int:pk>/', views.RecipeDetailView.as_view(), name='recipe-detail'),
] + static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)