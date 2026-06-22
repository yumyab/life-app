"""Read-only bridge to the fodder RSS reader's database.

Both apps share the devbox Postgres instance; we read fodder's `entry`/`feed`/`user`
tables directly (SELECT only), joined to the current life user by Google email.
"""
import logging

import psycopg
from django.conf import settings

log = logging.getLogger(__name__)


def configured():
    return bool(getattr(settings, "FODDER_DSN", ""))


def recent_entries(email, limit=8):
    """Most recent entries across this user's fodder feeds. [] if none / no account."""
    if not configured() or not email:
        return []
    sql = """
        SELECT e.title, e.link, e.published, f.title AS feed_title
        FROM entry e
        JOIN feed f ON f.id = e.feed_id
        JOIN "user" u ON u.id = e.owner_id
        WHERE u.email = %s AND e.read = false
        ORDER BY e.published DESC NULLS LAST
        LIMIT %s
    """
    with psycopg.connect(settings.FODDER_DSN, connect_timeout=4) as conn:
        with conn.cursor() as cur:
            cur.execute(sql, (email, limit))
            rows = cur.fetchall()
    return [
        {"title": title or "(untitled)", "link": link, "when": published, "feed": feed_title}
        for (title, link, published, feed_title) in rows
    ]
