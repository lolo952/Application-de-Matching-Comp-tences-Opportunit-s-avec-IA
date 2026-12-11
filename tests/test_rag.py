"""RAG : détection de l'intention, réponses sans modèle de langage, repli si le serveur LLM est absent."""
import rag

JOB = {"title": "Data Analyst", "city": "Rabat", "work_type": "Full-Time",
       "description": "Analyse des données de vente.", "responsibilities": "Construire des tableaux de bord.",
       "experience_req": "2 to 5 Years", "qualification": "BA", "salary": 60000.0,
       "skills_list": ["python", "sql", "tableau"], "common_skills": ["python"]}


def test_intentions():
    assert rag.detect_intent("Quelles compétences me manquent ?") == "manque"
    assert rag.detect_intent("Quelles sont les missions ?") == "missions"
    assert rag.detect_intent("Quelle expérience faut-il ?") == "experience"
    assert rag.detect_intent("Quel salaire ?") == "salaire"
    assert rag.detect_intent("Bonjour") == "salutation"
    assert rag.detect_intent("Bonjour, quel salaire ?") == "salaire"
    assert rag.detect_intent("Quelles offres pour moi ?") == "resume"


def test_competences_manquantes():
    rep = rag.build_answer("Quelles compétences me manquent ?", [JOB], ["python"])
    assert "sql" in rep and "tableau" in rep
    assert "python (" not in rep  # déjà dans le CV


def test_cv_couvre_tout():
    rep = rag.build_answer("Que me manque-t-il comme compétence ?", [JOB], ["python", "sql", "tableau"])
    assert "couvre déjà" in rep


def test_missions_experience_diplome_salaire():
    assert "tableaux de bord" in rag.build_answer("Quelles missions ?", [JOB])
    assert "2 to 5 Years" in rag.build_answer("Quelle expérience ?", [JOB])
    assert "BA" in rag.build_answer("Quel diplôme ?", [JOB])
    assert "60000" in rag.build_answer("Quel salaire ?", [JOB])


def test_pourquoi_cite_les_competences_communes():
    assert "python" in rag.build_answer("Pourquoi cette offre ?", [JOB])


def test_aucune_offre():
    assert "aucune offre" in rag.build_answer("Quelles missions ?", [])


def test_sans_llm_url_mode_extractif(monkeypatch):
    monkeypatch.delenv("LLM_URL", raising=False)
    texte, mode = rag.answer("Quelles missions ?", [JOB])
    assert mode == "extractif" and texte


def test_llm_utilise_si_disponible(monkeypatch):
    monkeypatch.setenv("LLM_URL", "http://faux")
    monkeypatch.setattr(rag, "call_llm", lambda prompt, url, model="x", timeout=60: "Réponse du modèle")
    assert rag.answer("Quelles missions ?", [JOB]) == ("Réponse du modèle", "llm")


def test_repli_si_llm_en_panne(monkeypatch):
    monkeypatch.setenv("LLM_URL", "http://faux")

    def panne(*a, **k):
        raise OSError("serveur absent")

    monkeypatch.setattr(rag, "call_llm", panne)
    texte, mode = rag.answer("Quelles missions ?", [JOB])
    assert mode == "extractif" and "tableaux de bord" in texte


def test_prompt_contient_offres_et_question():
    p = rag.build_prompt("Quelles missions ?", [JOB], ["python"])
    assert "Data Analyst" in p and "Quelles missions ?" in p and "python" in p


def test_salutation_ne_liste_pas_les_offres():
    rep = rag.build_answer("bonjour", [JOB])
    assert "Quelles compétences me manquent" in rep and "Data Analyst" not in rep
    texte, mode = rag.answer("Salut !", [JOB])
    assert texte == rag.MESSAGE_ACCUEIL and mode == "extractif"


def test_description_coupee_en_fin_de_mot():
    long = "mot " * 100
    rep = rag.build_answer("Parle-moi de ces annonces", [{**JOB, "description": long}])
    ligne = rep.splitlines()[1]
    assert ligne.endswith("mot…") and len(ligne) < 220
    assert rag._court("court") == "court"
