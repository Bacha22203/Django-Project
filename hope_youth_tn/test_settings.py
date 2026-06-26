"""Test settings — SQLite only (PostgreSQL user cannot create test DBs)."""

import os

os.environ["USE_SQLITE"] = "true"

from hope_youth_tn.settings import *  # noqa: F401, F403

# Force in-memory SQLite even if settings was cached before USE_SQLITE was set.
DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.sqlite3",
        "NAME": ":memory:",
    }
}