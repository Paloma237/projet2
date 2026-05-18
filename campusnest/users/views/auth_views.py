import logging
import os
from django.conf import settings
from django.contrib import messages
from django.contrib.auth import login as auth_login
from django.core.signing import BadSignature, SignatureExpired, TimestampSigner
from django.http import JsonResponse
from django.shortcuts import redirect, render
from django.urls import reverse
from django.utils.translation import gettext_lazy as _
from django.views import View
from django.views.generic import TemplateView
from urllib.parse import urlparse
import requests as http_requests
from django.contrib.auth.mixins import LoginRequiredMixin
from django.core.files.base import ContentFile

from campusnest.users.forms.auth_forms import (
    CompleteSignupForm,
    LoginForm,
    LoginOTPForm,
    PasswordResetConfirmForm,
    PasswordResetOTPForm,
    PasswordResetRequestForm,
    RegisterForm,
    SignupOTPForm,
)
from campusnest.users.models import User
from campusnest.global_data.otp_utils import (
    OTPError,
    OTPRateLimitExceeded,
    OTPSessionError,
    OTPSessionExpired,
    clear_otp_session,
    create_otp,
    create_otp_session,
    validate_otp_session,
    verify_otp,
)

logger = logging.getLogger(__name__)

_RESET_SIGNER_SALT = "campusnest:password-reset-confirm"
_RESET_TOKEN_TTL = getattr(settings, "PASSWORD_RESET_TOKEN_TTL", 600)
_RESET_SESSION_KEY = "_pwd_reset_token"

def _otp_context(purpose: str, form, email: str, otp_just_sent: bool = False) -> dict:
    """
    Builds the common context for all renders to verify_otp.html.
    Centralizes the 5 required keys to prevent any omissions.
    """
    return {
        "form": form,
        "masked_email": _mask_email(email),
        "otp_just_sent": otp_just_sent,
        "purpose": purpose,
        "resend_url": reverse("auth:resend_otp"),
    }

def _get_client_ip(request) -> str:
    x_forwarded = request.META.get("HTTP_X_FORWARDED_FOR")
    if x_forwarded:
        return x_forwarded.split(",")[0].strip()
    return request.META.get("REMOTE_ADDR", "")


def _mask_email(email: str) -> str:
    if not email or "@" not in email:
        return email
    local, domain = email.split("@", 1)
    masked = local[0] + "***" + (local[-1] if len(local) > 2 else "")
    return f"{masked}@{domain}"

    

def get_post_login_redirect(user) -> str:
    """
    Determines the redirect URL based on project membership.
    """
    if not user or not user.is_authenticated:
        return reverse("account_login") 

    last_project = Project.objects.filter(
        members__user=user
    ).order_by('-created').first()

    if last_project:
        # You are redirected to the specific dashboard for this project.
        return reverse("dashboard:dashboard", kwargs={"slug": last_project.slug})
    
    # If you don't have a project, head to the welcome page.
    return reverse("dashboard:welcome_page")


class PostLoginHandlerView(LoginRequiredMixin, View):
    def get(self, request, *args, **kwargs):
        target_url = get_post_login_redirect(request.user)
        return redirect(target_url)

class RegisterView(View):
    """Step 1 — Enter email + password, create inactive account."""

    template_name = "campusnest/home/pages/auth/register.html"
    PURPOSE = "signup_verification"

    def get(self, request):
        if request.user.is_authenticated:
            return redirect(get_post_login_redirect(request.user))
        return render(request, self.template_name, {"form": RegisterForm()})

    def post(self, request):
        form = RegisterForm(request.POST)
        if not form.is_valid():
            return render(request, self.template_name, {"form": form})

        email = form.cleaned_data["email"]
        password = form.cleaned_data["password"]

        try:
            # Delete any previously inactive accounts associated with this email address.
            User.objects.filter(email__iexact=email, is_active=False).delete()

            user = User.objects.create_user(
                email=email,
                password=password,
                is_active=False,
            )
            otp = create_otp(
                email=email,
                purpose=self.PURPOSE,
                user=user,
                ip_address=_get_client_ip(request),
                user_agent=request.META.get("HTTP_USER_AGENT", ""),
            )
            messages.success(
                request,
                _("Un code de vérification a été envoyé à votre email.")
            )
        except Exception:
            logger.exception("Erreur création compte pour %s", email)
            messages.error(
                request,
                _("Impossible de créer votre compte pour le moment. Veuillez réessayer dans quelques instants.")
            )
            form.add_error(None, _("Erreur lors de l'envoi du code. Veuillez réessayer."))
            return render(request, self.template_name, {"form": form})
        
        create_otp_session(request, email, self.PURPOSE, str(otp.id))
        request.session["otp_just_sent"] = True
        return redirect(reverse("auth:signup_verify_otp"))


