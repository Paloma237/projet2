from django.views.generic import ListView

from campusnest.core.models import Cite
from campusnest.global_data.enums import STATUT_CHOICES


class ListeCitesView(ListView):
    """
    Page d'accueil : liste des cités actives avec au moins une chambre disponible.
    URL : /
    """
    model = Cite
    template_name = 'home/accueil.html'
    context_object_name = 'cites'

    def get_queryset(self):
        return (
            Cite.objects
            .filter(
                is_deleted=False,
                activate_date__isnull=False,   # cité activée (ActivatorModel)
                proprietaire__is_active=True,   # propriétaire validé par l'admin
            )
            .prefetch_related('photo_cite', 'chambres')
            .order_by('-created')
        )