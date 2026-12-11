from legal_library.services.dpdp_rules_parser import (
    extract_english_pages,
    clean_gazette_lines,
)

pdf_path = r"media\legal_documents\DPDP_Rules_2025.pdf"

pages = extract_english_pages(pdf_path)

for page_number in [24, 32, 40, 41]:

    page = next(
        page for page in pages
        if page["page_number"] == page_number
    )

    cleaned = clean_gazette_lines(page["text"])

    print(f"\n{'=' * 15} PAGE {page_number} {'=' * 15}")
    print("\n".join(cleaned[-15:]))