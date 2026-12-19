"""Shared lightweight options for the CLI and desktop interface."""

from enum import Enum

TYPES = ("all", "image", "video", "mview")


class DownloadSorting(Enum):
    TITLE_BASED = "Title-based"
    USERNAME_BASED = "Username-based"
    ALL_IN_ONE = "All-in-one"

    def __str__(self):
        return self.value
