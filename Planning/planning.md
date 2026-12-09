# News Application: Planning and Design

## 1. Purpose
A Django news site where independent journalists and publishers publish
articles, editors approve them, and readers subscribe to publishers or
journalists. Approved articles are emailed to subscribers and posted on X.
A token-protected REST API gives third-party clients access to the same
articles.

## 2. Users and roles
| Role | What they can do |
|---|---|
| Reader | View approved articles and newsletters; subscribe to publishers and journalists |
| Journalist | Create, view, update and delete their own articles and newsletters |
| Editor | View, update and delete any article/newsletter; approve articles |

## 3. Functional requirements
| ID | Requirement |
|---|---|
| FR1 | Users register, log in and log out. Each user has one role. |
| FR2 | A user is put in the group matching their role; each group has the permissions listed above. |
| FR3 | Readers can subscribe to publishers and to journalists. Journalists and editors have no subscriptions (the reader fields are `None`), and readers have no authored content (the journalist fields are `None`). |
| FR4 | Journalists write articles, independently or for a publisher they belong to. New articles start as not approved. |
| FR5 | Journalists create newsletters, curated from approved articles. |
| FR6 | Editors see a review queue and approve articles. Only editors can approve. |
| FR7 | When an article is approved, subscribers of its journalist or publisher are emailed and a post is made on X. This happens once per article. |
| FR8 | Readers can view approved articles and all newsletters. |
| FR9 | REST API: `GET /api/articles/`, `GET /api/articles/subscribed/`, `GET /api/articles/<id>/`, `POST /api/articles/`, `PUT /api/articles/<id>/`, `DELETE /api/articles/<id>/`. |
| FR10 | API authentication uses tokens (`/api/token/`, `/api/login/`). |
| FR11 | API authorisation by role: only journalists POST, only editors approve, readers can only view. |
| FR12 | DRF serializers for Article, User, Newsletter and Publisher. |
| FR13 | Automated unit tests for the API, subscriptions, roles, newsletters and the approval logic. |

## 4. Non-functional requirements
| ID | Requirement |
|---|---|
| NFR1 | Security: login required for the API; permissions enforced on the server (not just hidden buttons); passwords validated and hashed; CSRF protection on forms; secrets (X keys, DB password) come from environment variables. |
| NFR2 | Reliability: a failing email server or X API must never stop an approval (errors are logged). |
| NFR3 | Maintainability: PEP 8, modular code (models, services, signals, API in separate modules), comments and docstrings. |
| NFR4 | Testability: delivery code is isolated in `services.py` so it can be mocked. |
| NFR5 | Portability: SQLite by default, MariaDB by environment variable. |
| NFR6 | Usability: simple, responsive pages; navigation changes with the user's role; clear success and error messages. |
| NFR7 | Data integrity: normalised tables (3NF), foreign keys and unique constraints. |

## 5. Data design (normalised)
Tables (see `design_diagrams.drawio`, page 1 for the ERD):

| Table | Columns |
|---|---|
| CustomUser | id PK, username, email, password, role, (Django auth fields) |
| Publisher | id PK, name (unique), description |
| Article | id PK, title, content, author_id FK, publisher_id FK null, created_at, approved, approved_by_id FK null, approved_at, subscribers_notified |
| Newsletter | id PK, title, description, created_at, author_id FK |
| PublisherEditor | id PK, publisher_id FK, user_id FK |
| PublisherJournalist | id PK, publisher_id FK, user_id FK |
| ReaderPublisherSubscription | id PK, user_id FK, publisher_id FK |
| ReaderJournalistSubscription | id PK, from_user_id FK (reader), to_user_id FK (journalist) |
| NewsletterArticle | id PK, newsletter_id FK, article_id FK |

Normalisation:
* **1NF:** every column holds one value; lists (editors, subscriptions,
  newsletter articles) live in their own rows, not in comma lists.
* **2NF:** the many-to-many tables have a single surrogate key, and their
  other columns are only the two foreign keys, so nothing depends on part of
  a key.
