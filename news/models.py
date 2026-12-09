"""Database models for the news application."""
from django.conf import settings
from django.contrib.auth.models import AbstractUser
from django.core.exceptions import ValidationError
from django.db import models

from .permissions import assign_role_group


class CustomUser(AbstractUser):
    """A user with a role: reader, editor or journalist."""

    READER = "reader"
    EDITOR = "editor"
    JOURNALIST = "journalist"
    ROLE_CHOICES = [
        (READER, "Reader"),
        (EDITOR, "Editor"),
        (JOURNALIST, "Journalist"),
    ]

    role = models.CharField(
        max_length=20, choices=ROLE_CHOICES, default=READER
    )

    # Fields used by readers only.
    subscribed_publishers = models.ManyToManyField(
        "Publisher", blank=True, related_name="subscribers"
    )
    subscribed_journalists = models.ManyToManyField(
        "self",
        blank=True,
        symmetrical=False,
        related_name="subscribers",
        limit_choices_to={"role": JOURNALIST},
    )

    @property
    def is_reader(self):
        """bool: True if the user has the reader role."""
        return self.role == self.READER

    @property
    def is_editor(self):
        """bool: True if the user has the editor role."""
        return self.role == self.EDITOR

    @property
    def is_journalist(self):
        """bool: True if the user has the journalist role."""
        return self.role == self.JOURNALIST

    def save(self, *args, **kwargs):
        """Save the user, then keep their group and fields in line."""
        super().save(*args, **kwargs)
        assign_role_group(self)
        if not self.is_reader:
            # Only readers have subscriptions.
            self.subscribed_publishers.clear()
            self.subscribed_journalists.clear()

    # The task says fields that do not belong to the user's role are 'None'.
    def get_subscribed_publishers(self):
        """Publishers a reader follows; None for other roles."""
        if not self.is_reader:
            return None
        return self.subscribed_publishers.all()

    def get_subscribed_journalists(self):
        """Journalists a reader follows; None for other roles."""
        if not self.is_reader:
            return None
        return self.subscribed_journalists.all()

    def get_independent_articles(self):
        """Articles a journalist published without a publisher."""
        if not self.is_journalist:
            return None
        return self.articles.filter(publisher__isnull=True)

    def get_independent_newsletters(self):
        """Newsletters a journalist published; None for other roles."""
        if not self.is_journalist:
            return None
        return self.newsletters.all()


class Publisher(models.Model):
    """A publication with its own editors and journalists."""

    name = models.CharField(max_length=150, unique=True)
    description = models.TextField(blank=True)
    editors = models.ManyToManyField(
        settings.AUTH_USER_MODEL,
        blank=True,
        related_name="editor_of_publishers",
        limit_choices_to={"role": CustomUser.EDITOR},
    )
    journalists = models.ManyToManyField(
        settings.AUTH_USER_MODEL,
        blank=True,
        related_name="journalist_of_publishers",
        limit_choices_to={"role": CustomUser.JOURNALIST},
    )

    def __str__(self):
        return self.name


class Article(models.Model):
    """A news article written by a journalist.

    If publisher is empty the article is an independent article of the
    journalist; otherwise it is content of that publisher.
    """

    title = models.CharField(max_length=200)
    content = models.TextField()
    author = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="articles",
        limit_choices_to={"role": CustomUser.JOURNALIST},
    )
    publisher = models.ForeignKey(
        Publisher,
        on_delete=models.CASCADE,
        related_name="articles",
        null=True,
        blank=True,
    )
    created_at = models.DateTimeField(auto_now_add=True)
    approved = models.BooleanField(default=False)
    approved_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        related_name="approved_articles",
        null=True,
        blank=True,
        editable=False,
    )
    approved_at = models.DateTimeField(null=True, blank=True, editable=False)
    # Set once subscribers were told, so an article is sent only once.
    subscribers_notified = models.BooleanField(default=False, editable=False)

    class Meta:
        ordering = ["-created_at"]
        permissions = [("approve_article", "Can approve articles")]

    def __str__(self):
        return self.title

    @property
    def is_independent(self):
        return self.publisher_id is None

    def clean(self):
        """Check the author is a journalist of the chosen publisher."""
        if self.author_id is None:
            return
        if not self.author.is_journalist:
            raise ValidationError("Only journalists can write articles.")
        if (self.publisher_id
                and not self.publisher.journalists.filter(
                    pk=self.author_id).exists()):
            raise ValidationError(
                "The author is not a journalist at this publisher."
            )


class Newsletter(models.Model):
    """A curated collection of articles created by a journalist."""

    title = models.CharField(max_length=200)
    description = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    author = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="newsletters",
        limit_choices_to={"role": CustomUser.JOURNALIST},
    )
    articles = models.ManyToManyField(
        Article, blank=True, related_name="newsletters"
    )

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return self.title
