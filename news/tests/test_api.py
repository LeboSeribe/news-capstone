"""Tests for the RESTful API."""
from news.models import Article, CustomUser, Newsletter

from .base import PASSWORD, NewsTestCase


class AuthenticationTests(NewsTestCase):
    def test_unauthenticated_request_is_rejected(self):
        response = self.client.get("/api/articles/")
        self.assertEqual(response.status_code, 401)

    def test_invalid_token_is_rejected(self):
        self.client.credentials(HTTP_AUTHORIZATION="Token not-a-real-token")
        self.assertEqual(self.client.get("/api/articles/").status_code, 401)

    def test_token_endpoint_returns_token(self):
        response = self.client.post("/api/token/", {
            "username": "reader1", "password": PASSWORD})
        self.assertEqual(response.status_code, 200)
        self.assertIn("token", response.json())

    def test_login_endpoint_returns_token(self):
        response = self.client.post("/api/login/", {
            "username": "editor1", "password": PASSWORD})
        self.assertEqual(response.status_code, 200)

    def test_token_endpoint_rejects_wrong_password(self):
        response = self.client.post("/api/token/", {
            "username": "reader1", "password": "wrong"})
        self.assertEqual(response.status_code, 400)

    def test_token_can_be_used_to_call_api(self):
        token = self.client.post("/api/token/", {
            "username": "reader1", "password": PASSWORD}).json()["token"]
        self.client.credentials(HTTP_AUTHORIZATION=f"Token {token}")
        self.assertEqual(self.client.get("/api/articles/").status_code, 200)

    def test_every_role_can_list_articles(self):
        for user in (self.reader, self.journalist, self.editor):
            self.login_as(user)
            response = self.client.get("/api/articles/")
            self.assertEqual(response.status_code, 200, user.role)

    def test_me_returns_profile_with_none_for_other_roles(self):
        self.login_as(self.journalist)
        data = self.client.get("/api/users/me/").json()
        self.assertEqual(data["role"], "journalist")
        self.assertIsNone(data["subscribed_publishers"])
        self.assertIsNone(data["subscribed_journalists"])

        self.login_as(self.reader)
        data = self.client.get("/api/users/me/").json()
        self.assertEqual(data["subscribed_publishers"], [])
        self.assertIsNone(data["independent_articles"])


class ReaderApiTests(NewsTestCase):
    def setUp(self):
        super().setUp()
        self.login_as(self.reader)

    def test_list_only_contains_approved_articles(self):
        ids = self.ids(self.client.get("/api/articles/"))
        self.assertEqual(
            ids, {self.publisher_article.pk, self.independent_article.pk})
        self.assertNotIn(self.pending_article.pk, ids)

    def test_subscribed_with_no_subscriptions_is_empty(self):
        response = self.client.get("/api/articles/subscribed/")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), [])

    def test_subscribed_returns_only_followed_journalist(self):
        self.reader.subscribed_journalists.add(self.journalist2)
        ids = self.ids(self.client.get("/api/articles/subscribed/"))
        self.assertEqual(ids, {self.independent_article.pk})

    def test_subscribed_returns_only_followed_publisher(self):
        self.reader.subscribed_publishers.add(self.publisher)
        ids = self.ids(self.client.get("/api/articles/subscribed/"))
        self.assertEqual(ids, {self.publisher_article.pk})

    def test_subscribed_never_includes_unapproved_articles(self):
        self.reader.subscribed_journalists.add(self.journalist)
        ids = self.ids(self.client.get("/api/articles/subscribed/"))
        self.assertNotIn(self.pending_article.pk, ids)

    def test_subscribed_excludes_unfollowed_sources(self):
        self.reader.subscribed_publishers.add(self.other_publisher)
        response = self.client.get("/api/articles/subscribed/")
        self.assertEqual(response.json(), [])

    def test_each_reader_sees_only_their_own_subscriptions(self):
        self.reader.subscribed_journalists.add(self.journalist2)
        self.reader2.subscribed_publishers.add(self.publisher)
        self.login_as(self.reader2)
        ids = self.ids(self.client.get("/api/articles/subscribed/"))
        self.assertEqual(ids, {self.publisher_article.pk})

    def test_reader_can_retrieve_approved_article(self):
        response = self.client.get(
            f"/api/articles/{self.publisher_article.pk}/")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["title"], "Publisher story")

    def test_reader_cannot_see_unapproved_article(self):
        response = self.client.get(
            f"/api/articles/{self.pending_article.pk}/")
        self.assertEqual(response.status_code, 404)

    def test_reader_cannot_create_update_delete_or_approve(self):
        url = f"/api/articles/{self.pending_article.pk}/"
        payload = {"title": "x", "content": "y"}
        self.assertEqual(
            self.client.post("/api/articles/", payload).status_code, 403)
        self.assertEqual(self.client.put(url, payload).status_code, 403)
        self.assertEqual(self.client.delete(url).status_code, 403)
        self.assertEqual(self.client.post(url + "approve/").status_code, 403)


