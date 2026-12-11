
from django.db import transaction

from legal_library.models import LegalDocument, LegalSection
from legal_library.services.dpdp_rules_parser import (
    extract_dpdp_rules_and_schedules,
)


PDF_PATH = r"media\legal_documents\DPDP_Rules_2025.pdf"
DOCUMENT_ID = 3


# Extract all 23 Rules and 7 Schedules
records = extract_dpdp_rules_and_schedules(PDF_PATH)

document = LegalDocument.objects.get(id=DOCUMENT_ID)

created_count = 0
updated_count = 0

with transaction.atomic():

    for index, record in enumerate(records, start=1):

        section_number = record["section_number"]

        if section_number.startswith("SCHEDULE-"):
            chapter = "Schedules"
        else:
            chapter = "Rules"

        _, created = LegalSection.objects.update_or_create(
            document=document,
            section_number=section_number,
            defaults={
                "heading": record["heading"],
                "full_text": record["full_text"],
                "is_omitted": False,
                "chapter": chapter,
                "page_start": record["page_start"],
                "page_end": record["page_end"],
                "sort_order": index,
            }
        )

        if created:
            created_count += 1
        else:
            updated_count += 1


print("\nLEXCITEAI - DPDP RULES IMPORT")
print("=" * 45)
print("DOCUMENT:", document.title)
print("TOTAL RECORDS:", len(records))
print("CREATED:", created_count)
print("UPDATED:", updated_count)
print("RULES:", LegalSection.objects.filter(
    document=document,
    chapter="Rules"
).count())
print("SCHEDULES:", LegalSection.objects.filter(
    document=document,
    chapter="Schedules"
).count())
