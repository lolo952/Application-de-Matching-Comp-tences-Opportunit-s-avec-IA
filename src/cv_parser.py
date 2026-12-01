"""Analyse d'un CV collé en texte : compétences, ville et expérience (sans modèle IA)."""
import re

from skills_lexicon import extract, normalize

# ville du jeu d'offres -> écritures possibles dans un CV (sans accents, en minuscules)
CITIES = {
    "Casablanca": ["casablanca", "casa"],
    "Rabat": ["rabat"],
    "Tangier": ["tangier", "tanger"],
    "Marrakech": ["marrakech", "marrakesh"],
    "Agadir": ["agadir"],
    "Fes": ["fes", "fez"],
    "Oujda": ["oujda"],
    "Kenitra": ["kenitra"],
    "Tetouan": ["tetouan"],
    "Nador": ["nador"],
}


def detect_city(text):
    """Ville du jeu d'offres citée en premier dans le texte, ou None."""
    t = normalize(text)
    best = None
    for city, aliases in CITIES.items():
        for a in aliases:
            m = re.search(r"(?<![a-z0-9])" + re.escape(a) + r"(?![a-z0-9])", t)
            if m and (best is None or m.start() < best[0]):
                best = (m.start(), city)
    return best[1] if best else None


def analyze_cv(text):
    text = (text or "").strip()
    return {"skills": extract(text), "city": detect_city(text), "experience": text[:1500]}
