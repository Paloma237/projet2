
from typing import ClassVar
from django.db import models

from django.contrib.auth.models import AbstractUser
from django.urls import reverse
from django.contrib.auth.hashers import check_password
from django.utils import timezone
from django.utils.translation import gettext_lazy as _

from campusnest.global_data.enums import ROLE_CHOICES
from campusnest.core.models import BaseModel

from .managers import UserManager

class User(AbstractUser, BaseModel):
    """
    Custom user model with additional fields for CampusNest.
    """
    role = models.CharField(
        max_length=20,
        choices=ROLE_CHOICES.choices,
        default=ROLE_CHOICES.CLIENT,
        verbose_name="Rôle",
        help_text="Rôle de l'utilisateur dans l'application"
    )
    email = models.EmailField(unique=True)
    telephone = models.CharField(max_length=20, blank=True, null=True)
    first_name = models.CharField(max_length=200, blank=True, null=True)
    last_name = models.CharField(max_length=200, blank=True, null=True)
    photo_profil = models.ImageField(upload_to='profils/', blank=True, null=True)
    
    objects: ClassVar[UserManager] = UserManager()

    USERNAME_FIELD = 'email'
    REQUIRED_FIELDS = []

    def __str__(self):
        return f"{self.email} ({self.get_role_display()})"

    def est_client(self):
        return self.role == ROLE_CHOICES.CLIENT

    def est_proprietaire(self):
        return self.role == ROLE_CHOICES.PROPRIETAIRE
    
    def save(self, *args, **kwargs):
        # Les superusers sont toujours admin
        if self.is_superuser:
            self.role = 'admin'
            self.is_staff = True
        super().save(*args, **kwargs)
    
    @property
    def is_admin(self):
        """Propriété pour vérifier si l'utilisateur est admin"""
        return self.role == 'admin' or self.is_superuser
    
    def has_admin_access(self):
        """Vérifie l'accès à l'interface admin Django"""
        return self.is_superuser or self.role == 'admin'


class Client(BaseModel):
    utilisateur = models.OneToOneField(User, on_delete=models.CASCADE, related_name='profil_client')
    filiere = models.CharField(max_length=100, blank=True, null=True)
    niveau = models.CharField(max_length=20, blank=True, null=True)
    universite = models.CharField(max_length=150, default='IUT-FV Bandjoun')

    def __str__(self):
        return f"Étudiant : {self.User.email}"


class Proprietaire(BaseModel):
    utilisateur = models.OneToOneField(User, on_delete=models.CASCADE, related_name='profil_proprietaire')
    piece_identite = models.FileField(upload_to='pieces_identite/', blank=True, null=True)
    verifie = models.BooleanField(default=False)

    def __str__(self):
        return f"Propriétaire : {self.User.get_full_name()}"
    
    

class OTPVerification(BaseModel):
    """
    Enregistrement de vérification par mot de passe à usage unique (OTP).

    Stocke un code OTP haché pour une adresse e-mail et un objectif donnés (inscription/connexion/réinitialisation du mot de passe),
    suit les tentatives et la date d'expiration, et enregistre les métadonnées minimales de la requête à des fins d'audit.
    """

    class Purpose(models.TextChoices):
        SIGNUP_VERIFICATION = 'signup_verification', _("Vérification d'inscription")
        LOGIN_VERIFICATION = 'login_verification', _("Vérification de connexion")
        PASSWORD_RESET_VERIFICATION = 'password_reset_verification', _(
            "Vérification de réinitialisation du mot de passe"
        )

    user = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name="otp_verifications",
        help_text=_("Utilisateur associé à cet OTP (nullable jusqu'à confirmation d'identité)"),
    )
    email = models.EmailField(
        _("adresse e-mail"),
        db_index=True,
        help_text=_("Adresse e-mail pour laquelle l'OTP a été généré"),
    )
    code_hash = models.CharField(
        _("hachage du code OTP"),
        max_length=255,
        help_text=_("Code OTP haché"),
    )
    purpose = models.CharField(
        _("objectif de l'OTP"),
        max_length=50,
        choices=Purpose.choices,
        db_index=True,
        help_text=_("Objectif de cet OTP (inscription, connexion ou réinitialisation du mot de passe)"),
    )
    user_agent = models.TextField(
        _("agent utilisateur"),
        blank=True,
        help_text=_("Agent utilisateur depuis lequel l'OTP a été demandé (pour audit)"),
    )

    is_verified = models.BooleanField(
        _("est vérifié"),
        default=False,
        db_index=True,
        help_text=_("Indique si cet OTP a été vérifié avec succès"),
    )
    verified_at = models.DateTimeField(
        _("vérifié le"),
        null=True,
        blank=True,
        help_text=_("Horodatage de la vérification de l'OTP"),
    )
    attempts_count = models.IntegerField(
        _("nombre de tentatives"),
        default=0,
        help_text=_("Nombre de tentatives de vérification effectuées"),
    )
    max_attempts = models.IntegerField(
        _("nombre maximal de tentatives"),
        default=3,
        help_text=_("Nombre maximal de tentatives de vérification autorisées"),
    )
    expires_at = models.DateTimeField(
        _("expire le"),
        db_index=True,
        help_text=_("Horodatage d'expiration de l'OTP"),
    )
    ip_address = models.GenericIPAddressField(
        _("adresse IP"),
        null=True,
        blank=True,
        help_text=_("Adresse IP depuis laquelle l'OTP a été demandé (pour audit)"),
    )

    class Meta:
        verbose_name = _("Vérification OTP")
        verbose_name_plural = _("Vérifications OTP")
        indexes = [
            models.Index(fields=["email", "purpose", "is_verified", "expires_at"]),
            models.Index(fields=["created"]),
        ]
        ordering = ["-created"]

    def __str__(self) -> str:
        return f"{self.email} - {self.purpose}"

    def is_expired(self) -> bool:
        """Retourne True si cet OTP a expiré."""
        return timezone.now() > self.expires_at

    def is_valid_code(self, raw_code: str) -> bool:
        """Vérifie si le code fourni correspond au hachage stocké."""
        return check_password(raw_code, self.code_hash)

    def can_attempt(self) -> bool:
        """Retourne True si une nouvelle tentative de vérification est autorisée."""
        return self.attempts_count < self.max_attempts

    def increment_attempts(self) -> None:
        """Incrémente et persiste le compteur de tentatives."""
        self.attempts_count += 1
        self.save(update_fields=["attempts_count"])

    def mark_verified(self) -> None:
        """Marque cet OTP comme vérifié et enregistre l'horodatage."""
        self.is_verified = True
        self.verified_at = timezone.now()
        self.save(update_fields=["is_verified", "verified_at"])

    @classmethod
    def get_valid(cls, email: str, purpose: str) -> "OTPVerification | None":
        """Retourne l'OTP non expiré et non vérifié le plus récent pour un e-mail et un objectif donnés."""
        return cls.objects.filter(
            email__iexact=email,
            purpose=purpose,
            is_verified=False,
            expires_at__gt=timezone.now(),
        ).order_by("-created").first()

