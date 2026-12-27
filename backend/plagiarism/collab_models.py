"""Collaboration models for the Real-Time Collaboration integrity engine
(ultimate-feature-enhancement-plan #6).

Isolation note: defined in their own module (mirroring the view-module
strategy) so concurrent sessions editing ``plagiarism/models.py`` cannot
collide; that file imports this module so Django's app registry sees the
models.

Design: no Django Channels/WebSocket infrastructure exists in this
project (verified: no ``channels``/``daphne`` in requirements), so the
collaboration layer is a REST integrity engine — sessions persist in the
database, clients fetch snapshots (polling), and the payload carries an
explicit ``polling`` descriptor so a future WebSocket transport can be
swapped in without changing the analysis contract.
"""

from django.conf import settings
from django.db import models


class CollabSession(models.Model):
    """A shared writing session between two or more contributors."""

    title = models.CharField(max_length=200, default="Untitled collaboration")
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="collab_sessions_created",
    )
    # Shared invite token: knowing the id alone is NOT enough for a
    # non-member to contribute — the join code is required.
    join_code = models.CharField(max_length=12, unique=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-updated_at"]
        indexes = [
            models.Index(fields=["join_code"]),
            models.Index(fields=["created_by", "-updated_at"]),
        ]

    def __str__(self):
        return f"Collab: {self.title} ({self.join_code})"


class CollabContribution(models.Model):
    """One attributed piece of text added by one user to a session."""

    session = models.ForeignKey(
        CollabSession, on_delete=models.CASCADE, related_name="contributions"
    )
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="collab_contributions",
    )
    text = models.TextField()
    word_count = models.IntegerField(default=0)
    # Monotonic edit order within the session (append-only document).
    sequence = models.IntegerField(default=0)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["sequence", "id"]
        indexes = [
            models.Index(fields=["session", "sequence"]),
            models.Index(fields=["session", "user"]),
        ]

    def __str__(self):
        return (
            f"Contribution #{self.sequence} by user {self.user_id} "
            f"({self.word_count} words)"
        )
