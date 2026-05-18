from django.views import View
from django.views.generic import CreateView, UpdateView, ListView
from django.contrib.auth.mixins import LoginRequiredMixin
from django.shortcuts import render, redirect, get_object_or_404
from django.contrib import messages
from django.urls import reverse_lazy

from campusnest.core.models import Cite, PhotoCity, Chambre, PhotoChambre



# ─────────────────────────────────────────────
#  Mixin : réservé aux propriétaires validés
# ─────────────────────────────────────────────
class ProprietaireRequiredMixin(LoginRequiredMixin):
    """
    Redirige vers la connexion si non authentifié.
    Bloque les comptes non encore validés par l'admin (is_active=False).
    """
    login_url = 'connexion'

    def dispatch(self, request, *args, **kwargs):
        if not request.user.is_authenticated:
            return self.handle_no_permission()
        # Le compte propriétaire doit être actif (validé par l'admin)
        if not request.user.is_active:
            messages.warning(
                request,
                "Votre compte est en attente de validation par l'administrateur. "
                "Vous serez notifié par email dès son activation."
            )
            return redirect('accueil')
        return super().dispatch(request, *args, **kwargs)


# ─────────────────────────────────────────────
#  Mes cités (tableau de bord propriétaire)
# ─────────────────────────────────────────────
class MesCitesView(ProprietaireRequiredMixin, ListView):
    """
    Liste des cités du propriétaire connecté.
    URL : /proprietaire/cites/
    """
    model = Cite
    template_name = 'home/proprietaire/mes_cites.html'
    context_object_name = 'cites'

    def get_queryset(self):
        return (
            Cite.objects
            .filter(proprietaire=self.request.user, is_deleted=False)
            .prefetch_related('photo_cite', 'chambres')
            .order_by('-created')
        )


# ─────────────────────────────────────────────
#  Créer une cité
# ─────────────────────────────────────────────
class CreerCiteView(ProprietaireRequiredMixin, View):
    """
    Formulaire multi-étapes : infos cité + photos.
    URL : /proprietaire/cites/creer/
    """
    template_name = 'home/proprietaire/creer_cite.html'

    def get(self, request):
        return render(request, self.template_name, {
            'cite_form':  CiteForm(),
            'photo_form': PhotoCityForm(),
        })

    def post(self, request):
        cite_form  = CiteForm(request.POST)
        photo_form = PhotoCityForm(request.POST, request.FILES)

        if cite_form.is_valid():
            cite = cite_form.save(commit=False)
            cite.proprietaire = request.user
            cite.save()

            # Photos (plusieurs fichiers possibles via getlist)
            for img in request.FILES.getlist('image'):
                photo = PhotoCity.objects.create(image=img)
                cite.photo_cite.add(photo)

            messages.success(
                request,
                f"Cité « {cite.nom} » créée avec succès ! "
                "Vous pouvez maintenant ajouter des chambres."
            )
            return redirect('ajouter_chambre', cite_pk=cite.pk)

        return render(request, self.template_name, {
            'cite_form':  cite_form,
            'photo_form': photo_form,
        })


# ─────────────────────────────────────────────
#  Ajouter une chambre à une cité
# ─────────────────────────────────────────────
class AjouterChambreView(ProprietaireRequiredMixin, View):
    """
    Formulaire : infos chambre + photos.
    URL : /proprietaire/cites/<cite_pk>/ajouter-chambre/
    """
    template_name = 'home/proprietaire/ajouter_chambre.html'

    def get_cite(self, request, cite_pk):
        return get_object_or_404(
            Cite,
            pk=cite_pk,
            proprietaire=request.user,
            is_deleted=False,
        )

    def get(self, request, cite_pk):
        cite = self.get_cite(request, cite_pk)
        return render(request, self.template_name, {
            'cite':         cite,
            'chambre_form': ChambreForm(),
            'photo_form':   PhotoChambreForm(),
        })

    def post(self, request, cite_pk):
        cite         = self.get_cite(request, cite_pk)
        chambre_form = ChambreForm(request.POST)
        photo_form   = PhotoChambreForm(request.POST, request.FILES)

        if chambre_form.is_valid():
            chambre = chambre_form.save(commit=False)
            chambre.cite = cite
            chambre.save()

            for img in request.FILES.getlist('image'):
                photo = PhotoChambre.objects.create(image=img)
                chambre.photo_chambre.add(photo)

            messages.success(
                request,
                f"Chambre « {chambre.titre} » ajoutée avec succès !"
            )

            # Continuer à ajouter ou retourner au tableau de bord
            if 'ajouter_autre' in request.POST:
                return redirect('ajouter_chambre', cite_pk=cite.pk)
            return redirect('mes_cites')

        return render(request, self.template_name, {
            'cite':         cite,
            'chambre_form': chambre_form,
            'photo_form':   photo_form,
        })