"""Website URL routes."""
from django.contrib.auth import views as auth_views
from django.urls import path

from . import views

app_name = "news"

urlpatterns = [
    path("", views.home, name="home"),

    # accounts
    path("register/", views.register, name="register"),
    path("login/", auth_views.LoginView.as_view(
        template_name="registration/login.html"), name="login"),
    path("logout/", auth_views.LogoutView.as_view(), name="logout"),

    # reading
    path("articles/<int:pk>/", views.article_detail, name="article_detail"),
    path("newsletters/", views.newsletter_list, name="newsletter_list"),
    path("newsletters/<int:pk>/", views.newsletter_detail,
         name="newsletter_detail"),

    # journalists (and editors) manage articles
    path("my_articles/", views.my_articles, name="my_articles"),
    path("articles/new/", views.article_create, name="article_create"),
    path("articles/<int:pk>/edit/", views.article_edit, name="article_edit"),
    path("articles/<int:pk>/delete/", views.article_delete,
         name="article_delete"),

    # editors review and approve
    path("review/", views.review_queue, name="review_queue"),
    path("review/<int:pk>/approve/", views.article_approve,
         name="article_approve"),

    # newsletters
    path("newsletters/new/", views.newsletter_create,
         name="newsletter_create"),
    path("newsletters/<int:pk>/edit/", views.newsletter_edit,
         name="newsletter_edit"),
    path("newsletters/<int:pk>/delete/", views.newsletter_delete,
         name="newsletter_delete"),

    # readers
    path("subscriptions/", views.subscriptions, name="subscriptions"),
    path("subscriptions/<str:kind>/<int:pk>/", views.toggle_subscription,
         name="toggle_subscription"),
]
