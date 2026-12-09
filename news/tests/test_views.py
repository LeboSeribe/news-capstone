"""Tests for the website views and access control."""
from django.urls import reverse

from news.models import Article, CustomUser, Newsletter

from .base import PASSWORD, NewsTestCase


class RegistrationAndLoginTests(NewsTestCase):
    def test_register_creates_user_with_role_and_group(self):
        response = self.client.post(reverse("news:register"), {
            "username": "newjournalist", "email": "nj@example.com",
            "role": "journalist", "password1": PASSWORD,
            "password2": PASSWORD})
        self.assertEqual(response.status_code, 302)
        user = CustomUser.objects.get(username="newjournalist")
        self.assertEqual(user.role, "journalist")
        self.assertTrue(user.groups.filter(name="Journalist").exists())

    def test_register_rejects_weak_password(self):
        response = self.client.post(reverse("news:register"), {
            "username": "weak", "email": "w@example.com", "role": "reader",
            "password1": "123", "password2": "123"})
        self.assertEqual(response.status_code, 200)
        self.assertFalse(CustomUser.objects.filter(username="weak").exists())

    def test_login_works(self):
        response = self.client.post(reverse("news:login"), {
            "username": "reader1", "password": PASSWORD})
        self.assertEqual(response.status_code, 302)


class AccessControlTests(NewsTestCase):
    def web_login(self, user):
        self.client.login(username=user.username, password=PASSWORD)

    def test_anonymous_is_sent_to_login(self):
        response = self.client.get(reverse("news:review_queue"))
        self.assertEqual(response.status_code, 302)
        self.assertIn("/login/", response.url)

    def test_reader_cannot_open_review_queue(self):
        self.web_login(self.reader)
        response = self.client.get(reverse("news:review_queue"))
        self.assertEqual(response.status_code, 403)

    def test_journalist_cannot_open_review_queue(self):
        self.web_login(self.journalist)
        response = self.client.get(reverse("news:review_queue"))
        self.assertEqual(response.status_code, 403)

    def test_reader_cannot_write_article(self):
        self.web_login(self.reader)
        response = self.client.get(reverse("news:article_create"))
        self.assertEqual(response.status_code, 403)

    def test_editor_cannot_write_article(self):
        self.web_login(self.editor)
        response = self.client.get(reverse("news:article_create"))
        self.assertEqual(response.status_code, 403)

    def test_reader_cannot_approve(self):
        self.web_login(self.reader)
        response = self.client.post(
            reverse("news:article_approve", args=[self.pending_article.pk]))
        self.assertEqual(response.status_code, 403)
        self.pending_article.refresh_from_db()
        self.assertFalse(self.pending_article.approved)

    def test_only_journalist_owner_or_editor_can_edit(self):
        url = reverse("news:article_edit", args=[self.pending_article.pk])
        self.web_login(self.journalist2)
        self.assertEqual(self.client.get(url).status_code, 403)
        self.web_login(self.journalist)
        self.assertEqual(self.client.get(url).status_code, 200)
        self.web_login(self.editor)
        self.assertEqual(self.client.get(url).status_code, 200)

    def test_pending_article_hidden_from_public(self):
        url = reverse("news:article_detail", args=[self.pending_article.pk])
        self.assertEqual(self.client.get(url).status_code, 404)
        self.web_login(self.reader)
        self.assertEqual(self.client.get(url).status_code, 404)
        self.web_login(self.journalist)
        self.assertEqual(self.client.get(url).status_code, 200)

    def test_home_lists_only_approved_articles(self):
        response = self.client.get(reverse("news:home"))
        self.assertContains(response, "Publisher story")
        self.assertNotContains(response, "Draft story")


