from functools import lru_cache
from sentence_transformers import SentenceTransformer
from app.config import EMBEDDING_MODEL

@lru_cache(maxsize=1)
def model():
    return SentenceTransformer(EMBEDDING_MODEL)

def embed_texts(texts):
    return model().encode(texts, normalize_embeddings=True, show_progress_bar=False).tolist()
