import unicodedata
from datetime import timedelta

from django.contrib.auth.views import LoginView
from django.db import transaction
from django.http import HttpResponse
from django.utils import timezone
from django.utils.crypto import salted_hmac

from .models import LoginWindow


class LimitedLogin(LoginView):
    template_name = "login.html"

    @transaction.atomic
    def post(self, request, *args, **kwargs):
        now = timezone.now()
        LoginWindow.objects.filter(until__lte=now).delete()
        name = (
            unicodedata.normalize("NFKC", request.POST.get("username", "")[:512]).strip().casefold()
        )
        identity = salted_hmac("login", name, algorithm="sha256").hexdigest()
        window, _ = LoginWindow.objects.select_for_update().get_or_create(
            identity=identity, defaults={"until": now + timedelta(minutes=15)}
        )
        if window.failures >= 5:
            return HttpResponse(
                "Zu viele Anmeldeversuche. Bitte später erneut versuchen.",
                status=429,
                headers={"Retry-After": str(max(1, int((window.until - now).total_seconds())))},
            )
        result = super().post(request, *args, **kwargs)
        if result.status_code == 302:
            window.delete()
        else:
            window.failures += 1
            window.save()
        return result
