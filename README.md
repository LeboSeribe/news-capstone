# Daily News: Django news application

Readers follow publishers and journalists. Journalists write articles and
newsletters. Editors review and approve articles. When an article is
approved, its subscribers are emailed and a post is made on X. A
token-secured REST API gives third-party clients access to the articles.

* **Roles:** Reader, Editor and Journalist, each with its own group and
  permissions.
* **Approval workflow:** Django `post_save` signal (emails and X post).
* **REST API:** Django REST Framework with token authentication.
* **Tests:** 110 unit tests, with mocking for email and X.
* **Documentation:** Sphinx HTML documentation in `docs/_build/html`.
* **Container:** a `Dockerfile` to run the app anywhere.

## Project layout

```
news_project/   settings and root URLs
news/           the app: models, views, API, signals, tests, templates
docs/           Sphinx documentation (generated HTML in docs/_build/html)
Planning/       planning document and diagrams (ERD, sequence diagram)
Dockerfile      container definition
requirements.txt        packages needed to run the app
requirements-docs.txt   extra packages to rebuild the documentation
```

## Run it with a virtual environment (venv)

You need Python 3.10 or newer.

```bash
# 1. Get the code
git clone https://github.com/LeboSeribe/news-capstone.git
cd news-capstone

# 2. Create and activate a virtual environment
python -m venv venv
venv\Scripts\activate            # Windows
source venv/bin/activate         # macOS / Linux

# 3. Install the packages
pip install -r requirements.txt  # use pip3 if pip does not work

# 4. Create the database tables
python manage.py migrate

# 5. (Optional) create an admin user for /admin
python manage.py createsuperuser

# 6. Start the server
python manage.py runserver
```

Open http://127.0.0.1:8000/ in your browser. Emails (for approved
articles) are printed in the terminal, so no mail account is needed.

Run the tests with `python manage.py test`.

Use `/admin/` (with your superuser) to create **publishers** and to add
journalists and editors to them.

## Run it with Docker

You need Docker installed (or an online environment that has it, such as a
GitHub Codespace).

```bash
# Build the image (run this in the folder that contains the Dockerfile)
docker build -t news-app .

# Run it, mapping port 8000 of the container to port 8000 on your computer
docker run -p 8000:8000 news-app
```

Open http://localhost:8000/. The container creates the database tables when
it starts. To create an admin user, open a second terminal and run:

```bash
docker ps                                  # copy the container ID
docker exec -it <container-id> python manage.py createsuperuser
```

The database lives inside the container, so it is empty again when you
start a new container. To pass settings (see below), add
`-e NAME=value` or `--env-file .env` to the `docker run` command.

## Configuration and secrets

The app runs with **no secrets** at all. Everything below is optional and is
read from environment variables. **Never put passwords, keys or tokens in the
code or commit them to Git.** Keep them in your own environment or in a
`.env` file, which `.gitignore` excludes from the repository.

| Variable | What it is and how to get it |
|---|---|
| `DJANGO_SECRET_KEY` | Django's secret key. Generate one with `python -c "from django.core.management.utils import get_random_secret_key as k; print(k())"` and set it before any real deployment. |
| `DJANGO_DEBUG` | `1` (default) or `0` for production. |
| `DJANGO_ALLOWED_HOSTS` | Comma-separated host names, needed when `DJANGO_DEBUG=0`. |
| `X_CONSUMER_KEY`, `X_CONSUMER_SECRET`, `X_ACCESS_TOKEN`, `X_ACCESS_TOKEN_SECRET` | Credentials for posting approved articles to X. Create a developer account and app at the X developer portal and copy the keys and tokens. If they are missing, the X post is skipped and everything else still works. |
| `EMAIL_BACKEND`, `DEFAULT_FROM_EMAIL` | Email settings. The default prints emails in the terminal. |
| `USE_MARIADB`, `DB_NAME`, `DB_USER`, `DB_PASSWORD`, `DB_HOST`, `DB_PORT` | Use MariaDB instead of SQLite (see below). The database password is your own MariaDB user's password. |

Example `.env` style values (set them in your shell; do not commit them):

```bash
export X_CONSUMER_KEY=your-key
export X_CONSUMER_SECRET=your-secret
export X_ACCESS_TOKEN=your-token
export X_ACCESS_TOKEN_SECRET=your-token-secret
```

### MariaDB (optional)

1. Install MariaDB and create a database:
   `CREATE DATABASE news_db CHARACTER SET utf8mb4;`
2. `pip install mysqlclient`
3. Set `USE_MARIADB=1`, `DB_NAME`, `DB_USER`, `DB_PASSWORD` and `DB_HOST`,
   then run `python manage.py migrate`.

## Documentation

The generated documentation is stored in the repository. Open
`docs/_build/html/index.html` in a browser.

To rebuild it:

```bash
pip install -r requirements-docs.txt
cd docs
make html            # on Windows: make.bat html
```

## REST API

Get a token with `POST /api/token/` (username and password), then send
`Authorization: Token <token>` with each request. Main endpoints:
`GET /api/articles/`, `GET /api/articles/subscribed/`,
`GET|PUT|DELETE /api/articles/<id>/`, `POST /api/articles/`,
`POST /api/articles/<id>/approve/` (editors only), plus
`/api/newsletters/`, `/api/publishers/` and `/api/users/me/`.
See `Planning/planning.md` for the full design.

## Git branches

* `main`: the finished project.
* `docs`: docstrings and the Sphinx documentation (merged into `main`).
* `container`: the Dockerfile (merged into `main`).
