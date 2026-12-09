"""Website views for the news application."""
from django.contrib import messages
from django.contrib.auth import login
from django.contrib.auth.decorators import login_required, permission_required
from django.core.exceptions import PermissionDenied
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_POST

from .forms import ArticleForm, NewsletterForm, RegistrationForm
from .models import Article, CustomUser, Newsletter, Publisher


# ---------------------------------------------------------------------------
# Small helpers
# ---------------------------------------------------------------------------

def user_can_manage(user, author_id):
    """Editors manage everything; journalists only their own work."""
    if user.is_superuser or user.is_editor:
        return True
    return user.is_journalist and author_id == user.pk


def user_can_view_article(user, article):
    """Approved articles are public; drafts only for author and editors."""
    if article.approved:
        return True
    if not user.is_authenticated:
        return False
    return user.is_superuser or user.is_editor or user.pk == article.author_id


# ---------------------------------------------------------------------------
# Accounts
# ---------------------------------------------------------------------------

def register(request):
    """Sign a new user up and log them in."""
    form = RegistrationForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        user = form.save()
        login(request, user)
        messages.success(request, "Welcome! Your account was created.")
        return redirect("news:home")
    return render(request, "registration/register.html", {"form": form})


# ---------------------------------------------------------------------------
# Reading articles and newsletters
# ---------------------------------------------------------------------------

def home(request):
    """List all approved articles."""
    articles = Article.objects.filter(approved=True).select_related(
        "author", "publisher"
    )
    return render(request, "news/home.html", {"articles": articles})


def article_detail(request, pk):
    """Show one article."""
    article = get_object_or_404(
        Article.objects.select_related("author", "publisher"), pk=pk
    )
    if not user_can_view_article(request.user, article):
        raise Http404("No article matches the given query.")
    user = request.user
    context = {
        "article": article,
        "can_manage": user.is_authenticated
        and user_can_manage(user, article.author_id),
        "can_approve": user.has_perm("news.approve_article")
        and not article.approved,
    }
    return render(request, "news/article_detail.html", context)


def newsletter_list(request):
    """List all newsletters."""
    newsletters = Newsletter.objects.select_related("author")
    return render(
        request, "news/newsletter_list.html", {"newsletters": newsletters}
    )


def newsletter_detail(request, pk):
    """Show one newsletter and its articles."""
    newsletter = get_object_or_404(Newsletter, pk=pk)
    user = request.user
    context = {
        "newsletter": newsletter,
        "articles": newsletter.articles.filter(approved=True),
        "can_manage": user.is_authenticated
        and user_can_manage(user, newsletter.author_id),
    }
    return render(request, "news/newsletter_detail.html", context)


# ---------------------------------------------------------------------------
# Journalists (and editors) manage articles
# ---------------------------------------------------------------------------

@login_required
@permission_required("news.add_article", raise_exception=True)
def my_articles(request):
    """A journalist's own articles, including those awaiting approval."""
    articles = request.user.articles.select_related("publisher")
    return render(request, "news/my_articles.html", {"articles": articles})


@login_required
@permission_required("news.add_article", raise_exception=True)
def article_create(request):
    """Journalists write a new article (it starts unapproved)."""
    form = ArticleForm(request.POST or None,
                       instance=Article(author=request.user))
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "Article submitted for editor approval.")
        return redirect("news:my_articles")
    return render(
        request, "news/article_form.html",
        {"form": form, "title": "Write an article"},
    )


@login_required
@permission_required("news.change_article", raise_exception=True)
def article_edit(request, pk):
    """Edit an article (journalists: own only; editors: any)."""
    article = get_object_or_404(Article, pk=pk)
    if not user_can_manage(request.user, article.author_id):
        raise PermissionDenied
    form = ArticleForm(request.POST or None, instance=article)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "Article updated.")
        return redirect("news:article_detail", pk=article.pk)
    return render(
        request, "news/article_form.html",
        {"form": form, "title": "Edit article"},
    )


@login_required
@permission_required("news.delete_article", raise_exception=True)
def article_delete(request, pk):
    """Delete an article after confirmation."""
    article = get_object_or_404(Article, pk=pk)
    if not user_can_manage(request.user, article.author_id):
        raise PermissionDenied
    if request.method == "POST":
        article.delete()
        messages.success(request, "Article deleted.")
        return redirect("news:home")
    return render(
        request, "news/confirm_delete.html", {"object": article}
    )


