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


# ---------- Analyse structurée : expérience, études, langues ----------
YEARS = re.compile(r"(\d{1,2})\s*\+?\s*(?:ans|an|annees|annee|years|year|yrs)\b")
EDUCATION = [  # du niveau le plus haut au plus bas (texte normalisé : minuscules, sans accents)
    ("Doctorat", ["doctorat", "phd", "bac+8", "bac +8"]),
    ("Master / Bac+5", ["mastere", "master en", "master of", "master's", "masters degree", "master 1", "master 2", "bac+5", "bac +5"]),
    ("Ingénieur", ["ingenieur d'etat", "cycle ingenieur", "diplome d'ingenieur", "ecole d'ingenieur", "engineering degree"]),
    ("Licence / Bac+3", ["licence", "bachelor", "bac+3", "bac +3"]),
    ("Bac+2 (DUT, BTS)", ["dut", "bts", "deug", "bac+2", "bac +2"]),
    ("Baccalauréat", ["baccalaureat"]),
]
LANGUAGES = {
    "Français": ["francais", "french"], "Anglais": ["anglais", "english"], "Arabe": ["arabe", "arabic"],
    "Espagnol": ["espagnol", "spanish"], "Allemand": ["allemand", "german"],
}


def _has(t, word):
    return re.search(r"(?<![a-z0-9])" + re.escape(word) + r"(?![a-z0-9])", t) is not None


def detect_years(text):
    """Années d'expérience annoncées (« 5 ans d'expérience »), ou None. Un âge (« 25 ans ») n'est pas pris."""
    t = normalize(text)
    found = []
    for m in YEARS.finditer(t):
        n = int(m.group(1))
        near = t[max(0, m.start() - 40): m.end() + 40]
        if 1 <= n <= 40 and ("experience" in near or "exp." in near):
            found.append(n)
    return max(found) if found else None


def detect_education(text):
    """Niveaux d'études cités, du plus haut au plus bas."""
    t = normalize(text)
    return [label for label, words in EDUCATION if any(_has(t, w) for w in words)]


def detect_languages(text):
    t = normalize(text)
    return [label for label, words in LANGUAGES.items() if any(_has(t, w) for w in words)]


def structure_cv(text):
    """Données extraites d'un CV : années d'expérience, études, langues, et complétude (champs trouvés sur 5)."""
    text = (text or "").strip()
    years, education, languages = detect_years(text), detect_education(text), detect_languages(text)
    trouves = [bool(extract(text)), detect_city(text) is not None, years is not None, bool(education), bool(languages)]
    return {"years_experience": years, "education": education, "languages": languages,
            "completeness": round(100 * sum(trouves) / len(trouves))}
