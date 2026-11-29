"""Configuration commune des tests : accès à src/ et modèle IA remplacé par un faux."""
import sys
import types
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

try:  # si sentence-transformers n'est pas installé (CI), on le remplace par un faux module
    import sentence_transformers  # noqa: F401
except Exception:
    faux = types.ModuleType("sentence_transformers")
    faux.SentenceTransformer = object
    sys.modules["sentence_transformers"] = faux
