import re

from django.core.exceptions import ImproperlyConfigured


def secure(host, key, role):
    if (
        len(host) > 253
        or "." not in host
        or any(
            not re.fullmatch(r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?", label)
            for label in host.split(".")
        )
        or len(key) < 50
        or len(set(key)) < 10
        or role != "runtime"
    ):
        raise ImproperlyConfigured("Check production host, signing key and runtime role")
    return dict(
        # A private host cannot opt its parent network into public HSTS preload.
        SILENCED_SYSTEM_CHECKS=["security.W005", "security.W021"],
        ALLOWED_HOSTS=[host],
        SESSION_COOKIE_SECURE=True,
        CSRF_COOKIE_SECURE=True,
        SECURE_SSL_REDIRECT=True,
        SECURE_HSTS_SECONDS=86400,
        SECURE_PROXY_SSL_HEADER=("HTTP_X_FORWARDED_PROTO", "https"),
    )