class SignupOTPVerifyView(View):
    template_name = "campusnest/home/pages/auth/verify_otp.html"
    PURPOSE = "signup_verification"

    def get(self, request):
        try:
            session_data = validate_otp_session(request, self.PURPOSE)
            email = session_data.get("email", "")
        except OTPSessionError:
            return redirect(reverse("auth:register"))

        #  purpose + resend_url 
        return render(request, self.template_name, _otp_context(
            purpose=self.PURPOSE,
            form=SignupOTPForm(),
            email=email,
            otp_just_sent=request.session.pop("otp_just_sent", False),
        ))

    def post(self, request):
        form = SignupOTPForm(request.POST)

        try:
            session_data = validate_otp_session(request, self.PURPOSE)
            email = session_data.get("email", "")
        except OTPSessionExpired:
            messages.error(
                request,
                _("Your session has expired. Please start the registration process again from the beginning.")
            )
            form.add_error(None, _("La session a expiré. Veuillez recommencer l'inscription."))
            return render(request, self.template_name, _otp_context(
                purpose=self.PURPOSE, form=form, email="",
            ))
        except OTPSessionError:
            return redirect(reverse("auth:register"))

        if not form.is_valid():
            return render(request, self.template_name, _otp_context(
                purpose=self.PURPOSE, form=form, email=email,
            ))

        try:
            otp = verify_otp(email, form.cleaned_data["code"], self.PURPOSE)
            user = otp.user
            user.is_active = True
            user.save(update_fields=["is_active"])
            clear_otp_session(request, self.PURPOSE)
            auth_login(request, user, backend="django.contrib.auth.backends.ModelBackend")
            return redirect(reverse("auth:signup_success"))

        except OTPError as e:
            messages.error(
                request,
                _("Code incorrect ou expiré. Vérifiez votre boîte mail et réessayez.")
            )
            form.add_error("code", str(e))

        return render(request, self.template_name, _otp_context(
            purpose=self.PURPOSE, form=form, email=email,
        ))


class SignupSuccessView(TemplateView):
    """Confirmation page after successful registration."""

    template_name = "campusnest/home/pages/auth/signup-success.html"

    def get(self, request, *args, **kwargs):
        if not request.user.is_authenticated:
            return redirect(reverse("auth:register"))
        return super().get(request, *args, **kwargs)

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["user"] = self.request.user
        return context


class LoginView(View):
    """Étape 1 — Saisie email + mot de passe."""

    template_name = "campusnest/home/pages/auth/login.html"
   
    PURPOSE = "login_verification"

    def get(self, request):
        if request.user.is_authenticated:
            return redirect(get_post_login_redirect(request.user))
        next_url = request.GET.get("next")
        if next_url:
            request.session["login_next_url"] = next_url
        return render(request, self.template_name, {"form": LoginForm()})

    def post(self, request):
        form = LoginForm(request.POST)
        if not form.is_valid():
            return render(request, self.template_name, {"form": form})

        email = form.cleaned_data["email"].lower().strip()
        password = form.cleaned_data["password"]

        try:
            user = User.objects.get(email__iexact=email)
        except User.DoesNotExist:
            form.add_error(None, _("Email ou mot de passe incorrect."))
            return render(request, self.template_name, {"form": form})

        if not user.check_password(password):
            form.add_error(None, _("Email ou mot de passe incorrect."))
            return render(request, self.template_name, {"form": form})

        if user.is_active:
            auth_login(request, user, backend="django.contrib.auth.backends.ModelBackend")
            next_url = request.session.pop("login_next_url", None)
            messages.success(request, _("Connexion réussie."))
            if next_url:
                return redirect(self._safe_redirect(request, next_url))
            return redirect(get_post_login_redirect(user))
        try:
            otp = create_otp(
                email=email,
                purpose="signup_verification",
                user=user,
                ip_address=_get_client_ip(request),
                user_agent=request.META.get("HTTP_USER_AGENT", ""),
            )
            create_otp_session(request, email, "signup_verification", str(otp.id))
            messages.warning(
                request,
                _("Votre compte n'est pas encore activé. Un code de vérification a été envoyé à %(email)s.") % {"email": email}
            )
            request.session["otp_just_sent"] = True
            return redirect(reverse("auth:signup_verify_otp"))
        except Exception:
            logger.exception("Erreur OTP compte inactif %s", email)
            messages.error(
                request,
                _("Impossible d'envoyer le code de vérification. Veuillez réessayer.")
            )
            # form.add_error(None, _("Erreur lors de l'envoi du code. Réessayez."))
            return render(request, self.template_name, {"form": form})

    @staticmethod
    def _safe_redirect(request, next_url=None) -> str:
        from django.utils.http import url_has_allowed_host_and_scheme
        if next_url and url_has_allowed_host_and_scheme(
            url=next_url,
            allowed_hosts={request.get_host()},
            require_https=request.is_secure(),
        ):
            return next_url
        return get_post_login_redirect(request.user)


