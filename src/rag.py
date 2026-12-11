"""RAG : répond à une question du candidat en s'appuyant sur les offres retrouvées.

1. Récupération : les offres les plus proches de la question (et du CV s'il est fourni).
2. Réponse : par défaut, un texte construit à partir des champs des offres (sans modèle de
   langage). Si la variable d'environnement LLM_URL est définie (serveur compatible OpenAI,
   par exemple Ollama), un modèle de langage rédige la réponse à partir de ces mêmes offres.
Les sources (offres utilisées) sont toujours renvoyées avec la réponse.
"""
import json
import os
import urllib.request

from skills_lexicon import normalize

INTENTS = [  # (intention, mots clés sans accents)
    ("manque", ["manque", "competence", "apprendre", "acquerir", "ameliorer", "missing"]),
    ("missions", ["mission", "responsabilit", "tache", "faire", "role", "quotidien"]),
    ("experience", ["experience", "annee", "junior", "senior", "debutant"]),
    ("salaire", ["salaire", "paye", "remuneration", "gagne"]),
    ("diplome", ["diplome", "formation", "qualification", "etude"]),
    ("pourquoi", ["pourquoi", "propose", "correspond", "recommande"]),
]


SALUTATIONS = {"bonjour", "bonsoir", "salut", "salam", "coucou", "hello", "hi", "hey", "merci", "slt", "cc"}


def detect_intent(question):
    q = normalize(question)
    mots = [m for m in "".join(c if c.isalnum() else " " for c in q).split() if m]
    if mots and all(m in SALUTATIONS for m in mots):
        return "salutation"
    for nom, mots in INTENTS:
        if any(m in q for m in mots):
            return nom
    return "resume"


def _get(job, champ):
    v = job.get(champ, "")
    return "" if v is None or v != v else str(v)  # v != v : NaN


def _titre(j):
    return f"{j['title']} ({j['city']}, {j['work_type']})"


def _court(texte, n=160):
    """Coupe un texte à la fin d'un mot (et ajoute « … ») pour ne pas couper au milieu d'un mot."""
    texte = " ".join(str(texte).split())
    if len(texte) <= n:
        return texte
    return texte[:n].rsplit(" ", 1)[0].rstrip(",;:.") + "…"


MESSAGE_ACCUEIL = ("Bonjour ! Je réponds aux questions sur les offres d'emploi. Par exemple : "
                   "« Quelles compétences me manquent ? », « Quelles sont les missions ? », "
                   "« Quelle expérience est demandée ? » ou « Quel diplôme faut-il ? ».")


def build_answer(question, jobs, cv_skills=()):
    """Réponse sans modèle de langage, à partir des offres retrouvées (liste de dicts)."""
    if detect_intent(question) == "salutation":
        return MESSAGE_ACCUEIL
    if not jobs:
        return "Je n'ai trouvé aucune offre liée à votre question. Essayez avec d'autres mots ou une autre ville."
    intent = detect_intent(question)
    have = {normalize(s) for s in cv_skills}
    best = jobs[0]
    if intent == "manque":
        manque = {}
        for j in jobs:
            for s in j.get("skills_list", []):
                if normalize(s) not in have:
                    manque[s] = manque.get(s, 0) + 1
        if not manque:
            return "Votre CV couvre déjà les compétences citées dans les offres les plus proches."
        top = sorted(manque.items(), key=lambda kv: (-kv[1], kv[0]))[:6]
        liste = ", ".join(f"{s} ({n} offre(s))" for s, n in top)
        return f"Dans les {len(jobs)} offres les plus proches, les compétences les plus demandées qui ne figurent pas dans votre CV sont : {liste}."
    if intent == "missions":
        txt = _get(best, "responsibilities") or _get(best, "description")
        return f"Pour l'offre « {_titre(best)} » : {txt}"
    if intent == "experience":
        lignes = [f"- {_titre(j)} : {_get(j, 'experience_req') or 'non précisé'}" for j in jobs[:3]]
        return "Expérience demandée dans les offres les plus proches :\n" + "\n".join(lignes)
    if intent == "salaire":
        lignes = []
        for j in jobs[:3]:
            s = j.get("salary")
            lignes.append(f"- {_titre(j)} : {'non précisé' if s is None or s != s else str(int(s)) + ' (donnée du jeu de données)'}")
        return "Rémunération indiquée dans les offres les plus proches :\n" + "\n".join(lignes)
    if intent == "diplome":
        lignes = [f"- {_titre(j)} : {_get(j, 'qualification') or 'non précisé'}" for j in jobs[:3]]
        return "Diplômes demandés dans les offres les plus proches :\n" + "\n".join(lignes)
    if intent == "pourquoi":
        com = sorted(set(best.get("common_skills", [])))
        if com:
            return f"L'offre « {_titre(best)} » est la plus proche de votre profil. Compétences en commun : {', '.join(com)}."
        return f"L'offre « {_titre(best)} » est la plus proche de votre profil par le sens du texte (aucune compétence du dictionnaire en commun)."
    lignes = [f"- {_titre(j)} : {_court(_get(j, 'description'))}" for j in jobs[:3]]
    return "Voici les offres les plus proches de votre question :\n" + "\n".join(lignes)


def build_prompt(question, jobs, cv_skills=()):
    contexte = "\n\n".join(
        f"[{i + 1}] {_titre(j)}\nDescription : {_get(j, 'description')}\n"
        f"Missions : {_get(j, 'responsibilities')}\nCompétences : {', '.join(j.get('skills_list', []))}\n"
        f"Expérience : {_get(j, 'experience_req')} | Diplôme : {_get(j, 'qualification')}"
        for i, j in enumerate(jobs))
    cv = f"Compétences du candidat : {', '.join(cv_skills)}\n" if cv_skills else ""
    return ("Tu aides un candidat à comprendre des offres d'emploi. Réponds en français, de façon courte, "
            "uniquement à partir des offres ci-dessous. Si l'information n'y est pas, dis-le.\n\n"
            f"{cv}Offres :\n{contexte}\n\nQuestion : {question}\nRéponse :")


def call_llm(prompt, url, model="llama3.2", timeout=60):
    """Appelle un serveur compatible OpenAI (ex. Ollama : http://localhost:11434/v1/chat/completions)."""
    body = json.dumps({"model": model, "messages": [{"role": "user", "content": prompt}],
                       "temperature": 0.2}).encode()
    req = urllib.request.Request(url, data=body, headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as r:  # noqa: S310 (URL fournie par l'équipe)
        return json.loads(r.read())["choices"][0]["message"]["content"].strip()


def answer(question, jobs, cv_skills=()):
    """Renvoie (texte, mode) ; mode = "llm" ou "extractif"."""
    if detect_intent(question) == "salutation":  # pas de recherche d'offres pour une simple salutation
        return MESSAGE_ACCUEIL, "extractif"
    url = os.environ.get("LLM_URL")
    if url and jobs:
        try:
            texte = call_llm(build_prompt(question, jobs, cv_skills), url,
                             os.environ.get("LLM_MODEL", "llama3.2"))
            if texte:
                return texte, "llm"
        except Exception:  # serveur absent ou lent : on retombe sur la réponse sans modèle de langage
            pass
    return build_answer(question, jobs, cv_skills), "extractif"
