from sentence_transformers import SentenceTransformer
from legal_library.models import LegalSection


MODEL_NAME = "sentence-transformers/all-MiniLM-L6-v2"

_model = None
_section_embeddings = None
_section_ids = None


def get_model():
    global _model

    if _model is None:
        _model = SentenceTransformer(MODEL_NAME)

    return _model


def build_section_index(force_rebuild=False):
    """
    Generate and cache embeddings for active legal sections.
    """

    global _section_embeddings, _section_ids

    if _section_embeddings is not None and not force_rebuild:
        return

    sections = list(
        LegalSection.objects.filter(
            is_omitted=False
        ).select_related("document").order_by("id")
    )

    if not sections:
        _section_embeddings = None
        _section_ids = []
        return

    model = get_model()

    texts = [
        f"{section.heading}\n{section.full_text}"
        for section in sections
    ]

    _section_embeddings = model.encode(
        texts,
        batch_size=16,
        normalize_embeddings=True,
        show_progress_bar=True
    )

    _section_ids = [section.id for section in sections]


def semantic_search(question, top_k=5):
    """
    Return the most semantically relevant legal sections.
    """

    build_section_index()

    if not _section_ids:
        return []

    model = get_model()

    query_embedding = model.encode(
        [question],
        normalize_embeddings=True
    )

    scores = (
        _section_embeddings @ query_embedding[0]
    )

    ranked_indices = scores.argsort()[::-1][:top_k]

    ranked_ids = [
        _section_ids[int(index)]
        for index in ranked_indices
    ]

    sections_by_id = LegalSection.objects.filter(
        id__in=ranked_ids
    ).select_related("document")

    section_map = {
        section.id: section
        for section in sections_by_id
    }

    return [
        {
            "section": section_map[section_id],
            "score": float(scores[index])
        }
        for index, section_id in zip(ranked_indices, ranked_ids)
        if section_id in section_map
    ]