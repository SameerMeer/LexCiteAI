
from django.db import transaction

from legal_library.models import LegalDocument, LegalSection

from legal_library.services.pdf_parser import (
    extract_pdf_pages,
    extract_full_sections,
)

from legal_library.services.parser_config import PARSER_CONFIGS
from legal_library.services.fts_search import schedule_fts_rebuild


def import_legal_document(short_name):
    """
    Import legal sections using document-specific parser settings.
    Synchronize FTS5 after the database transaction commits.
    """

    document = LegalDocument.objects.get(
        short_name=short_name
    )

    if not document.original_file:
        raise ValueError(
            "No PDF file is attached to this document."
        )

    config = PARSER_CONFIGS.get(short_name)

    if config is None:
        raise ValueError(
            f"No parser configuration found for: {short_name}"
        )

    pdf_path = document.original_file.path

    pages = extract_pdf_pages(
        pdf_path,
        min_font_size=config.get("min_font_size", 10.0)
    )

    sections = extract_full_sections(
        pages,
        start_page=config.get("start_page", 1),
        end_page=config.get("end_page", len(pages))
    )

    created_count = 0
    updated_count = 0

    with transaction.atomic():

        for index, section in enumerate(sections, start=1):

            _, created = LegalSection.objects.update_or_create(
                document=document,
                section_number=section["section_number"],
                defaults={
                    "heading": section["heading"],
                    "full_text": section["full_text"],
                    "is_omitted": section["is_omitted"],
                    "page_start": section["page_start"],
                    "page_end": section["page_end"],
                    "sort_order": index,
                }
            )

            if created:
                created_count += 1
            else:
                updated_count += 1

        # Rebuild only after the complete import commits.
        schedule_fts_rebuild()

    return {
        "document": document.title,
        "total_sections": len(sections),
        "created": created_count,
        "updated": updated_count,
    }
