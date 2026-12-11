from legal_library.services.dpdp_rules_parser import extract_english_pages

pdf_path = r"media\legal_documents\DPDP_Rules_2025.pdf"

pages = extract_english_pages(pdf_path)

print("TOTAL PAGES:", len(pages))

for page in pages:
    print(
        "PDF PAGE:", page["page_number"],
        "| CHARACTERS:", len(page["text"])
    )

print("\nFIRST PAGE PREVIEW:")
print(pages[0]["text"][:500])

print("\nLAST PAGE PREVIEW:")
print(pages[-1]["text"][:500])