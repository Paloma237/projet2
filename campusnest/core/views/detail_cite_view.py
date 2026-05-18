from django.views.generic import DetailView
from django.shortcuts import get_object_or_404

from campusnest.core.models import Cite, Chambre
from campusnest.global_data.enums import STATUT_CHOICES


class DetailCiteView(DetailView):
    """
    Affiche une cité et toutes ses chambres disponibles.
    URL : /cites/<pk>/
    """
    model = Cite
    template_name = 'home/chambres/detail_cite.html'
    context_object_name = 'cite'

    def get_object(self, queryset=None):
        return get_object_or_404(
            Cite.objects
            .filter(
                is_deleted=False,
                proprietaire__is_active=True,
            )
            .select_related('proprietaire')
            .prefetch_related('photo_cite'),
            pk=self.kwargs['pk'],
        )

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        cite = self.object

        # Toutes les chambres de la cité (disponibles en premier)
        ctx['chambres'] = (
            Chambre.objects
            .filter(cite=cite, is_deleted=False)
            .prefetch_related('photo_chambre')
            .order_by(
                # disponibles d'abord
                'statut',
                '-created',
            )
        )
        ctx['nb_disponibles'] = ctx['chambres'].filter(
            statut=STATUT_CHOICES.DISPONIBLE
        ).count()

        return ctx