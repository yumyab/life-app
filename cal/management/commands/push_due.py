"""Send Web Push notifications for events starting soon (e.g. bin reminders),
then mark them notified so they fire once. Run frequently (every ~15 min)."""
from datetime import timedelta
from django.core.management.base import BaseCommand
from django.utils import timezone
from cal.models import Event
from core import push


class Command(BaseCommand):
    help = "Push reminders for events starting within the window; mark them notified."

    def add_arguments(self, parser):
        parser.add_argument("--window", type=int, default=20, help="minutes ahead to fire")

    def handle(self, *args, **opts):
        if not push.configured():
            self.stdout.write("push not configured; skipping")
            return
        now = timezone.now()
        ahead = now + timedelta(minutes=opts["window"])
        due = Event.objects.filter(
            notified=False, start__gte=now - timedelta(hours=1), start__lte=ahead
        )
        sent = events = 0
        for e in due:
            users = set()
            if (e.visibility or "ours") == "ours" and e.space:
                users = {m.user for m in e.space.memberships.all()}
            if e.created_by:
                users.add(e.created_by)
            t = timezone.localtime(e.start)
            body = t.strftime("%I:%M %p").lstrip("0")
            if e.location:
                body += " · " + e.location
            for u in users:
                sent += push.notify(u, e.title, body, "/calendar/")
            e.notified = True
            e.save(update_fields=["notified"])
            events += 1
        self.stdout.write(f"push_due: {events} events, {sent} notifications")
