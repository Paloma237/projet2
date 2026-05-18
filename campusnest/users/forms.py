from allauth.account.forms import SignupForm
from allauth.socialaccount.forms import SignupForm as SocialSignupForm
from django.contrib.auth import forms as admin_forms
from django.forms import EmailField
from django.utils.translation import gettext_lazy as _

from django import forms
from campusnest.core.models import Cite, PhotoCity, Chambre, PhotoChambre


class CiteForm(forms.ModelForm):
    """Formulaire de création / édition d'une cité."""

    class Meta:
        model = Cite
        fields = ['nom', 'adresse', 'quartier', 'ville', 'description']
        widgets = {
            'nom': forms.TextInput(attrs={
                'class': 'input-field',
                'placeholder': 'Ex : Résidence Les Palmiers',
            }),
            'adresse': forms.Textarea(attrs={
                'class': 'input-field resize-none',
                'rows': 2,
                'placeholder': 'Adresse complète',
            }),
            'quartier': forms.TextInput(attrs={
                'class': 'input-field',
                'placeholder': 'Ex : Bafoussam Centre',
            }),
            'ville': forms.TextInput(attrs={
                'class': 'input-field',
                'placeholder': 'Ex : Bandjoun',
            }),
            'description': forms.Textarea(attrs={
                'class': 'input-field resize-none',
                'rows': 4,
                'placeholder': 'Décrivez votre cité (environnement, accès, services…)',
            }),
        }
        labels = {
            'nom': 'Nom de la cité',
            'adresse': 'Adresse',
            'quartier': 'Quartier',
            'ville': 'Ville',
            'description': 'Description',
        }


class PhotoCityForm(forms.ModelForm):
    """Formulaire d'upload d'une photo de cité."""

    class Meta:
        model = PhotoCity
        fields = ['image', 'principale']
        widgets = {
            'image': forms.ClearableFileInput(attrs={'class': 'input-field'}),
            'principale': forms.CheckboxInput(attrs={'class': 'accent-primary'}),
        }
        labels = {
            'image': 'Photo',
            'principale': 'Photo principale ?',
        }


class ChambreForm(forms.ModelForm):
    """Formulaire de création / édition d'une chambre."""

    class Meta:
        model = Chambre
        fields = [
            'titre', 'type_chambre', 'description',
            'prix_mensuel', 'superficie',
            'wifi', 'electricite', 'eau_courante', 'cuisine', 'salle_de_bain',
        ]
        widgets = {
            'titre': forms.TextInput(attrs={
                'class': 'input-field',
                'placeholder': 'Ex : Chambre 12 — Rez-de-chaussée',
            }),
            'type_chambre': forms.Select(attrs={'class': 'input-field'}),
            'description': forms.Textarea(attrs={
                'class': 'input-field resize-none',
                'rows': 3,
                'placeholder': 'Description de la chambre (optionnel)',
            }),
            'prix_mensuel': forms.NumberInput(attrs={
                'class': 'input-field',
                'placeholder': 'Ex : 25000',
            }),
            'superficie': forms.NumberInput(attrs={
                'class': 'input-field',
                'placeholder': 'Ex : 12',
            }),
            'wifi':         forms.CheckboxInput(attrs={'class': 'accent-primary'}),
            'electricite':  forms.CheckboxInput(attrs={'class': 'accent-primary'}),
            'eau_courante': forms.CheckboxInput(attrs={'class': 'accent-primary'}),
            'cuisine':      forms.CheckboxInput(attrs={'class': 'accent-primary'}),
            'salle_de_bain':forms.CheckboxInput(attrs={'class': 'accent-primary'}),
        }
        labels = {
            'titre':        'Titre / Numéro de chambre',
            'type_chambre': 'Type de chambre',
            'description':  'Description',
            'prix_mensuel': 'Prix mensuel (FCFA)',
            'superficie':   'Superficie (m²)',
            'wifi':         'Wi-Fi inclus',
            'electricite':  'Électricité',
            'eau_courante': 'Eau courante',
            'cuisine':      'Cuisine équipée',
            'salle_de_bain':'Salle de bain privée',
        }


class PhotoChambreForm(forms.ModelForm):
    """Formulaire d'upload d'une photo de chambre."""

    class Meta:
        model = PhotoChambre
        fields = ['image', 'principale']
        widgets = {
            'image': forms.ClearableFileInput(attrs={'class': 'input-field'}),
            'principale': forms.CheckboxInput(attrs={'class': 'accent-primary'}),
        }
        labels = {
            'image': 'Photo',
            'principale': 'Photo principale ?',
        }