# ---------------------------------------------------------------------------
# Editors review and approve articles
# ---------------------------------------------------------------------------

@login_required
@permission_required("news.approve_article", raise_exception=True)
def review_queue(request):
    """List the articles that are waiting for approval."""
    articles = Article.objects.filter(approved=False).select_related(
        "author", "publisher"
    )
    return render(request, "news/review_queue.html", {"articles": articles})


@login_required
@permission_required("news.approve_article", raise_exception=True)
@require_POST
def article_approve(request, pk):
    """Approve an article. Saving it fires the post_save signal, which
    emails subscribers and posts to X (see news/signals.py)."""
    article = get_object_or_404(Article, pk=pk)
    if article.approved:
        messages.info(request, "That article is already approved.")
    else:
        article.approved = True
        article.approved_by = request.user
        article.approved_at = timezone.now()
        article.save()
        messages.success(request, f"'{article.title}' was approved.")
    return redirect("news:review_queue")


# ---------------------------------------------------------------------------
# Newsletters: journalists create, editors and journalists change
# ---------------------------------------------------------------------------

@login_required
@permission_required("news.add_newsletter", raise_exception=True)
def newsletter_create(request):
    """Journalists create a newsletter."""
    form = NewsletterForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        newsletter = form.save(commit=False)
        newsletter.author = request.user
        newsletter.save()
        form.save_m2m()
        messages.success(request, "Newsletter created.")
        return redirect("news:newsletter_detail", pk=newsletter.pk)
    return render(
        request, "news/newsletter_form.html",
        {"form": form, "title": "Create a newsletter"},
    )


@login_required
@permission_required("news.change_newsletter", raise_exception=True)
def newsletter_edit(request, pk):
    """Edit a newsletter (journalists: own only; editors: any)."""
    newsletter = get_object_or_404(Newsletter, pk=pk)
    if not user_can_manage(request.user, newsletter.author_id):
        raise PermissionDenied
    form = NewsletterForm(request.POST or None, instance=newsletter)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "Newsletter updated.")
        return redirect("news:newsletter_detail", pk=newsletter.pk)
    return render(
        request, "news/newsletter_form.html",
        {"form": form, "title": "Edit newsletter"},
    )


@login_required
@permission_required("news.delete_newsletter", raise_exception=True)
def newsletter_delete(request, pk):
    """Delete a newsletter after confirmation."""
    newsletter = get_object_or_404(Newsletter, pk=pk)
    if not user_can_manage(request.user, newsletter.author_id):
        raise PermissionDenied
    if request.method == "POST":
        newsletter.delete()
        messages.success(request, "Newsletter deleted.")
        return redirect("news:newsletter_list")
    return render(
        request, "news/confirm_delete.html", {"object": newsletter}
    )


# ---------------------------------------------------------------------------
# Readers manage their subscriptions
# ---------------------------------------------------------------------------

@login_required
def subscriptions(request):
    """Show publishers and journalists a reader can follow."""
    if not request.user.is_reader:
        raise PermissionDenied
    context = {
        "publishers": Publisher.objects.all(),
        "journalists": CustomUser.objects.filter(role=CustomUser.JOURNALIST),
        "my_publishers": set(
            request.user.subscribed_publishers.values_list("pk", flat=True)
        ),
        "my_journalists": set(
            request.user.subscribed_journalists.values_list("pk", flat=True)
        ),
    }
    return render(request, "news/subscriptions.html", context)


@login_required
@require_POST
def toggle_subscription(request, kind, pk):
    """Subscribe to (or unsubscribe from) a publisher or journalist."""
    if not request.user.is_reader:
        raise PermissionDenied
    if kind == "publisher":
        target = get_object_or_404(Publisher, pk=pk)
        relation = request.user.subscribed_publishers
    elif kind == "journalist":
        target = get_object_or_404(
            CustomUser, pk=pk, role=CustomUser.JOURNALIST
        )
        relation = request.user.subscribed_journalists
    else:
        raise Http404("Unknown subscription type.")

    if relation.filter(pk=target.pk).exists():
        relation.remove(target)
        messages.info(request, f"You unsubscribed from {target}.")
    else:
        relation.add(target)
        messages.success(request, f"You subscribed to {target}.")
    return redirect("news:subscriptions")
