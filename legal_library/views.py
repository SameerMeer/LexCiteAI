
import logging
import re

from django.shortcuts import render, get_object_or_404
from django.urls import reverse
from django.utils.html import conditional_escape
from django.utils.safestring import mark_safe

from .models import LegalDocument, LegalSection
from .services.fts_search import search_legal_sections

logger = logging.getLogger(__name__)


def format_search_snippet(snippet):
    """
    Preserve FTS5-generated mark tags.
    Escape all document text to prevent unsafe HTML.
    """
    parts = re.split(r"(<mark>|</mark>)", str(snippet))

    safe_parts = []

    for part in parts:
        if part in ("<mark>", "</mark>"):
            safe_parts.append(part)
        else:
            safe_parts.append(str(conditional_escape(part)))

    return mark_safe("".join(safe_parts))


def document_list(request):
    documents = LegalDocument.objects.all().order_by("title")

    context = {
        "documents": documents,
    }

    return render(
        request,
        "legal_library/document_list.html",
        context
    )


def document_detail(request, document_id):
    document = get_object_or_404(
        LegalDocument,
        id=document_id
    )

    search_query = request.GET.get("q", "").strip()

    search_snippets = {}

    if search_query:
        results = search_legal_sections(search_query)

        section_ids = [
            result[0]
            for result in results
        ]

        sections_by_id = {
            section.id: section
            for section in document.sections.filter(
                id__in=section_ids
            )
        }

        sections = [
            sections_by_id[section_id]
            for section_id in section_ids
            if section_id in sections_by_id
        ]

        search_snippets = {
            result[0]: format_search_snippet(result[3])
            for result in results
            if result[0] in sections_by_id
        }

    else:
        sections = document.sections.all()

    context = {
        "document": document,
        "sections": sections,
        "search_query": search_query,
        "total_sections": document.sections.count(),
        "search_snippets": search_snippets,
    }

    return render(
        request,
        "legal_library/document_detail.html",
        context
    )


def section_detail(request, document_id, section_id):
    document = get_object_or_404(
        LegalDocument,
        id=document_id
    )

    section = get_object_or_404(
        document.sections,
        id=section_id
    )

    context = {
        "document": document,
        "section": section,
    }

    return render(
        request,
        "legal_library/section_detail.html",
        context
    )


def ask_legal_question(request):
    """
    Accept a legal question and return an evidence-verified answer.
    """

    question = ""
    result = None
    sources = []
    error_message = None

    if request.method == "POST":
        question = request.POST.get("question", "").strip()

        if not question:
            error_message = "Please enter a legal question."

        elif len(question) > 1000:
            error_message = "Please keep your question within 1000 characters."

        else:
            try:
                from .services.legal_rag import (
                    answer_question_with_retrieval
                )

                result = answer_question_with_retrieval(
                    question,
                    top_k=5
                )

                # Attach links to the verified source sections.
                source_ids = [
                    source["section_id"]
                    for source in result.get("sources", [])
                ]

                sections = LegalSection.objects.filter(
                    id__in=source_ids
                ).select_related("document")

                section_map = {
                    section.id: section
                    for section in sections
                }

                for source in result.get("sources", []):
                    section = section_map.get(
                        source["section_id"]
                    )

                    if section:
                        sources.append({
                            **source,
                            "url": reverse(
                                "section_detail",
                                args=[
                                    section.document_id,
                                    section.id
                                ]
                            ),
                        })

            except Exception:
                logger.exception(
                    "Legal question answering failed."
                )

                error_message = (
                    "The legal assistant encountered an error. "
                    "Please try again."
                )

    context = {
        "question": question,
        "result": result,
        "sources": sources,
        "error_message": error_message,
    }

    return render(
        request,
        "legal_library/ask.html",
        context
    )