class JournalistApiTests(NewsTestCase):
    def setUp(self):
        super().setUp()
        self.login_as(self.journalist)

    def test_journalist_can_create_independent_article(self):
        response = self.client.post("/api/articles/", {
            "title": "My scoop", "content": "Big news"})
        self.assertEqual(response.status_code, 201)
        article = Article.objects.get(title="My scoop")
        self.assertEqual(article.author, self.journalist)
        self.assertIsNone(article.publisher)
        self.assertFalse(article.approved)

    def test_journalist_can_create_article_for_own_publisher(self):
        response = self.client.post("/api/articles/", {
            "title": "Paper story", "content": "Text",
            "publisher": self.publisher.pk})
        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.json()["publisher"], self.publisher.pk)

    def test_cannot_create_article_for_foreign_publisher(self):
        response = self.client.post("/api/articles/", {
            "title": "Nope", "content": "Text",
            "publisher": self.other_publisher.pk})
        self.assertEqual(response.status_code, 400)

    def test_missing_title_is_rejected(self):
        response = self.client.post("/api/articles/", {"content": "Text"})
        self.assertEqual(response.status_code, 400)
        self.assertIn("title", response.json())

    def test_journalist_cannot_self_approve_when_creating(self):
        response = self.client.post("/api/articles/", {
            "title": "Sneaky", "content": "Text", "approved": True})
        self.assertEqual(response.status_code, 201)
        self.assertFalse(Article.objects.get(title="Sneaky").approved)

    def test_journalist_can_see_own_unapproved_article(self):
        response = self.client.get(
            f"/api/articles/{self.pending_article.pk}/")
        self.assertEqual(response.status_code, 200)

    def test_journalist_cannot_see_others_unapproved_article(self):
        self.login_as(self.journalist2)
        response = self.client.get(
            f"/api/articles/{self.pending_article.pk}/")
        self.assertEqual(response.status_code, 404)

    def test_journalist_can_update_own_article(self):
        response = self.client.put(
            f"/api/articles/{self.pending_article.pk}/",
            {"title": "Better title", "content": "Better text"})
        self.assertEqual(response.status_code, 200)
        self.pending_article.refresh_from_db()
        self.assertEqual(self.pending_article.title, "Better title")

    def test_journalist_cannot_update_others_article(self):
        response = self.client.put(
            f"/api/articles/{self.independent_article.pk}/",
            {"title": "Hijacked", "content": "Text"})
        self.assertEqual(response.status_code, 403)

    def test_journalist_can_delete_own_article(self):
        response = self.client.delete(
            f"/api/articles/{self.pending_article.pk}/")
        self.assertEqual(response.status_code, 204)
        self.assertFalse(
            Article.objects.filter(pk=self.pending_article.pk).exists())

    def test_journalist_cannot_delete_others_article(self):
        response = self.client.delete(
            f"/api/articles/{self.independent_article.pk}/")
        self.assertEqual(response.status_code, 403)

    def test_journalist_cannot_approve(self):
        response = self.client.post(
            f"/api/articles/{self.pending_article.pk}/approve/")
        self.assertEqual(response.status_code, 403)
        self.pending_article.refresh_from_db()
        self.assertFalse(self.pending_article.approved)

    def test_journalist_cannot_use_subscribed_endpoint(self):
        self.assertEqual(
            self.client.get("/api/articles/subscribed/").status_code, 403)


class EditorApiTests(NewsTestCase):
    def setUp(self):
        super().setUp()
        self.login_as(self.editor)

    def test_editor_can_approve_article(self):
        response = self.client.post(
            f"/api/articles/{self.pending_article.pk}/approve/")
        self.assertEqual(response.status_code, 200)
        self.pending_article.refresh_from_db()
        self.assertTrue(self.pending_article.approved)
        self.assertEqual(self.pending_article.approved_by, self.editor)
        self.assertIsNotNone(self.pending_article.approved_at)

    def test_approving_twice_fails(self):
        response = self.client.post(
            f"/api/articles/{self.publisher_article.pk}/approve/")
        self.assertEqual(response.status_code, 400)

    def test_approving_missing_article_is_404(self):
        self.assertEqual(
            self.client.post("/api/articles/9999/approve/").status_code, 404)

    def test_editor_can_see_pending_list(self):
        ids = self.ids(self.client.get("/api/articles/pending/"))
        self.assertEqual(ids, {self.pending_article.pk})

    def test_editor_can_view_unapproved_article(self):
        response = self.client.get(
            f"/api/articles/{self.pending_article.pk}/")
        self.assertEqual(response.status_code, 200)

    def test_editor_can_update_any_article(self):
        response = self.client.put(
            f"/api/articles/{self.independent_article.pk}/",
            {"title": "Edited by editor", "content": "Fixed typo"})
        self.assertEqual(response.status_code, 200)
        self.independent_article.refresh_from_db()
        self.assertEqual(self.independent_article.title, "Edited by editor")
        self.assertEqual(
            self.independent_article.author, self.journalist2)

    def test_editor_can_delete_any_article(self):
        response = self.client.delete(
            f"/api/articles/{self.independent_article.pk}/")
        self.assertEqual(response.status_code, 204)

    def test_editor_cannot_create_articles(self):
        response = self.client.post("/api/articles/", {
            "title": "x", "content": "y"})
        self.assertEqual(response.status_code, 403)

    def test_editor_cannot_use_subscribed_endpoint(self):
        self.assertEqual(
            self.client.get("/api/articles/subscribed/").status_code, 403)

    def test_pending_list_is_editor_only(self):
        self.login_as(self.reader)
        self.assertEqual(
            self.client.get("/api/articles/pending/").status_code, 403)