class LoginOTPVerifyView(View):
    template_name = "campusnest/home/pages/auth/verify_otp.html"
    PURPOSE = "login_verification"

    def get(self, request):
        try:
            session_data = validate_otp_session(request, self.PURPOSE)
            email = session_data.get("email", "")
        except OTPSessionError:
            return redirect(reverse("auth:login"))

        # purpose + resend_url 
        return render(request, self.template_name, _otp_context(
            purpose=self.PURPOSE,
            form=LoginOTPForm(),
            email=email,
            otp_just_sent=request.session.pop("otp_just_sent", False),
        ))

    def post(self, request):
        form = LoginOTPForm(request.POST)

        try:
            session_data = validate_otp_session(request, self.PURPOSE)
            email = session_data.get("email", "")
        except OTPSessionExpired:
            messages.error(
                request,
                _("Votre session a expiré. Veuillez vous reconnecter pour recevoir un nouveau code.")
            )
            form.add_error(None, _("La session a expiré. Veuillez vous reconnecter."))
            return render(request, self.template_name, _otp_context(
                purpose=self.PURPOSE, form=form, email="",
            ))
        except OTPSessionError:
            return redirect(reverse("auth:login"))

        if not form.is_valid():
            return render(request, self.template_name, _otp_context(
                purpose=self.PURPOSE, form=form, email=email,
            ))

        try:
            otp = verify_otp(email, form.cleaned_data["code"], self.PURPOSE)
            user = otp.user
            clear_otp_session(request, self.PURPOSE)
            auth_login(request, user, backend="django.contrib.auth.backends.ModelBackend")
            next_url = request.session.pop("login_next_url", None)
            messages.success(request, _("Bienvenue ! Vous êtes maintenant connecté."))
            return redirect(LoginView._safe_redirect(request, next_url))

        except OTPError as e:
            messages.error(
                request,
                _("Code incorrect ou expiré. Vérifiez votre boîte mail et réessayez.")
            )
        return render(request, self.template_name, _otp_context(
            purpose=self.PURPOSE, form=form, email=email,
        ))


class PasswordResetRequestView(View):
    """
    Step 1 — Enter the email address.
    Intentionally neutral response to avoid listing addresses.
    """

    template_name = "campusnest/home/pages/auth/password_reset.html"
    PURPOSE = "password_reset_verification"

    def get(self, request):
        if request.user.is_authenticated:
            return redirect(get_post_login_redirect(request.user))
        return render(request, self.template_name, {"form": PasswordResetRequestForm()})

    def post(self, request):
        form = PasswordResetRequestForm(request.POST)
        if not form.is_valid():
            return render(request, self.template_name, {"form": form})

        email = form.cleaned_data["email"]

        messages.info(
            request,
            _("Un code de réinitialisation a été envoyé.")
        )

        try:
            user = User.objects.get(email__iexact=email)
        except User.DoesNotExist:
            return redirect(reverse("auth:password_reset_verify_otp"))

        try:
            otp = create_otp(
                email=email,
                purpose=self.PURPOSE,
                user=user,
                ip_address=_get_client_ip(request),
                user_agent=request.META.get("HTTP_USER_AGENT", ""),
            )
            create_otp_session(request, email, self.PURPOSE, str(otp.id))
            request.session["otp_just_sent"] = True

        except OTPRateLimitExceeded:
            messages.warning(
                request,
                _("Trop de demandes. Veuillez patienter quelques minutes avant de réessayer.")
            )
            # form.add_error(None, _("Trop de demandes. Veuillez patienter avant de réessayer."))
            return render(request, self.template_name, {"form": form})
        except Exception:
            logger.exception("Erreur OTP reset pour %s", email)
            messages.error(
                request,
                _("Impossible d'envoyer le code pour le moment. Veuillez réessayer.")
            )
            # form.add_error(None, _("Erreur lors de l'envoi du code. Veuillez réessayer."))
            return render(request, self.template_name, {"form": form})
        return redirect(reverse("auth:password_reset_verify_otp"))


