"""API views."""
from django.db.models import Q
from django.utils import timezone
from rest_framework import status, viewsets
from rest_framework.decorators import action, api_view
from rest_framework.response import Response

from news.models import Article, Newsletter, Publisher

from .permissions import ArticlePermission, NewsletterPermission
from .serializers import (
    ArticleSerializer,
    NewsletterSerializer,
    PublisherSerializer,
    UserSerializer,
)


class ArticleViewSet(viewsets.ModelViewSet):
    """Articles: list, retrieve, create, update, delete, approve."""

    serializer_class = ArticleSerializer
    permission_classes = [ArticlePermission]

    def get_queryset(self):
        """Which articles the user can see depends on the action/role."""
        user = self.request.user
        articles = Article.objects.select_related("author", "publisher")
        if self.action in ("list", "subscribed"):
            return articles.filter(approved=True)
        if self.action == "pending":
            return articles.filter(approved=False)
        if user.is_editor:
            return articles
        if user.is_journalist:
            return articles.filter(Q(approved=True) | Q(author=user))
        return articles.filter(approved=True)

    def perform_create(self, serializer):
        serializer.save(author=self.request.user)

    @action(detail=False, methods=["get"])
    def subscribed(self, request):
        """Approved articles from the reader's journalists/publishers."""
        user = request.user
        articles = self.get_queryset().filter(
            Q(author__in=user.subscribed_journalists.all())
            | Q(publisher__in=user.subscribed_publishers.all())
        ).distinct()
        return Response(self.get_serializer(articles, many=True).data)

    @action(detail=False, methods=["get"])
    def pending(self, request):
        """Articles waiting for approval (editors only)."""
        articles = self.get_queryset()
        return Response(self.get_serializer(articles, many=True).data)

    @action(detail=True, methods=["post"])
    def approve(self, request, pk=None):
        """Approve an article (editors only).

        Saving fires the post_save signal that emails subscribers and
        posts to X.
        """
        article = self.get_object()
        if article.approved:
            return Response(
                {"detail": "This article is already approved."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        article.approved = True
        article.approved_by = request.user
        article.approved_at = timezone.now()
        article.save()
        return Response(self.get_serializer(article).data)


class NewsletterViewSet(viewsets.ModelViewSet):
    """Newsletters: readers view, journalists create, editors manage."""

    serializer_class = NewsletterSerializer
    permission_classes = [NewsletterPermission]
    queryset = Newsletter.objects.select_related("author")

    def perform_create(self, serializer):
        serializer.save(author=self.request.user)


class PublisherViewSet(viewsets.ReadOnlyModelViewSet):
    """Publishers (read only)."""

    serializer_class = PublisherSerializer
    queryset = Publisher.objects.all()


@api_view(["GET"])
def me(request):
    """The logged-in user's own profile."""
    return Response(UserSerializer(request.user).data)
