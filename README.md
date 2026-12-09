# Daily News: Django news application (capstone)

Readers follow publishers and journalists. Journalists write articles and
newsletters. Editors review and approve articles. When an article is
approved, its subscribers are emailed and the article is posted on X. A
token-protected REST API exposes the articles to third-party clients.

## Features
* Custom user with three roles (Reader, Editor, Journalist); each role is
  put in a group with its own permissions.
* Publishers with many editors and journalists; independent journalists.
* Articles (approval workflow), newsletters (curated collections).
* Editor review queue with access control.
* **Option 1, Django signals:** `post_save` on `Article` emails subscribers
  and posts to X once, when an article becomes approved (`news/signals.py`).
* REST API with DRF token authentication and role-based authorisation.
* 110 automated tests (`news/tests/`), with mocking for email and X.

## Run it
```bash
python -m venv venv
venv\Scripts\activate          # Windows  (macOS/Linux: source venv/bin/activate)
pip install -r requirements.txt
python manage.py migrate
python manage.py createsuperuser     # optional, for /admin
python manage.py runserver
```
Open http://127.0.0.1:8000/. Emails are printed in the terminal.

Use `/admin/` to create **publishers** and to add journalists/editors to
them (journalists need to belong to a publisher to write publisher content).

## Run the tests
```bash
python manage.py test
```

## MariaDB
The project uses SQLite by default. To use MariaDB:
1. Install MariaDB and create a database: `CREATE DATABASE news_db CHARACTER SET utf8mb4;`
2. `pip install mysqlclient`
3. Set environment variables, then migrate:
```bash
set USE_MARIADB=1            # PowerShell: $env:USE_MARIADB="1"
set DB_NAME=news_db
set DB_USER=your_user
set DB_PASSWORD=your_password
set DB_HOST=localhost
python manage.py migrate
```
(macOS/Linux: use `export` instead of `set`.)

## X (Twitter) setup
Create keys in the X developer portal and set these environment variables
(never put them in the code):
`X_CONSUMER_KEY`, `X_CONSUMER_SECRET`, `X_ACCESS_TOKEN`,
`X_ACCESS_TOKEN_SECRET`. If they are missing the post is skipped and
everything else still works. Tests mock the X call, so no keys are needed.

## API
Get a token, then send it in the `Authorization` header.

```
POST /api/token/   body: {"username": "...", "password": "..."}
Authorization: Token <your token>
```

| Method and URL | Who | What |
|---|---|---|
| GET `/api/articles/` | any role | approved articles |
| GET `/api/articles/subscribed/` | reader | approved articles from subscriptions |
| GET `/api/articles/<id>/` | any role | one article |
| POST `/api/articles/` | journalist | create article (needs approval) |
| PUT `/api/articles/<id>/` | editor, own journalist | update |
| DELETE `/api/articles/<id>/` | editor, own journalist | delete |
| GET `/api/articles/pending/` | editor | articles waiting for approval |
| POST `/api/articles/<id>/approve/` | editor | approve |
| `/api/newsletters/` (+ `<id>/`) | read: all; create: journalist; edit/delete: editor, own journalist | newsletters |
| GET `/api/publishers/` | any role | publishers |
| GET `/api/users/me/` | any role | own profile |

Postman: set Authorization type to "API Key" or add a header
`Authorization: Token <token>`; for POST choose Body, raw, JSON, e.g.
`{"title": "My scoop", "content": "Text"}`.

## Project layout
```
news_project/        settings, root URLs
news/models.py       CustomUser, Publisher, Article, Newsletter
news/permissions.py  role groups and their permissions
news/signals.py      post_save receiver for approved articles
news/services.py     email and X delivery (mocked in tests)
news/views.py        website views (incl. editor approval)
news/api/            serializers, role permissions, API views, routes
news/templates/      HTML pages
news/tests/          unit tests
Planning/            planning.md and design_diagrams.drawio (ERD + sequence)
```

## Design notes
* Anyone can register and choose a role (convenient for marking). A real
  site would not let people pick the Editor role.
* Approved articles are emailed to readers following the article's
  journalist **or** its publisher (each reader gets at most one email).
* Editors can review any article; there is no per-publisher restriction.
* Approving is only possible through the editor view or
  `POST /api/articles/<id>/approve/`; `PUT` cannot change `approved`.
