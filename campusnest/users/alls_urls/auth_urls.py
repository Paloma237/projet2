from django.urls import path
from campusnest.users.views.auth_views import (
    LoginOTPVerifyView,
    LoginView,
    LogoutView,
    PasswordResetConfirmView,
    PasswordResetOTPVerifyView,
    PasswordResetRequestView,
    RegisterView,
    ResendOTPView,
    SignupOTPVerifyView,
    SignupSuccessView,
    CompleteSignupView,
)

app_name = "auth"

urlpatterns = [
  
    path("s'inscrire/", RegisterView.as_view(), name="register"),
    path("verifier-inscription/", SignupOTPVerifyView.as_view(), name="signup_verify_otp"),
    path("inscription-validee/", SignupSuccessView.as_view(), name="signup_success"),
    path("se-connecter/", LoginView.as_view(), name="login"),
    path("verifier-connexion/", LoginOTPVerifyView.as_view(), name="login_verify_otp"),
    path("se-déconnecter/", LogoutView.as_view(), name="logout"),
    path("mot-de-passe-oublié/", PasswordResetRequestView.as_view(), name="password_reset_request"),
    path("verifier-mot-de-passe/", PasswordResetOTPVerifyView.as_view(), name="password_reset_verify_otp"),
    path("confirmer-mot-de-passe/", PasswordResetConfirmView.as_view(), name="password_reset_confirm"),
    path("renvoyer-code-verification/", ResendOTPView.as_view(), name="resend_otp"),
    path("complete-inscription/", CompleteSignupView.as_view(), name="complete_signup"),

]