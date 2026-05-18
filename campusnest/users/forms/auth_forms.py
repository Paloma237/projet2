from django import forms
from django.contrib.auth.password_validation import validate_password
from django.utils.translation import gettext_lazy as _

from campusnest.users.models import User

class RegisterForm(forms.Form):
    """Formulaire d'inscription initiale."""

    email = forms.EmailField(
        label=_("Email"),
        widget=forms.EmailInput(attrs={
            "id": "email",
            "autocomplete": "email",
            "placeholder": "Entrez votre adresse mail",
            "class": "custom-input",
        }),
    )
    password = forms.CharField(
        label=_("Mot de passe"),
        widget=forms.PasswordInput(attrs={
            "id": "user-password",
            "autocomplete": "new-password",
            "class": "custom-input",
            "placeholder": "mot de passe",
        }),
    )
    password_confirm = forms.CharField(
        label=_("Confirmer le mot de passe"),
        widget=forms.PasswordInput(attrs={
            "id": "confirm-password",
            "autocomplete": "new-password",
            "class": "custom-input",
            "placeholder":"Confirmez votre mot de passe",
        }),
    )

    def clean_email(self):
        email = self.cleaned_data.get("email", "").lower().strip()
        if User.objects.filter(email__iexact=email, is_active=True).exists():
            raise forms.ValidationError(_("Cette adresse email est déjà utilisée."))
        return email

    def clean(self):
        cleaned = super().clean()
        p1 = cleaned.get("password")
        p2 = cleaned.get("password_confirm")
        if p1 and p2 and p1 != p2:
            self.add_error("password_confirm", _("Les mots de passe ne correspondent pas."))
        if p1:
            try:
                validate_password(p1)
            except forms.ValidationError as e:
                self.add_error("password", e)
        return cleaned


class SignupOTPForm(forms.Form):
    """
    Saisie du code OTP — Purpose: signup_verification.
    Utilisé par SignupOTPVerifyView.
    """

    code = forms.CharField(
        label=_("Code de vérification"),
        max_length=6,
        widget=forms.TextInput(attrs={
            "id": "otp-code",
            "class": "custom-input",
            "placeholder": "000000",
            "autocomplete": "one-time-code",
            "inputmode": "numeric",
        }),
    )

    def clean_code(self):
        code = self.cleaned_data.get("code", "").strip()
        if not code.isdigit() or len(code) != 6:
            raise forms.ValidationError(_("Le code doit contenir exactement 6 chiffres."))
        return code


class LoginForm(forms.Form):
    """Formulaire de connexion email + mot de passe."""

    email = forms.EmailField(
        label=_("Email"),
        widget=forms.EmailInput(attrs={
            "id": "email",
            "autocomplete": "email",
            "class": "custom-input",
            "placeholder": "Entrez votre adresse mail",
        }),
    )
    password = forms.CharField(
        label=_("Mot de passe"),
        widget=forms.PasswordInput(attrs={
            "id": "user-password",
            "autocomplete": "current-password",
            "class": "custom-input",
            "placeholder":"mot de passe"
        }),
    )


class LoginOTPForm(forms.Form):
    """
    Saisie du code OTP — Purpose: login_verification.
    Utilisé par LoginOTPVerifyView.
    """

    code = forms.CharField(
        label=_("Code de vérification"),
        max_length=6,
        widget=forms.TextInput(attrs={
            "id": "otp-code",
            "class": "custom-input",
            "placeholder": "000000",
            "autocomplete": "one-time-code",
            "inputmode": "numeric",
        }),
    )

    def clean_code(self):
        code = self.cleaned_data.get("code", "").strip()
        if not code.isdigit() or len(code) != 6:
            raise forms.ValidationError(_("Le code doit contenir exactement 6 chiffres."))
        return code
    

class PasswordResetRequestForm(forms.Form):
    """Formulaire de demande de réinitialisation — saisie de l'email."""

    email = forms.EmailField(
        label=_("Email"),
        widget=forms.EmailInput(attrs={
            "id": "email",
            "autocomplete": "email",
            "class": "custom-input",
            "placeholder": "votre adresse mail",
        }),
    )

    def clean_email(self):
        # Intentionnellement sans vérification d'existence :
        # la view gère la réponse neutre (anti user-enumeration)
        return self.cleaned_data.get("email", "").lower().strip()


class PasswordResetOTPForm(forms.Form):
    """
    Saisie du code OTP — Purpose: password_reset_verification.
    Utilisé par PasswordResetOTPVerifyView.
    """

    code = forms.CharField(
        label=_("Code de vérification"),
        max_length=6,
        widget=forms.TextInput(attrs={
            "id": "otp-code",
            "class": "custom-input",
            "placeholder": "000000",
            "autocomplete": "one-time-code",
            "inputmode": "numeric",
        }),
    )

    def clean_code(self):
        code = self.cleaned_data.get("code", "").strip()
        if not code.isdigit() or len(code) != 6:
            raise forms.ValidationError(_("Le code doit contenir exactement 6 chiffres."))
        return code


class PasswordResetConfirmForm(forms.Form):
    """Formulaire de saisie du nouveau mot de passe après vérification OTP."""

    new_password = forms.CharField(
        label=_("Nouveau mot de passe"),
        widget=forms.PasswordInput(attrs={
            "id": "user-password",
            "autocomplete": "new-password",
            "class": "custom-input",
            "placeholder": "Mot de passe",
        }),
    )
    new_password_confirm = forms.CharField(
        label=_("Confirmer le nouveau mot de passe"),
        widget=forms.PasswordInput(attrs={
            "id": "confirm-password",
            "autocomplete": "new-password",
            "class": "custom-input",
            "placeholder": "Confirmez votre mot de passe",
        }),
    )

    def clean(self):
        cleaned = super().clean()
        p1 = cleaned.get("new_password")
        p2 = cleaned.get("new_password_confirm")
        if p1 and p2 and p1 != p2:
            self.add_error(
                "new_password_confirm",
                _("Les mots de passe ne correspondent pas."),
            )
        if p1:
            try:
                validate_password(p1)
            except forms.ValidationError as e:
                self.add_error("new_password", e)
        return cleaned
    

class CompleteSignupForm(forms.Form):

    first_name = forms.CharField(
        label=_("Prénom"),
        max_length=150,
        required=False,
        widget=forms.TextInput(attrs={
            "id":          "first-name",
            "placeholder": "Votre prénom",
            "class":       "custom-input w-full",
        }),
    )

    last_name = forms.CharField(
        label="Nom",
        max_length=150,
        required=False,
        widget=forms.TextInput(attrs={
            "id":          "last-name",
            "placeholder": "Votre nom",
            "class":       "custom-input w-full",
        }),
    )


    city_of_residence = forms.CharField(
        label="Ville de résidence",
        max_length=255,
        required=False,
        widget=forms.TextInput(attrs={
            "id":          "city",
            "placeholder": "Entrez votre ville",
            "class":       "custom-input w-full",
        }),
    )

    profile_picture = forms.ImageField(
        required=False,
        widget=forms.FileInput(attrs={
            "id":     "profile-image-input",
            "accept": "image/*",
            "class":  "absolute inset-0 opacity-0",
        }),
    )