class PasswordResetOTPVerifyView(View):
    template_name = "campusnest/home/pages/auth/verify_otp.html"
    PURPOSE = "password_reset_verification"

    def get(self, request):
        try:
            session_data = validate_otp_session(request, self.PURPOSE)
            email = session_data.get("email", "")
        except OTPSessionError:
            return redirect(reverse("auth:password_reset_request"))

        #  purpose + resend_url présents
        return render(request, self.template_name, _otp_context(
            purpose=self.PURPOSE,
            form=PasswordResetOTPForm(),
            email=email,
            otp_just_sent=request.session.pop("otp_just_sent", False),
        ))

    def post(self, request):
        form = PasswordResetOTPForm(request.POST)

        try:
            session_data = validate_otp_session(request, self.PURPOSE)
            email = session_data.get("email", "")
        except OTPSessionExpired:
            form.add_error(None, _("La session a expiré. Veuillez recommencer."))
            return render(request, self.template_name, _otp_context(
                purpose=self.PURPOSE, form=form, email="",
            ))
        except OTPSessionError:
            return redirect(reverse("auth:password_reset_request"))

        if not form.is_valid():
            return render(request, self.template_name, _otp_context(
                purpose=self.PURPOSE, form=form, email=email,
            ))

        try:
            otp = verify_otp(email, form.cleaned_data["code"], self.PURPOSE)
            clear_otp_session(request, self.PURPOSE)
            signer = TimestampSigner(salt=_RESET_SIGNER_SALT)
            request.session[_RESET_SESSION_KEY] = signer.sign(str(otp.user_id))
            request.session.set_expiry(_RESET_TOKEN_TTL)
            return redirect(reverse("auth:password_reset_confirm"))

        except OTPError as e:
            form.add_error("code", str(e))

        return render(request, self.template_name, _otp_context(
            purpose=self.PURPOSE, form=form, email=email,
        ))


class PasswordResetConfirmView(View):
    """
    Step 3 — Enter the new password.
    Protected by the signed token issued in step 2.
    """

    template_name = "campusnest/home/pages/auth/password_reset_confirm.html"

    def get(self, request):
        if self._resolve_user(request) is None:
            return redirect(reverse("auth:password_reset_request"))
        return render(request, self.template_name, {"form": PasswordResetConfirmForm()})

    def post(self, request):
        user = self._resolve_user(request)
        if user is None:
            return redirect(reverse("auth:password_reset_request"))

        form = PasswordResetConfirmForm(request.POST)
        if not form.is_valid():
            return render(request, self.template_name, {"form": form})

        user.set_password(form.cleaned_data["new_password"])
        user.save(update_fields=["password"])
        request.session.pop(_RESET_SESSION_KEY, None)

        messages.success(
            request,
            _("Votre mot de passe a été modifié. Vous pouvez maintenant vous connecter."),
        )
        return redirect(reverse("auth:login"))

    @staticmethod
    def _resolve_user(request) -> "User | None":
        """Validates the signed token and returns the user or None."""
        signed_token = request.session.get(_RESET_SESSION_KEY)
        if not signed_token:
            return None
        try:
            signer = TimestampSigner(salt=_RESET_SIGNER_SALT)
            user_id = signer.unsign(signed_token, max_age=_RESET_TOKEN_TTL)
            return User.objects.get(pk=user_id)
        except (BadSignature, SignatureExpired, User.DoesNotExist):
            request.session.pop(_RESET_SESSION_KEY, None)
            return None


