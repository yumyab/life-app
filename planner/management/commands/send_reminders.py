import datetime
from collections import defaultdict
from django.conf import settings
from django.core.mail import send_mail
from django.core.management.base import BaseCommand
from django.utils import timezone
from planner.models import Task
from spaces.models import Membership


class Command(BaseCommand):
    help = "Email reminders for tasks due today/tomorrow (respects Ours/Mine)."

    def handle(self, *args, **opts):
        today = timezone.localdate()
        window = [today, today + datetime.timedelta(days=1)]
        per_email = defaultdict(list)
        for t in Task.objects.filter(done=False, due_date__in=window).select_related("space", "created_by"):
            members = Membership.objects.filter(space=t.space).select_related("user")
            if t.visibility == "mine":
                users = [t.created_by]
            else:
                users = [m.user for m in members]
            for u in users:
                if u.email:
                    per_email[u.email].append(t)
        sent = 0
        for email, tasks in per_email.items():
            body = "due soon —\n\n" + "\n".join(f"  • {t.title}  ({t.due_date})" for t in tasks)
            try:
                send_mail("life · reminders", body, settings.DEFAULT_FROM_EMAIL, [email])
                sent += 1
            except Exception as e:
                self.stderr.write(f"{email}: {e}")
        self.stdout.write(f"reminder emails sent: {sent}")