* **3NF:** no column depends on another non-key column. A publisher's name is
  stored once in `Publisher` and referenced by id; the author's details stay
  in `CustomUser`.

Design decisions:
* An article always has a journalist as `author`. If `publisher` is empty it
  is an independent article; otherwise it is publisher content. The author
  must belong to that publisher.
* `subscribers_notified` stops the same article being emailed twice.
* Reader-only and journalist-only fields stay in one `CustomUser` table
  (the task asks for a custom user). Fields that do not suit the role are
  cleared and shown as `None`.

## 6. Access control design
Groups hold Django permissions; views use `permission_required`, plus an
ownership check (journalists only change their own work). The API uses the
same rules through role permission classes.

| Action | Reader | Journalist | Editor |
|---|---|---|---|
| View approved articles / newsletters | yes | yes | yes |
| View unapproved articles | no | own only | all |
| Create article / newsletter | no | yes | no |
| Update / delete article or newsletter | no | own only | any |
| Approve article | no | no | yes |
| Subscribe | yes | no | no |

## 7. Approval flow (Option 1: Django signals)
Editor approves, so the article is saved with `approved=True`, and the
`post_save` signal sends the emails and the X post. See page 2 of
`design_diagrams.drawio`. I chose signals so the same logic runs whether the
article is approved on the website, through the API or in the admin.

## 8. API design
| Method and URL | Who | Result |
|---|---|---|
| POST `/api/token/` | anyone | token for valid username and password |
| GET `/api/articles/` | any logged-in role | approved articles |
| GET `/api/articles/subscribed/` | reader | approved articles from followed journalists/publishers |
| GET `/api/articles/<id>/` | any logged-in role | one article (drafts only for author/editors) |
| POST `/api/articles/` | journalist | create (unapproved) |
| PUT/PATCH `/api/articles/<id>/` | editor, own journalist | update |
| DELETE `/api/articles/<id>/` | editor, own journalist | delete |
| GET `/api/articles/pending/` | editor | articles waiting for approval |
| POST `/api/articles/<id>/approve/` | editor | approve |
| GET/POST/PUT/DELETE `/api/newsletters/...` | see table in section 6 | newsletters |
| GET `/api/publishers/` | any logged-in role | publishers |
| GET `/api/users/me/` | any logged-in role | own profile |

Status codes: 200/201/204 success, 400 invalid data, 401 not logged in,
403 wrong role, 404 not found, 405 method not allowed.

## 9. UI / UX plan
One shared layout with a header (site name, links for the user's role,
log in/out). Pages:

```
Home .............. list of approved article cards (title, author, source, summary)
Article page ...... full article; Approve (editor), Edit/Delete (owner/editor)
Newsletters ....... list of newsletters; newsletter page with its articles
Register / Login .. simple forms; register lets the user choose a role
Journalist ........ My articles (with status), Write article, New newsletter
Editor ............ Review queue table with Approve / Reject buttons
Reader ............ Subscriptions page with Subscribe / Unsubscribe buttons
```
Wireframe of the home page:
```
+--------------------------------------------------------------+
| Daily News   Articles  Newsletters  Subscriptions   user [Out]|
+--------------------------------------------------------------+
|  Latest articles                                              |
|  +--------------------------------------------------------+  |
|  | Article title (link)                                    |  |
|  | By journalist, for publisher - 6 Dec 2026               |  |
|  | First 35 words of the article ...                       |  |
|  +--------------------------------------------------------+  |
|  (more cards)                                                 |
+--------------------------------------------------------------+
```
Messages (success, info, error) appear above the content. Destructive
actions ask for confirmation.

## 10. Test plan
`python manage.py test` runs tests in `news/tests/`:
* `test_models.py`: roles, groups, permissions, role-specific fields.
* `test_api.py`: authentication, access per role, reader subscriptions,
  journalist create/update/delete, editor approve/delete, newsletters,
  publishers; both successful and failing requests.
* `test_signals.py`: emails to the right subscribers only, once only; X post
  (mocked `requests.post`); failures handled; signal call counts with mocks.
* `test_views.py`: registration, login, access control, editor and
  journalist workflows, subscriptions.
