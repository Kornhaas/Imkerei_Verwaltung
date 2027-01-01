from django.http import JsonResponse
from django.middleware.csrf import get_token
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_GET

from .models import Placement


@never_cache
@require_GET
def context(request):
    if not request.user.is_authenticated:
        return JsonResponse({}, status=401)
    items = (
        Placement.objects.filter(colony__owner=request.user, end=None)
        .select_related("colony")
        .order_by("colony__number")
    )
    return JsonResponse(
        dict(
            token=get_token(request),
            colonies=[
                dict(id=r.colony_id, box=r.box_id, number=r.colony.number, placement=r.pk)
                for r in items
            ],
        )
    )
