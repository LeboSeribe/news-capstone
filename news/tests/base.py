"""Shared test fixtures for the news application."""
from django.test import TestCase
from rest_framework.authtoken.models import Token
from rest_framework.test import APIClient

from news.models import Article, CustomUser, Newsletter, Publisher

PASSWORD = "Str0ng!Passw0rd"


def make_user(username, role):
    """Create a user with the given role (also puts them in a group)."""
    return CustomUser.objects.create_user(
        username=username,
        email=f"{username}@example.com",
        password=PASSWORD,
        role=role,
    )


class NewsTestCase(TestCase):
    """Creates one user per role, a publisher, articles and a newsletter."""

    @classmethod
    def setUpTestData(cls):
        cls.reader = make_user("reader1", CustomUser.READER)
        cls.reader2 = make_user("reader2", CustomUser.READER)
        cls.journalist = make_user("journalist1", CustomUser.JOURNALIST)
        cls.journalist2 = make_user("journalist2", CustomUser.JOURNALIST)
        cls.editor = make_user("editor1", CustomUser.EDITOR)

        cls.publisher = Publisher.objects.create(
            name="Daily Planet", description="A big city paper"
        )
        cls.publisher.journalists.add(cls.journalist)
        cls.publisher.editors.add(cls.editor)
        cls.other_publisher = Publisher.objects.create(name="The Gazette")

        # subscribers_notified=True keeps these fixtures from sending mail.
        cls.publisher_article = Article.objects.create(
            title="Publisher story", content="Content one",
            author=cls.journalist, publisher=cls.publisher,
            approved=True, subscribers_notified=True,
        )
        cls.independent_article = Article.objects.create(
            title="Independent story", content="Content two",
            author=cls.journalist2, approved=True,
            subscribers_notified=True,
        )
        cls.pending_article = Article.objects.create(
            title="Draft story", content="Content three",
            author=cls.journalist, publisher=cls.publisher,
        )
        cls.newsletter = Newsletter.objects.create(
            title="Weekly digest", description="The best of the week",
            author=cls.journalist,
        )
        cls.newsletter.articles.add(cls.publisher_article)

    def setUp(self):
        self.client = APIClient()

    def login_as(self, user):
        """Send this user's API token with every request."""
        token, _ = Token.objects.get_or_create(user=user)
        self.client.credentials(HTTP_AUTHORIZATION=f"Token {token.key}")

    @staticmethod
    def ids(response):
        """The article/newsletter ids in a list response."""
        return {item["id"] for item in response.json()}
