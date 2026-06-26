"""Shared domain constants for Hope Bridge."""

from django.db import models


# Staff roles on the platform
# Staff roles on the platform
class UserRole(models.TextChoices):
    TEACHER = "teacher", "Teacher"
    COUNSELOR = "counselor", "Counselor"
    PLATFORM_ADMIN = "platform_admin", "Platform Admin"


# Governorates with historically high school dropout risk (interior / western Tunisia)
HIGH_RISK_GOVERNORATES = [
    ("kasserine", "Kasserine"),
    ("kairouan", "Kairouan"),
    ("mahdia", "Mahdia"),
    ("jendouba", "Jendouba"),
    ("beja", "Béja"),
    ("siliana", "Siliana"),
    ("le_kef", "Le Kef"),
    ("sidi_bouzid", "Sidi Bouzid"),
    ("gafsa", "Gafsa"),
]


# All Tunisian regions (codes used in the database)
# All Tunisian regions (codes used in the database)
class Governorate(models.TextChoices):
    KASSERINE = "kasserine", "Kasserine"
    KAIROUAN = "kairouan", "Kairouan"
    MAHDIA = "mahdia", "Mahdia"
    JENDOUBA = "jendouba", "Jendouba"
    BEJA = "beja", "Béja"
    SILIANA = "siliana", "Siliana"
    LE_KEF = "le_kef", "Le Kef"
    SIDI_BOUZID = "sidi_bouzid", "Sidi Bouzid"
    GAFSA = "gafsa", "Gafsa"
    # Other regions (for completeness / future cases)
    TUNIS = "tunis", "Tunis"
    ARIANA = "ariana", "Ariana"
    BEN_AROUS = "ben_arous", "Ben Arous"
    MANOUBA = "manouba", "Manouba"
    BIZERTE = "bizerte", "Bizerte"
    NABEUL = "nabeul", "Nabeul"
    ZAGHOUAN = "zaghouan", "Zaghouan"
    SOUSSE = "sousse", "Sousse"
    MONASTIR = "monastir", "Monastir"
    SFAX = "sfax", "Sfax"
    MEDENINE = "medenine", "Médenine"
    TATAOUINE = "tataouine", "Tataouine"
    GABES = "gabes", "Gabès"
    TOZEUR = "tozeur", "Tozeur"
    KEBILI = "kebili", "Kébili"
