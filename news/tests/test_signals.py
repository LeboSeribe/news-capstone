"""Tests for what happens when an article is approved.

Email uses Django's in-memory outbox; the X call and the service
functions are mocked so no real network call is made.
"""
from unittest.mock import patch

import requests
from django.core import mail
from django.test import override_settings

from news import services
from news.models import Article

from .base import NewsTestCase

X_SETTINGS = {
    "consumer_key": "ck", "consumer_secret": "cs",
    "access_token": "at", "access_token_secret": "ats",
}


def approve(article, editor):
    """Approve an article the way the views do."""
    article.approved = True
    article.approved_by = editor
    article.save()


class ApprovalEmailTests(NewsTestCase):
    def test_follower_of_journalist_gets_email(self):
        self.reader.subscribed_journalists.add(self.journalist)
        approve(self.pending_article, self.editor)
        self.assertEqual(len(mail.outbox), 1)
        self.assertEqual(mail.outbox[0].to, ["reader1@example.com"])
        self.assertIn("Draft story", mail.outbox[0].subject)
        self.assertIn("Content three", mail.outbox[0].body)

    def test_follower_of_publisher_gets_email(self):
        self.reader2.subscribed_publishers.add(self.publisher)
        approve(self.pending_article, self.editor)
        self.assertEqual([m.to for m in mail.outbox],
                         [["reader2@example.com"]])

    def test_reader_following_both_gets_only_one_email(self):
        self.reader.subscribed_journalists.add(self.journalist)
        self.reader.subscribed_publishers.add(self.publisher)
        approve(self.pending_article, self.editor)
        self.assertEqual(len(mail.outbox), 1)

    def test_non_subscribers_get_nothing(self):
        self.reader2.subscribed_journalists.add(self.journalist2)
        approve(self.pending_article, self.editor)
        self.assertEqual(len(mail.outbox), 0)

    def test_independent_article_goes_to_journalist_followers_only(self):
        article = Article.objects.create(
            title="Indie news", content="Text", author=self.journalist2)
        self.reader.subscribed_journalists.add(self.journalist2)
        self.reader2.subscribed_publishers.add(self.publisher)
        approve(article, self.editor)
        self.assertEqual([m.to for m in mail.outbox],
                         [["reader1@example.com"]])

    def test_saving_unapproved_article_sends_nothing(self):
        self.reader.subscribed_journalists.add(self.journalist)
        self.pending_article.title = "Still a draft"
        self.pending_article.save()
        self.assertEqual(len(mail.outbox), 0)

    def test_saving_again_does_not_email_twice(self):
        self.reader.subscribed_journalists.add(self.journalist)
        approve(self.pending_article, self.editor)
        self.pending_article.title = "Edited later"
        self.pending_article.save()
        self.assertEqual(len(mail.outbox), 1)
        self.pending_article.refresh_from_db()
        self.assertTrue(self.pending_article.subscribers_notified)

    def test_email_failure_does_not_break_approval(self):
        self.reader.subscribed_journalists.add(self.journalist)
        with patch("news.services.send_mass_mail",
                   side_effect=OSError("mail server down")):
            approve(self.pending_article, self.editor)
        self.pending_article.refresh_from_db()
        self.assertTrue(self.pending_article.approved)


class ApprovalSignalCallTests(NewsTestCase):
    """Check the signal calls both delivery functions exactly once."""

    @patch("news.signals.services.post_article_to_x")
    @patch("news.signals.services.send_article_email")
    def test_signal_calls_email_and_x_once(self, send_email, post_to_x):
        approve(self.pending_article, self.editor)
        send_email.assert_called_once_with(self.pending_article)
        post_to_x.assert_called_once_with(self.pending_article)

        # A second save of the same approved article must not repeat them.
        self.pending_article.save()
        self.assertEqual(send_email.call_count, 1)
        self.assertEqual(post_to_x.call_count, 1)

    @patch("news.signals.services.post_article_to_x")
    @patch("news.signals.services.send_article_email")
    def test_signal_does_nothing_for_unapproved_article(
            self, send_email, post_to_x):
        Article.objects.create(
            title="Another draft", content="Text", author=self.journalist)
        send_email.assert_not_called()
        post_to_x.assert_not_called()

    @patch("news.signals.services.post_article_to_x")
    @patch("news.signals.services.send_article_email")
    def test_approving_through_api_triggers_signal(
            self, send_email, post_to_x):
        self.login_as(self.editor)
        response = self.client.post(
            f"/api/articles/{self.pending_article.pk}/approve/")
        self.assertEqual(response.status_code, 200)
        send_email.assert_called_once()
        post_to_x.assert_called_once()

    @patch("news.signals.services.post_article_to_x")
    @patch("news.signals.services.send_article_email")
    def test_rejected_approval_does_not_trigger_signal(
            self, send_email, post_to_x):
        self.login_as(self.reader)
        self.client.post(f"/api/articles/{self.pending_article.pk}/approve/")
        send_email.assert_not_called()
        post_to_x.assert_not_called()


@override_settings(X_CREDENTIALS=X_SETTINGS)
class XPostTests(NewsTestCase):
    @patch("news.services.requests.post")
    def test_post_is_sent_to_x_with_article_details(self, mock_post):
        mock_post.return_value.raise_for_status.return_value = None
        self.assertTrue(services.post_article_to_x(self.publisher_article))
        mock_post.assert_called_once()
        args, kwargs = mock_post.call_args
        self.assertEqual(args[0], services.X_POST_URL)
        self.assertIn("Publisher story", kwargs["json"]["text"])
        self.assertIn("Daily Planet", kwargs["json"]["text"])

    @patch("news.services.requests.post",
           side_effect=requests.ConnectionError("no network"))
    def test_x_failure_is_handled(self, mock_post):
        self.assertFalse(services.post_article_to_x(self.publisher_article))

    @patch("news.services.requests.post")
    def test_approval_posts_to_x_once(self, mock_post):
        mock_post.return_value.raise_for_status.return_value = None
        approve(self.pending_article, self.editor)
        self.assertEqual(mock_post.call_count, 1)

    def test_post_text_is_limited_to_280_characters(self):
        self.publisher_article.title = "T" * 250
        self.assertLessEqual(
            len(services.build_post_text(self.publisher_article)), 280)

    @override_settings(X_CREDENTIALS={
        "consumer_key": "", "consumer_secret": "",
        "access_token": "", "access_token_secret": ""})
    @patch("news.services.requests.post")
    def test_x_is_skipped_without_credentials(self, mock_post):
        self.assertFalse(services.post_article_to_x(self.publisher_article))
        mock_post.assert_not_called()
