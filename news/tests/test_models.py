"""Tests for the models, roles and groups."""
from django.contrib.auth.models import Group
from django.core.exceptions import ValidationError

from news.models import Article, CustomUser

from .base import NewsTestCase, make_user


class RoleAndGroupTests(NewsTestCase):
    def test_each_role_is_put_in_matching_group(self):
        self.assertEqual(
            list(self.reader.groups.values_list("name", flat=True)),
            ["Reader"])
        self.assertEqual(
            list(self.editor.groups.values_list("name", flat=True)),
            ["Editor"])
        self.assertEqual(
            list(self.journalist.groups.values_list("name", flat=True)),
            ["Journalist"])

    def test_reader_permissions(self):
        self.assertTrue(self.reader.has_perm("news.view_article"))
        self.assertTrue(self.reader.has_perm("news.view_newsletter"))
        self.assertFalse(self.reader.has_perm("news.add_article"))
        self.assertFalse(self.reader.has_perm("news.change_article"))
        self.assertFalse(self.reader.has_perm("news.delete_article"))

    def test_editor_permissions(self):
        for codename in ("view_article", "change_article", "delete_article",
                         "approve_article", "view_newsletter",
                         "change_newsletter", "delete_newsletter"):
            self.assertTrue(self.editor.has_perm(f"news.{codename}"))
        self.assertFalse(self.editor.has_perm("news.add_article"))
        self.assertFalse(self.editor.has_perm("news.add_newsletter"))

    def test_journalist_permissions(self):
        for action in ("add", "view", "change", "delete"):
            self.assertTrue(self.journalist.has_perm(f"news.{action}_article"))
            self.assertTrue(
                self.journalist.has_perm(f"news.{action}_newsletter"))
        self.assertFalse(self.journalist.has_perm("news.approve_article"))

    def test_changing_role_moves_user_to_new_group(self):
        user = make_user("changer", CustomUser.READER)
        user.role = CustomUser.JOURNALIST
        user.save()
        self.assertEqual(
            list(user.groups.values_list("name", flat=True)),
            ["Journalist"])
        self.assertEqual(Group.objects.count(), 3)


class RoleSpecificFieldTests(NewsTestCase):
    def test_journalist_reader_fields_are_none(self):
        self.assertIsNone(self.journalist.get_subscribed_publishers())
        self.assertIsNone(self.journalist.get_subscribed_journalists())

    def test_reader_journalist_fields_are_none(self):
        self.assertIsNone(self.reader.get_independent_articles())
        self.assertIsNone(self.reader.get_independent_newsletters())

    def test_reader_fields_work_for_readers(self):
        self.reader.subscribed_journalists.add(self.journalist)
        self.assertEqual(
            list(self.reader.get_subscribed_journalists()),
            [self.journalist])

    def test_journalist_independent_content(self):
        independent = self.journalist2.get_independent_articles()
        self.assertEqual(list(independent), [self.independent_article])
        # journalist1's only articles belong to a publisher
        self.assertEqual(self.journalist.get_independent_articles().count(), 0)
        self.assertEqual(
            list(self.journalist.get_independent_newsletters()),
            [self.newsletter])

    def test_subscriptions_cleared_when_user_stops_being_reader(self):
        user = make_user("switcher", CustomUser.READER)
        user.subscribed_journalists.add(self.journalist)
        user.subscribed_publishers.add(self.publisher)
        user.role = CustomUser.JOURNALIST
        user.save()
        self.assertEqual(user.subscribed_journalists.count(), 0)
        self.assertEqual(user.subscribed_publishers.count(), 0)


class ArticleModelTests(NewsTestCase):
    def test_article_starts_unapproved(self):
        self.assertFalse(self.pending_article.approved)

    def test_independent_flag(self):
        self.assertTrue(self.independent_article.is_independent)
        self.assertFalse(self.publisher_article.is_independent)

    def test_author_must_be_a_journalist(self):
        article = Article(title="x", content="y", author=self.reader)
        with self.assertRaises(ValidationError):
            article.full_clean()

    def test_author_must_belong_to_publisher(self):
        article = Article(title="x", content="y", author=self.journalist,
                          publisher=self.other_publisher)
        with self.assertRaises(ValidationError):
            article.full_clean()
