import numpy as np
from fastembed import TextEmbedding

MODEL_NAME = "BAAI/bge-small-en-v1.5"

_model = None


def get_model():
    """Load the embedding model once (the first time it downloads about 130 MB)."""
    global _model
    if _model is None:
        _model = TextEmbedding(model_name=MODEL_NAME)
    return _model


def embed_chunks(chunks):
    """Turn every chunk's text into a list of numbers. Returns a 2D numpy array."""
    texts = [c["text"] for c in chunks]
    if not texts:
        return np.zeros((0, 384), dtype="float32")
    vectors = list(get_model().embed(texts))
    return np.array(vectors, dtype="float32")


def embed_question(question):
    """Turn the question into numbers the same way."""
    vector = list(get_model().query_embed([question]))[0]
    return np.array(vector, dtype="float32")


def top_chunks(question_vector, chunk_vectors, chunks, k=4):
    """Return the k chunks whose meaning is closest to the question, best first."""
    if len(chunks) == 0:
        return []
    # cosine similarity = how much two lists of numbers point the same way
    q = question_vector / (np.linalg.norm(question_vector) or 1.0)
    norms = np.linalg.norm(chunk_vectors, axis=1)
    norms[norms == 0] = 1.0
    scores = (chunk_vectors / norms[:, None]) @ q
    best = np.argsort(scores)[::-1][:k]
    return [{**chunks[i], "score": float(scores[i])} for i in best]