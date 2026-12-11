from legal_library.models import LegalDocument

document, created = LegalDocument.objects.get_or_create(
    short_name="DPDP Rules",
    defaults={
        "title": "Digital Personal Data Protection Rules, 2025",
        "year": 2025,
        "document_type": "RULES",
        "source_publisher": "Ministry of Electronics and Information Technology",
        "source_url": "https://egazette.gov.in/WriteReadData/2025/267650.pdf",
        "version_label": "G.S.R. 846(E) — 13 November 2025",
        "original_file": "legal_documents/DPDP_Rules_2025.pdf",
    }
)

print("DOCUMENT:", document.title)
print("DATABASE ID:", document.id)
print("CREATED:", created)
print("PDF:", document.original_file.name)