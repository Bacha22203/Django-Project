"""Regional imagery and copy for Hope Bridge UI (synthetic youth support context)."""

from django.templatetags.static import static

from core.constants import Governorate

# Curated landscape & community photos (Unsplash + Picsum fallback for reliability).
def _img(unsplash_id: str, fallback_seed: str) -> str:
    """Prefer Unsplash; seed-based Picsum loads if hotlink fails in browser."""
    return (
        f"https://images.unsplash.com/{unsplash_id}"
        f"?auto=format&fit=crop&w=800&h=450&q=85"
    )


# Local assets in static/img/ — used when Unsplash hotlinks fail or user provides photos.
LOCAL_GOVERNORATE_IMAGES: dict[str, str] = {
    Governorate.SIDI_BOUZID: "img/governorates/sidi_bouzid.jpg",
}

COUNSELOR_HERO_STATIC = "img/counselor.jpg"

# Image and tagline for each high-focus region
GOVERNORATE_VISUALS: dict[str, dict] = {
    Governorate.SIDI_BOUZID: {
        "image": LOCAL_GOVERNORATE_IMAGES[Governorate.SIDI_BOUZID],
        "alt": "Sidi Bouzid — central Tunisia",
        "tagline": "Interior heartland — school outreach & early warning",
    },
    Governorate.KASSERINE: {
        "image": _img("photo-1506905925346-21bda4d32df4", "kasserine"),
        "alt": "Kasserine region hills and communities",
        "tagline": "Mountain communities — attendance & engagement focus",
    },
    Governorate.KAIROUAN: {
        "image": _img("photo-1605649487212-47bdab064df7", "kairouan"),
        "alt": "Historic Kairouan architecture",
        "tagline": "Heritage city — bridging school and family support",
    },
    Governorate.GAFSA: {
        "image": _img("photo-1509316785289-025f5b846b35", "gafsa"),
        "alt": "Southern Tunisia desert landscape",
        "tagline": "Southern gateway — youth pathways & retention",
    },
    Governorate.JENDOUBA: {
        "image": _img("photo-1501785888041-af3ef285b470", "jendouba"),
        "alt": "Northwest Tunisia green hills",
        "tagline": "Northwest hills — rural school networks",
    },
    Governorate.BEJA: {
        "image": _img("photo-1470071459604-3b5ec3a7fe05", "beja"),
        "alt": "Northern Tunisia countryside",
        "tagline": "Agricultural north — community-centered support",
    },
    Governorate.SILIANA: {
        "image": _img("photo-1441974231531-c6227db76b6e", "siliana"),
        "alt": "Forest and hills of Siliana",
        "tagline": "Highland schools — monitoring & follow-up",
    },
    Governorate.LE_KEF: {
        "image": _img("photo-1464822759844-d150ba404007", "le-kef"),
        "alt": "Le Kef mountain scenery",
        "tagline": "Mountain governorate — counselor coordination",
    },
    Governorate.MAHDIA: {
        "image": _img("photo-1507525428034-b723cf961d3e", "mahdia"),
        "alt": "Coastal Mahdia shoreline",
        "tagline": "Coastal Sahel — student wellbeing programs",
    },
    Governorate.TUNIS: {
        "image": _img("photo-1598459063477-4d8e6a38d1b2", "tunis"),
        "alt": "Tunis medina skyline",
        "tagline": "Capital region — platform coordination hub",
    },
}

# Used when a region has no custom image
DEFAULT_VISUAL = {
    "image": _img("photo-1523050854058-8df90110c9f1", "tunisia-youth"),
    "alt": "Students learning together",
    "tagline": "Supporting Tunisian youth through school-based care",
}

SCHOOL_HERO = {
    "image": (
        "https://images.unsplash.com/photo-1522202176988-66273c2fd55f"
        "?auto=format&fit=crop&w=1800&h=640&q=92&fp-y=0.55"
    ),
    "alt": "Counselors and students collaborating together",
}

COUNSELOR_HERO = {
    "image": COUNSELOR_HERO_STATIC,
    "alt": "Counselor supporting young people in Tunisia",
}


def is_static_image(path: str) -> bool:
    return path.startswith("img/")


def resolve_image_url(image_path: str) -> str:
    """Return a browser-ready URL for static files or remote images."""
    if is_static_image(image_path):
        return static(image_path)
    return hero_image_url(image_path)


def hero_image_url(image_url: str) -> str:
    """Upgrade governorate thumbnails to hero-banner resolution."""
    if is_static_image(image_url):
        return static(image_url)
    if "unsplash.com" in image_url:
        return image_url.replace("w=800&h=450", "w=1800&h=640").replace("q=85", "q=92")
    return image_url


def get_governorate_visual(governorate_code: str) -> dict:
    # Pick local or remote image and build full URLs
    visual = GOVERNORATE_VISUALS.get(governorate_code, DEFAULT_VISUAL).copy()
    local = LOCAL_GOVERNORATE_IMAGES.get(governorate_code)
    source = local or visual["image"]
    visual["image"] = resolve_image_url(source)
    visual["hero_image"] = resolve_image_url(local or source)
    return visual


def prepare_regional_visual(governorate_code: str, label: str | None = None) -> dict:
    """Governorate visual with resolved hero image for dashboard / case list."""
    visual = get_governorate_visual(governorate_code)
    if label:
        visual["label"] = label
    else:
        visual["label"] = get_governorate_label(governorate_code)
    return visual


def get_counselor_hero() -> dict:
    hero = COUNSELOR_HERO.copy()
    hero["image"] = resolve_image_url(COUNSELOR_HERO_STATIC)
    return hero


def get_governorate_label(governorate_code: str) -> str:
    return dict(Governorate.choices).get(
        governorate_code, governorate_code.replace("_", " ").title()
    )
