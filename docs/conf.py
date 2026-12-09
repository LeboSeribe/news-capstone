import os
import sys

import django

sys.path.insert(0, os.path.abspath('..'))
os.environ['DJANGO_SETTINGS_MODULE'] = 'news_project.settings'
django.setup()

# Configuration file for the Sphinx documentation builder.
#
# For the full list of built-in configuration values, see the documentation:
# https://www.sphinx-doc.org/en/master/usage/configuration.html

# -- Project information -----------------------------------------------------
# https://www.sphinx-doc.org/en/master/usage/configuration.html#project-information

project = 'News Application'
copyright = '2026, Olebogeng Seribe'
author = 'Olebogeng Seribe'
release = '1.0.0'

# -- General configuration ---------------------------------------------------
# https://www.sphinx-doc.org/en/master/usage/configuration.html#general-configuration

extensions = [
    'sphinx.ext.autodoc',
    'sphinx.ext.viewcode',
    'sphinx.ext.napoleon',
]

templates_path = ['_templates']
exclude_patterns = ['_build', 'Thumbs.db', '.DS_Store']

language = 'en'

# -- Options for HTML output -------------------------------------------------
# https://www.sphinx-doc.org/en/master/usage/configuration.html#options-for-html-output

html_theme = 'sphinx_rtd_theme'
html_static_path = ['_static']


# -- Keep Sphinx away from the database ------------------------------------
# Autodoc prints the value of class attributes. Printing a Django QuerySet
# (e.g. ``queryset = Newsletter.objects...``) would run a database query,
# which fails when the documentation is built on a machine without a
# database. So querysets are skipped.
def skip_querysets(app, what, name, obj, skip, options):
    """Tell autodoc to skip Django QuerySet attributes."""
    from django.db.models import QuerySet

    if isinstance(obj, QuerySet):
        return True
    return skip


def setup(app):
    """Register the autodoc hook."""
    app.connect("autodoc-skip-member", skip_querysets)
