
from django.db import transaction

from legal_library.models import LegalDocument, LegalSection
from legal_library.services.dpdp_parser import extract_dpdp_sections


document = LegalDocument.objects.get(id=2)

sections = extract_dpdp_sections(document.original_file.path)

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


print("DOCUMENT:", document.title)
print("TOTAL SECTIONS:", len(sections))
print("CREATED:", created_count)
print("UPDATED:", updated_count)
