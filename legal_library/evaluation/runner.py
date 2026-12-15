
from legal_library.evaluation.dataset import (
    EVALUATION_QUESTIONS,
    UNSUPPORTED_QUESTIONS,
)
from legal_library.services.hybrid_search import hybrid_search
from legal_library.services.legal_rag import answer_question_with_retrieval


def get_expected_section(question_data):
    """Return the expected section identity."""
    return (
        question_data["act"].lower(),
        str(question_data["section"])
    )


def get_result_section(result):
    """Return the retrieved section identity."""
    section = result["section"]

    return (
        section.document.short_name.lower(),
        str(section.section_number)
    )


def evaluate_retrieval(top_k=5):
    """Evaluate expected-section retrieval across the 40 questions."""

    results = []
    reciprocal_ranks = []

    for item in EVALUATION_QUESTIONS:
        retrieved = hybrid_search(
            item["question"],
            top_k=top_k
        )

        expected = get_expected_section(item)
        ranked_sections = [
            get_result_section(result)
            for result in retrieved
        ]

        rank = (
            ranked_sections.index(expected) + 1
            if expected in ranked_sections
            else None
        )

        reciprocal_ranks.append(
            1 / rank if rank else 0
        )

        results.append({
            "id": item["id"],
            "question": item["question"],
            "expected": expected,
            "rank": rank,
            "recall_at_1": rank == 1,
            "recall_at_3": rank is not None and rank <= 3,
            "recall_at_5": rank is not None and rank <= 5,
        })

    total = len(results)

    summary = {
        "total": total,
        "recall_at_1": sum(r["recall_at_1"] for r in results) / total,
        "recall_at_3": sum(r["recall_at_3"] for r in results) / total,
        "recall_at_5": sum(r["recall_at_5"] for r in results) / total,
        "mrr": sum(reciprocal_ranks) / total,
    }

    return summary, results


def evaluate_unsupported():
    """Evaluate refusals separately from successful answers and errors."""

    results = []

    for question in UNSUPPORTED_QUESTIONS:
        try:
            response = answer_question_with_retrieval(question)

            if response.get("success") is True:
                status = "answered"
            elif response.get("refused") is True:
                status = "refused"
            else:
                status = "error"

            results.append({
                "question": question,
                "status": status,
                "refused": status == "refused",
                "reason": response.get("reason", ""),
            })

        except Exception as exc:
            results.append({
                "question": question,
                "status": "error",
                "refused": False,
                "reason": str(exc),
            })

    return results


def print_retrieval_report(summary, results):
    """Print evaluation metrics and individual results."""

    print("\n========== RETRIEVAL EVALUATION ==========")
    print(f"Total questions: {summary['total']}")
    print(f"Recall@1: {summary['recall_at_1']:.2%}")
    print(f"Recall@3: {summary['recall_at_3']:.2%}")
    print(f"Recall@5: {summary['recall_at_5']:.2%}")
    print(f"MRR:      {summary['mrr']:.4f}")

    print("\n--------------- DETAILS ------------------")

    for result in results:
        status = (
            f"Rank {result['rank']}"
            if result["rank"]
            else "NOT FOUND"
        )

        print(
            f"{result['id']:02d}. {status:12} "
            f"{result['question']}"
        )


if __name__ == "__main__":
    summary, results = evaluate_retrieval(top_k=5)
    print_retrieval_report(summary, results)
