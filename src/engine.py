"""Moteur de recommandation : charge les données une fois, puis classe les offres pour un CV."""
import numpy as np
import pandas as pd
from sentence_transformers import SentenceTransformer

import rag
from categories import category_of
from classifier import classify
from matching import MODEL_NAME, MIN_SCORE, allowed_mask, load_data
from skills_lexicon import extract

ALPHA = 0.1  # poids du score de compétences (voir 05_hybrid_eval.py)
MIN_SCORE_RAG = 0.25  # seuil de similarité pour retrouver des offres à partir d'une question


class Engine:
    def __init__(self):
        _, self.jobs = load_data()
        job_sk = pd.read_parquet("data/processed/jobs_skills.parquet").drop_duplicates("job_id")
        job_sk = job_sk.set_index("job_id")["skills_list"]
        self.job_skills = [set(job_sk.get(j, [])) for j in self.jobs["job_id"]]
        df = {}
        for sk in self.job_skills:
            for s in sk:
                df[s] = df.get(s, 0) + 1
        n = len(self.jobs)
        self.idf = {s: float(np.log(n / c)) for s, c in df.items()}
        self.job_cat = [category_of(t) for t in self.jobs["title"]]  # catégorie de métier de chaque offre
        self.model = SentenceTransformer(MODEL_NAME)
        self.job_emb = np.asarray(self.model.encode(
            self.jobs["text"].tolist(), normalize_embeddings=True, show_progress_bar=False))

    def _skill_score(self, have, need):
        total = sum(self.idf.get(s, 0) for s in need)
        if not need or not total:
            return 0.0
        return sum(self.idf.get(s, 0) for s in need & have) / total

    def recommend(self, cv, k=5):
        """cv : dict avec skills, experience, desired_fields, city, mobility (liste), contracts (liste)."""
        text = f"{cv['skills']}. {cv['desired_fields']}. {cv['experience']}"
        have = set(extract(text))
        emb = np.asarray(self.model.encode([text], normalize_embeddings=True, show_progress_bar=False))[0]
        sem = self.job_emb @ emb
        row = {"city": cv["city"], "mobility": cv["mobility"], "contracts": cv["contracts"]}
        idx = np.where(allowed_mask(row, self.jobs))[0]
        idx = [j for j in idx if sem[j] >= MIN_SCORE]
        scored = []
        for j in idx:
            sk = self._skill_score(have, self.job_skills[j])
            scored.append((float((1 - ALPHA) * sem[j] + ALPHA * sk), float(sem[j]), j))
        scored.sort(reverse=True)
        out = []
        for final, s, j in scored[:k]:
            r = self.jobs.iloc[j]
            out.append({
                "job_id": str(r["job_id"]), "title": r["title"], "role": r["role"],
                "city": r["city"], "work_type": r["work_type"],
                "score": round(final, 3), "semantic_score": round(s, 3),
                "common_skills": sorted(have & self.job_skills[j]),
                "missing_skills": sorted(self.job_skills[j] - have)[:8],
            })
        return out

    def _encode(self, text):
        return np.asarray(self.model.encode([text], normalize_embeddings=True, show_progress_bar=False))[0]

    def classify(self, text, k=15):
        """Catégories de métier les plus probables pour un CV (k plus proches voisins parmi les offres)."""
        return classify(self._encode(text), self.job_emb, self.job_cat, k=k)

    def retrieve(self, question, have=(), city=None, contracts=None, mobility=(), k=3, profile=""):
        """RAG, étape 1 : les k offres les plus proches du profil du candidat, ou de la question sans CV.

        Avec un CV, la recherche s'appuie sur son texte : une question comme « Quelle expérience est
        demandée ? » ne dit rien du métier visé. La question sert ensuite à choisir la réponse.
        """
        query = profile[:1500] if profile.strip() else question
        sem = self.job_emb @ self._encode(query)
        if city and contracts:
            row = {"city": city, "mobility": list(mobility), "contracts": list(contracts)}
            idx = np.where(allowed_mask(row, self.jobs))[0]
        else:
            idx = np.arange(len(self.jobs))
        idx = [j for j in idx if sem[j] >= MIN_SCORE_RAG]
        idx = sorted(idx, key=lambda j: -sem[j])[:k]
        out = []
        for j in idx:
            r = self.jobs.iloc[j]
            out.append({
                "job_id": str(r["job_id"]), "title": r["title"], "city": r["city"],
                "work_type": r["work_type"], "score": round(float(sem[j]), 3),
                "description": r.get("description", ""), "responsibilities": r.get("responsibilities", ""),
                "experience_req": r.get("experience_req", ""), "qualification": r.get("qualification", ""),
                "salary": r.get("salary"), "skills_list": sorted(self.job_skills[j]),
                "common_skills": sorted(set(have) & self.job_skills[j]),
            })
        return out

    def ask(self, question, cv_text="", city=None, contracts=None, mobility=(), k=3):
        """RAG : retrouve des offres puis répond à la question à partir de ces offres."""
        have = set(extract(cv_text)) if cv_text else set()
        salutation = rag.detect_intent(question) == "salutation"
        jobs = [] if salutation else self.retrieve(question, have, city, contracts, mobility, k, profile=cv_text)
        texte, mode = rag.answer(question, jobs, sorted(have))
        return {
            "answer": texte, "mode": mode, "intent": rag.detect_intent(question),
            "sources": [{"job_id": j["job_id"], "title": j["title"], "city": j["city"],
                         "work_type": j["work_type"], "score": j["score"]} for j in jobs],
        }
