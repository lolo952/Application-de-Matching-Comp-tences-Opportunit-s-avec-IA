"""Moteur de recommandation : charge les données une fois, puis classe les offres pour un CV."""
import numpy as np
import pandas as pd
from sentence_transformers import SentenceTransformer

import rag
from categories import category_of
from classifier import classify
from matching import CONTRACT_MAP, MODEL_NAME, MIN_SCORE, allowed_mask, load_data
from skills_lexicon import extract

ALPHA = 0.1  # poids du score de compétences (voir 05_hybrid_eval.py)
MIN_SCORE_RAG = 0.25  # seuil de similarité pour retrouver des offres à partir d'une question
MIN_SCORE_PASSAGE = 0.35  # seuil pour qu'une phrase d'offre réponde à une question libre


class Engine:
    def __init__(self):
        self.cv, self.jobs = load_data()
        job_sk = pd.read_parquet("data/processed/jobs_skills.parquet").drop_duplicates("job_id")
        job_sk = job_sk.set_index("job_id")["skills_list"]
        self.job_skills = [set(job_sk.get(j, [])) for j in self.jobs["job_id"]]
        cv_sk = pd.read_parquet("data/processed/cv_skills.parquet").drop_duplicates("cv_id").set_index("cv_id")["skills_list"]
        self.cv_skills = [set(cv_sk.get(c, [])) for c in self.cv["cv_id"]]
        self._cv_emb = None  # calculé à la première recherche de candidats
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

    def detail(self, cv, job_id):
        """Détail du matching entre un CV et une offre : score, décomposition, compétences, offres proches."""
        ids = self.jobs["job_id"].astype(str).tolist()
        if str(job_id) not in ids:
            raise KeyError(job_id)
        j = ids.index(str(job_id))
        text = f"{cv['skills']}. {cv['desired_fields']}. {cv['experience']}"
        have = set(extract(text))
        emb = self._encode(text)
        sem = float(self.job_emb[j] @ emb)
        need = self.job_skills[j]
        sk = self._skill_score(have, need)
        final = (1 - ALPHA) * sem + ALPHA * sk
        cat = self.job_cat[j]
        cat_prob = next((c["probability"] for c in self.classify(text) if c["category"] == cat), 0.0)
        total = sum(self.idf.get(s, 0) for s in need)
        skills = sorted(
            ({"skill": s, "weight": round(self.idf.get(s, 0) / total, 3) if total else 0.0, "matched": s in have}
             for s in need), key=lambda x: (-x["weight"], x["skill"]))
        sims = self.job_emb @ self.job_emb[j]
        similar = []
        for i in [int(i) for i in np.argsort(-sims) if int(i) != j][:3]:
            r2 = self.jobs.iloc[i]
            similar.append({"job_id": ids[i], "title": r2["title"], "role": r2["role"], "city": r2["city"],
                            "work_type": r2["work_type"], "similarity": round(float(sims[i]), 3)})
        r = self.jobs.iloc[j]
        allowed = {t for c, ts in CONTRACT_MAP.items() if c in cv["contracts"] for t in ts}
        return {
            "job_id": ids[j], "title": r["title"], "role": r["role"], "city": r["city"], "work_type": r["work_type"],
            "score": round(final, 3), "semantic_score": round(sem, 3), "skill_score": round(sk, 3),
            "category": cat, "category_probability": round(float(cat_prob), 3),
            "same_city": r["city"] == cv["city"], "in_mobility": r["city"] in cv["mobility"],
            "contract_ok": r["work_type"] in allowed, "skills": skills, "similar": similar,
        }

    def cv_embeddings(self):
        """Vecteurs de tous les CV, calculés une seule fois (à la première recherche de candidats)."""
        if self._cv_emb is None:
            self._cv_emb = np.asarray(self.model.encode(
                self.cv["text_match"].tolist(), normalize_embeddings=True, show_progress_bar=False))
        return self._cv_emb

    def recruit(self, offer, k=10):
        """Matching inversé : les CV les plus proches d'une offre (filtre ville/contrat, puis score hybride).

        offer : dict avec title, description, skills (texte), city et work_type (facultatifs)."""
        text = f"{offer['title']}. {offer.get('skills', '')}. {offer['description']}"
        need = set(extract(text))
        sem = self.cv_embeddings() @ self._encode(text)
        city, work = offer.get("city") or "", offer.get("work_type") or ""
        ok_work = {c for c, ts in CONTRACT_MAP.items() if not work or work in ts}
        cand = []
        for i in range(len(self.cv)):
            r = self.cv.iloc[i]
            if city and not (r["city"] == city or city in str(r["mobility"])):
                continue
            if work and not any(c in str(r["contracts"]) for c in ok_work):
                continue
            cand.append(i)
        scored = []
        for i in cand:
            if sem[i] < MIN_SCORE:
                continue
            sk = self._skill_score(self.cv_skills[i], need)
            scored.append((float((1 - ALPHA) * sem[i] + ALPHA * sk), float(sem[i]), i))
        scored.sort(reverse=True)
        top = scored[:k]
        out, gaps = [], {}
        for final, s, i in top:
            r = self.cv.iloc[i]
            have = self.cv_skills[i]
            missing = sorted(need - have)
            for m in missing:
                gaps[m] = gaps.get(m, 0) + 1
            out.append({
                "cv_id": str(r["cv_id"]), "city": r["city"], "desired_fields": r["desired_fields"],
                "contracts": r["contracts"], "mobility": r["mobility"],
                "score": round(final, 3), "semantic_score": round(s, 3),
                "matched_skills": sorted(need & have), "missing_skills": missing[:8],
            })
        common_gaps = [{"skill": s, "count": n} for s, n in sorted(gaps.items(), key=lambda x: (-x[1], x[0]))[:6]]
        return {"offer_skills": sorted(need), "total_cv": len(self.cv), "eligible": len(cand),
                "above_threshold": len(scored), "candidates": out, "common_gaps": common_gaps}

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

    def passages(self, question, jobs, top=3):
        """Question libre : les phrases des offres retrouvées les plus proches de la question.

        Le modèle étant multilingue, une question en français retrouve des phrases en anglais.
        Renvoie une liste de (phrase, offre, similarité), vide si aucune phrase ne dépasse le seuil.
        """
        cand = [(p, j) for j in jobs for p in rag.sentences(j)]
        if not cand:
            return []
        emb = np.asarray(self.model.encode([p for p, _ in cand], normalize_embeddings=True, show_progress_bar=False))
        sims = emb @ self._encode(question)
        ordre = sorted(range(len(cand)), key=lambda i: -sims[i])
        return [(cand[i][0], cand[i][1], round(float(sims[i]), 3)) for i in ordre[:top] if sims[i] >= MIN_SCORE_PASSAGE]

    def ask(self, question, cv_text="", city=None, contracts=None, mobility=(), k=3):
        """RAG : retrouve des offres puis répond à la question à partir de ces offres."""
        have = set(extract(cv_text)) if cv_text else set()
        salutation = rag.detect_intent(question) == "salutation"
        jobs = [] if salutation else self.retrieve(question, have, city, contracts, mobility, k, profile=cv_text)
        intent = rag.detect_intent(question)
        passages = self.passages(question, jobs) if intent == "libre" and jobs else None
        texte, mode = rag.answer(question, jobs, sorted(have), passages)
        return {
            "answer": texte, "mode": mode, "intent": intent,
            "sources": [{"job_id": j["job_id"], "title": j["title"], "city": j["city"],
                         "work_type": j["work_type"], "score": j["score"]} for j in jobs],
        }
