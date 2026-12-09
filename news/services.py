"""Helpers that deliver an approved article to its audience."""
import logging

import requests
from django.conf import settings
from django.core.mail import send_mass_mail
from django.db.models import Q
from django.urls import reverse
from requests_oauthlib import OAuth1

from .models import CustomUser

logger = logging.getLogger(__name__)

X_POST_URL = "https://api.twitter.com/2/tweets"
MAX_POST_LENGTH = 280


def get_article_subscribers(article):
    """Readers who follow the article's journalist or its publisher."""
    audience = Q(subscribed_journalists=article.author)
    if article.publisher_id:
        audience |= Q(subscribed_publishers=article.publisher)
    return (
        CustomUser.objects.filter(role=CustomUser.READER)
        .filter(audience)
        .exclude(email="")
        .distinct()
    )


def build_email(article, recipient):
    """Return the (subject, body, from, to) tuple for one subscriber."""
    link = settings.SITE_URL + reverse(
        "news:article_detail", args=[article.pk]
    )
    source = article.publisher.name if article.publisher else "independent"
    body = (
        f"Hi {recipient.username},\n\n"
        f"A new article by {article.author.username} ({source}) "
        f"has been published:\n\n"
        f"{article.title}\n\n{article.content}\n\n"
        f"Read it online: {link}\n"
    )
    return (
        f"New article: {article.title}",
        body,
        settings.DEFAULT_FROM_EMAIL,
        [recipient.email],
    )


def send_article_email(article):
    """Email an approved article to its subscribers.

    Returns the number of emails sent (0 if nobody is subscribed or the
    email system fails; a failure is logged, never raised).
    """
    messages = [
        build_email(article, recipient)
        for recipient in get_article_subscribers(article)
    ]
    if not messages:
        return 0
    try:
        return send_mass_mail(messages, fail_silently=False)
    except Exception:  # email is best effort, so never break approval
        logger.exception("Could not email article %s", article.pk)
        return 0


def build_post_text(article):
    """Text of the X post, cut to the 280 character limit."""
    author = article.author.get_full_name() or article.author.username
    text = f"New article: {article.title} by {author}"
    if article.publisher:
        text += f" ({article.publisher.name})"
    return text[:MAX_POST_LENGTH]


def post_article_to_x(article):
    """Post about an approved article on X using the requests module.

    Returns True if the post was made. If the X keys are not configured,
    or the call fails, it returns False (failures are logged).
    """
    credentials = settings.X_CREDENTIALS
    if not all(credentials.values()):
        logger.info("X credentials not set; skipping post.")
        return False

    auth = OAuth1(
        credentials["consumer_key"],
        client_secret=credentials["consumer_secret"],
        resource_owner_key=credentials["access_token"],
        resource_owner_secret=credentials["access_token_secret"],
    )
    try:
        response = requests.post(
            X_POST_URL,
            json={"text": build_post_text(article)},
            auth=auth,
            timeout=10,
        )
        response.raise_for_status()
    except requests.RequestException:
        logger.exception("Could not post article %s to X", article.pk)
        return False
    return True
