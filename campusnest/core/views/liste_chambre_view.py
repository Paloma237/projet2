from django.views.generic import ListView

from campusnest.core.models import Chambre
from campusnest.global_data.enums import STATUT_CHOICES


class ListeCambreView(ListView):
    """
    Affiche la liste des chambres disponibles avec filtres optionnels.
    URL : /
    """
    model = Chambre
    template_name = 'home/chambres/liste_chambres.html'
    context_object_name = 'chambres'
    paginate_by = 9

    def get_queryset(self):
        qs = (
            Chambre.objects
            .filter(
                is_deleted=False,
                statut=STATUT_CHOICES.DISPONIBLE,
            )
            .select_related('cite', 'cite__proprietaire')
            .prefetch_related('photo_chambre')
            .order_by('-created')
        )

        # --- Filtres GET optionnels ---
        ville        = self.request.GET.get('ville', '').strip()
        type_chambre = self.request.GET.get('type_chambre', '').strip()
        prix_max     = self.request.GET.get('prix_max', '').strip()
        wifi         = self.request.GET.get('wifi', '')

        if ville:
            qs = qs.filter(cite__ville__icontains=ville)
        if type_chambre:
            qs = qs.filter(type_chambre=type_chambre)
        if prix_max:
            try:
                qs = qs.filter(prix_mensuel__lte=float(prix_max))
            except ValueError:
                pass
        if wifi == '1':
            qs = qs.filter(wifi=True)

        return qs

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        # Renvoie les valeurs GET pour pré-remplir le formulaire de filtre
        ctx['filtres'] = {
            'ville':        self.request.GET.get('ville', ''),
            'type_chambre': self.request.GET.get('type_chambre', ''),
            'prix_max':     self.request.GET.get('prix_max', ''),
            'wifi':         self.request.GET.get('wifi', ''),
        }
        # Nombre total (avant pagination)
        ctx['total_chambres'] = self.get_queryset().count()
        return ctx