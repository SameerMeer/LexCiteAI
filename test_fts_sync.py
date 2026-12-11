from django.db import transaction
from legal_library.models import LegalDocument, LegalSection
from legal_library.services.fts_search import (
    schedule_fts_rebuild,
    search_legal_sections,
)

doc = LegalDocument.objects.get(short_name="DPDP Act")
test_number = "FTS-SYNC-TEST"

# Ensure no previous test record exists.
LegalSection.objects.filter(
    document=doc,
    section_number=test_number
).delete()

# Create and commit a temporary section.
with transaction.atomic():
    LegalSection.objects.create(
        document=doc,
        section_number=test_number,
        heading="FTS Synchronization Test",
        full_text="FTS synchronization verification temporary record.",
    )
    schedule_fts_rebuild()

results = search_legal_sections("synchronization verification")

print("AFTER INSERT:", [
    (r[0], r[1], r[2]) for r in results
])

# Delete and commit the temporary section.
with transaction.atomic():
    LegalSection.objects.filter(
        document=doc,
        section_number=test_number
    ).delete()
    schedule_fts_rebuild()

results = search_legal_sections("synchronization verification")

print("AFTER DELETE:", results)