class NewsletterApiTests(NewsTestCase):
    def test_reader_can_list_and_retrieve_newsletters(self):
        self.login_as(self.reader)
        self.assertEqual(
            self.ids(self.client.get("/api/newsletters/")),
            {self.newsletter.pk})
        response = self.client.get(f"/api/newsletters/{self.newsletter.pk}/")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            response.json()["articles"], [self.publisher_article.pk])

    def test_reader_cannot_create_newsletter(self):
        self.login_as(self.reader)
        response = self.client.post("/api/newsletters/", {"title": "x"})
        self.assertEqual(response.status_code, 403)

    def test_journalist_can_create_newsletter(self):
        self.login_as(self.journalist)
        response = self.client.post("/api/newsletters/", {
            "title": "My letter", "description": "Hello",
            "articles": [self.publisher_article.pk,
                         self.independent_article.pk]}, format="json")
        self.assertEqual(response.status_code, 201)
        newsletter = Newsletter.objects.get(title="My letter")
        self.assertEqual(newsletter.author, self.journalist)
        self.assertEqual(newsletter.articles.count(), 2)

    def test_newsletter_cannot_contain_unapproved_article(self):
        self.login_as(self.journalist)
        response = self.client.post("/api/newsletters/", {
            "title": "Bad letter",
            "articles": [self.pending_article.pk]}, format="json")
        self.assertEqual(response.status_code, 400)

    def test_journalist_can_update_own_newsletter(self):
        self.login_as(self.journalist)
        response = self.client.patch(
            f"/api/newsletters/{self.newsletter.pk}/",
            {"title": "Renamed"}, format="json")
        self.assertEqual(response.status_code, 200)
        self.newsletter.refresh_from_db()
        self.assertEqual(self.newsletter.title, "Renamed")

    def test_journalist_cannot_edit_others_newsletter(self):
        self.login_as(self.journalist2)
        response = self.client.patch(
            f"/api/newsletters/{self.newsletter.pk}/",
            {"title": "Hijacked"}, format="json")
        self.assertEqual(response.status_code, 403)

    def test_editor_can_edit_and_delete_newsletter(self):
        self.login_as(self.editor)
        response = self.client.patch(
            f"/api/newsletters/{self.newsletter.pk}/",
            {"description": "Edited"}, format="json")
        self.assertEqual(response.status_code, 200)
        response = self.client.delete(
            f"/api/newsletters/{self.newsletter.pk}/")
        self.assertEqual(response.status_code, 204)

    def test_editor_cannot_create_newsletter(self):
        self.login_as(self.editor)
        response = self.client.post("/api/newsletters/", {"title": "x"})
        self.assertEqual(response.status_code, 403)

    def test_missing_newsletter_is_404(self):
        self.login_as(self.reader)
        self.assertEqual(
            self.client.get("/api/newsletters/9999/").status_code, 404)


class PublisherApiTests(NewsTestCase):
    def test_publisher_list_includes_members(self):
        self.login_as(self.reader)
        data = self.client.get("/api/publishers/").json()
        daily_planet = next(p for p in data if p["name"] == "Daily Planet")
        self.assertEqual(daily_planet["journalists"], [self.journalist.pk])
        self.assertEqual(daily_planet["editors"], [self.editor.pk])

    def test_publishers_are_read_only(self):
        self.login_as(self.editor)
        response = self.client.post("/api/publishers/", {"name": "New"})
        self.assertEqual(response.status_code, 405)

    def test_publisher_list_requires_login(self):
        self.assertEqual(self.client.get("/api/publishers/").status_code, 401)

    def test_role_choices_are_exposed_correctly(self):
        self.assertEqual(
            {role for role, _ in CustomUser.ROLE_CHOICES},
            {"reader", "editor", "journalist"})
