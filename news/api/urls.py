"""API URL routes (all under /api/)."""
from django.urls import include, path
from rest_framework.authtoken.views import obtain_auth_token
from rest_framework.routers import DefaultRouter

from . import views

app_name = "api"

router = DefaultRouter()
router.register("articles", views.ArticleViewSet, basename="article")
router.register("newsletters", views.NewsletterViewSet,
                basename="newsletter")
router.register("publishers", views.PublisherViewSet, basename="publisher")

urlpatterns = [
    # Token authentication: POST username + password, get a token back.
    path("token/", obtain_auth_token, name="token"),
    path("login/", obtain_auth_token, name="login"),
    path("users/me/", views.me, name="me"),
    path("", include(router.urls)),
]
