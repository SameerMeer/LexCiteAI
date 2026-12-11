from sentence_transformers import SentenceTransformer
from sklearn.metrics.pairwise import cosine_similarity


MODEL_NAME = "sentence-transformers/all-MiniLM-L6-v2"

_model = None


def get_embedding_model():
    global _model

    if _model is None:
        _model = SentenceTransformer(MODEL_NAME)

    return _model


def calculate_relevance(question, legal_text):
    """
    Calculate semantic similarity between a question
    and a retrieved legal section.
    """

    model = get_embedding_model()

    embeddings = model.encode(
        [question, legal_text],
        normalize_embeddings=True
    )

    score = cosine_similarity(
        [embeddings[0]],
        [embeddings[1]]
    )[0][0]

    return float(score)