"""Web Push (PWA notifications) via VAPID. Inert until VAPID keys are set."""
import base64
import json
from django.conf import settings


def configured():
    return bool(getattr(settings, "VAPID_PUBLIC_KEY", "") and getattr(settings, "VAPID_PRIVATE_PEM_B64", ""))


def public_key():
    return getattr(settings, "VAPID_PUBLIC_KEY", "")


def _vapid():
    from py_vapid import Vapid01
    pem = base64.b64decode(settings.VAPID_PRIVATE_PEM_B64)
    return Vapid01.from_pem(pem)


def send(subscription_info, title, body, url="/"):
    from pywebpush import webpush
    webpush(
        subscription_info=subscription_info,
        data=json.dumps({"title": title, "body": body, "url": url}),
        vapid_private_key=_vapid(),
        vapid_claims={"sub": getattr(settings, "VAPID_SUBJECT", "mailto:you@example.com")},
        ttl=86400,
    )


def notify(user, title, body, url="/"):
    """Send to all of a user's devices; prune dead subscriptions. Returns count sent."""
    if not configured():
        return 0
    from core.models import PushSubscription
    from pywebpush import WebPushException
    n = 0
    for sub in PushSubscription.objects.filter(user=user):
        info = {"endpoint": sub.endpoint, "keys": {"p256dh": sub.p256dh, "auth": sub.auth}}
        try:
            send(info, title, body, url)
            n += 1
        except WebPushException as e:
            code = getattr(getattr(e, "response", None), "status_code", None)
            if code in (404, 410):
                sub.delete()
        except Exception:
            pass
    return n