class ResendOTPView(View):
    """
    Returns a new OTP code via AJAX.
    Works for all three purposes: signup / login / password_reset.
    """

    ALLOWED_PURPOSES = {
        "signup_verification",
        "login_verification",
        "password_reset_verification",
    }

    def post(self, request):
        purpose = request.POST.get("purpose", "")

        if purpose not in self.ALLOWED_PURPOSES:
            return JsonResponse(
                {"success": False, "error": str(_("Purpose invalide."))},
                status=400,
            )

        try:
            session_data = validate_otp_session(request, purpose)
            email = session_data.get("email", "")
        except OTPSessionError:
            return JsonResponse(
                {"success": False, "error": str(_("Session invalide. Veuillez recommencer."))},
                status=400,
            )

        try:
            user = User.objects.filter(email__iexact=email).first()
            otp = create_otp(
                email=email,
                purpose=purpose,
                user=user,
                ip_address=_get_client_ip(request),
                user_agent=request.META.get("HTTP_USER_AGENT", ""),
            )
            create_otp_session(request, email, purpose, str(otp.id))
            return JsonResponse({"success": True, "message": str(_("Code renvoyé avec succès."))})

        except OTPRateLimitExceeded:
            return JsonResponse(
                {"success": False, "error": str(_("Trop de tentatives. Attendez avant de réessayer."))},
                status=429,
            )
        except Exception:
            logger.exception("Erreur renvoi OTP pour %s", email)
            return JsonResponse(
                {"success": False, "error": str(_("Erreur lors du renvoi. Réessayez."))},
                status=500,
            )


class LogoutView(View):
    def post(self, request):
        from django.contrib.auth import logout
        logout(request)
        messages.info(request, _("Vous avez été déconnecté."))
        return redirect(reverse("auth:login"))
    

class CompleteSignupView(LoginRequiredMixin, View):
    """
    Profile configuration after registration.
    Accessible after:
    - Email registration (empty fields)
    - Google registration (fields pre-filled from the session)
    The `social_signup_data` session is cleared after the POST request.
    """

    template_name = "campusnest/home/pages/auth/complete-signup.html"
    login_url = "account_login"

    def get(self, request):
        user = request.user
        social_data = request.session.get("social_signup_data", {})

        initial = {
            "first_name": user.first_name or social_data.get("first_name", ""),
            "last_name":  user.last_name  or social_data.get("last_name", ""),
            "city_of_residence": user.city_of_residence or "",
        }
        if user.country_of_residence:
            initial["country_of_residence"] = user.country_of_residence

        social_picture_url = (
            social_data.get("picture_url", "")
            if not user.profile_picture
            else user.get_profile_picture_url() or ""
        )

        context = {
            "form":               CompleteSignupForm(initial=initial),
            "social_picture_url": social_picture_url,
            "is_social_signup":   social_data.get("is_social_signup", False),
        }
        return render(request, self.template_name, context)

    def post(self, request):
        form = CompleteSignupForm(request.POST, request.FILES)
        social_data = request.session.get("social_signup_data", {})

        if not form.is_valid():
            messages.error(
                request,
                _("Certains champs contiennent des erreurs. Veuillez les corriger.")
            )
            return render(request, self.template_name, {
                "form":               form,
                "social_picture_url": social_data.get("picture_url", ""),
                "is_social_signup":   social_data.get("is_social_signup", False),
            })

        user = request.user

        user.first_name          = form.cleaned_data.get("first_name", "")
        user.last_name           = form.cleaned_data.get("last_name", "")
        user.country_of_residence = form.cleaned_data.get("country_of_residence")
        user.city_of_residence   = form.cleaned_data.get("city_of_residence", "")

        if form.cleaned_data.get("profile_picture"):
            user.profile_picture = form.cleaned_data["profile_picture"]
        elif social_data.get("picture_url") and not user.profile_picture:
            self._download_google_picture(user, social_data["picture_url"])

        user.save()

        request.session.pop("social_signup_data", None)

        messages.success(
            request,
            _("Votre profil a été enregistré avec succès. Bienvenue sur BTP Sentinel !")
        )
        return redirect(get_post_login_redirect(user))

    # Helpers
    @staticmethod
    def _profile_is_complete(user) -> bool:
        """
        The full profile is considered if the country of residence is specified.
        Adjust this requirement according to your business needs.
        """
        return bool(user.country_of_residence)

    @staticmethod
    def _download_google_picture(user, url: str) -> None:
        """
        Download the Google photo and save it to profile_picture.
        Silent on failure — does not block form submission.
        """
        try:
            response = http_requests.get(url, timeout=5)
            response.raise_for_status()

            ext      = os.path.splitext(urlparse(url).path)[1] or ".jpg"
            filename = f"google_profile_{user.pk}{ext}"

            user.profile_picture.save(
                filename,
                ContentFile(response.content),
                save=False, 
            )

        except Exception as e:
            logger.warning(f"Google Photo not downloadable for {user.email}: {e}")


