"""Names used across the integration."""

from datetime import timedelta
import logging

DOMAIN = "booklogr"
NAME = "BookLogr"
LOGGER = logging.getLogger(__package__)
UPDATE_EVERY = timedelta(minutes=5)

SHELF = "Shelf"
STATUSES = ["To be read", "Currently reading", "Read", "Did not finish"]
# A photo of a pile of books, or one long shelf. More than this goes in another call.
MOST_AT_ONCE = 25