class EditorWorkflowTests(NewsTestCase):
    def setUp(self):
        super().setUp()
        self.client.login(username="editor1", password=PASSWORD)

    def test_review_queue_lists_pending_articles(self):
        response = self.client.get(reverse("news:review_queue"))
        self.assertContains(response, "Draft story")
        self.assertNotContains(response, "Publisher story")

    def test_editor_can_approve_article(self):
        self.reader.subscribed_journalists.add(self.journalist)
        response = self.client.post(
            reverse("news:article_approve", args=[self.pending_article.pk]))
        self.assertEqual(response.status_code, 302)
        self.pending_article.refresh_from_db()
        self.assertTrue(self.pending_article.approved)
        self.assertEqual(self.pending_article.approved_by, self.editor)

    def test_approve_requires_post(self):
        response = self.client.get(
            reverse("news:article_approve", args=[self.pending_article.pk]))
        self.assertEqual(response.status_code, 405)

    def test_editor_can_delete_article(self):
        url = reverse("news:article_delete", args=[self.pending_article.pk])
        self.client.post(url)
        self.assertFalse(
            Article.objects.filter(pk=self.pending_article.pk).exists())


class JournalistWorkflowTests(NewsTestCase):
    def setUp(self):
        super().setUp()
        self.client.login(username="journalist1", password=PASSWORD)

    def test_journalist_can_create_article(self):
        response = self.client.post(reverse("news:article_create"), {
            "title": "Web story", "content": "Written on the site",
            "publisher": self.publisher.pk})
        self.assertEqual(response.status_code, 302)
        article = Article.objects.get(title="Web story")
        self.assertFalse(article.approved)
        self.assertEqual(article.author, self.journalist)

    def test_journalist_cannot_pick_foreign_publisher(self):
        response = self.client.post(reverse("news:article_create"), {
            "title": "Web story", "content": "Text",
            "publisher": self.other_publisher.pk})
        self.assertEqual(response.status_code, 200)
        self.assertFalse(Article.objects.filter(title="Web story").exists())

    def test_journalist_can_create_newsletter(self):
        response = self.client.post(reverse("news:newsletter_create"), {
            "title": "Site letter", "description": "Hi",
            "articles": [self.publisher_article.pk]})
        self.assertEqual(response.status_code, 302)
        newsletter = Newsletter.objects.get(title="Site letter")
        self.assertEqual(newsletter.author, self.journalist)
        self.assertEqual(newsletter.articles.count(), 1)

    def test_newsletter_pages_are_public(self):
        self.client.logout()
        self.assertEqual(
            self.client.get(reverse("news:newsletter_list")).status_code, 200)
        response = self.client.get(
            reverse("news:newsletter_detail", args=[self.newsletter.pk]))
        self.assertContains(response, "Publisher story")


class SubscriptionViewTests(NewsTestCase):
    def test_reader_can_subscribe_and_unsubscribe(self):
        self.client.login(username="reader1", password=PASSWORD)
        url = reverse("news:toggle_subscription",
                      args=["journalist", self.journalist.pk])
        self.client.post(url)
        self.assertIn(
            self.journalist, self.reader.subscribed_journalists.all())
        self.client.post(url)
        self.assertEqual(self.reader.subscribed_journalists.count(), 0)

    def test_reader_can_subscribe_to_publisher(self):
        self.client.login(username="reader1", password=PASSWORD)
        self.client.post(reverse("news:toggle_subscription",
                                 args=["publisher", self.publisher.pk]))
        self.assertIn(self.publisher, self.reader.subscribed_publishers.all())

    def test_journalist_cannot_subscribe(self):
        self.client.login(username="journalist1", password=PASSWORD)
        response = self.client.post(reverse(
            "news:toggle_subscription",
            args=["publisher", self.publisher.pk]))
        self.assertEqual(response.status_code, 403)

    def test_unknown_subscription_type_is_404(self):
        self.client.login(username="reader1", password=PASSWORD)
        response = self.client.post(reverse(
            "news:toggle_subscription", args=["magazine", 1]))
        self.assertEqual(response.status_code, 404)

    def test_subscriptions_page_for_reader(self):
        self.client.login(username="reader1", password=PASSWORD)
        response = self.client.get(reverse("news:subscriptions"))
        self.assertContains(response, "Daily Planet")
