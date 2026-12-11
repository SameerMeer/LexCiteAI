
import os
import django
import re

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")
django.setup()

from legal_library.models import LegalSection

sections = LegalSection.objects.filter(
    is_omitted=False
).select_related("document")

print("SECTION CHUNK DISTRIBUTION")
print("-" * 60)

total_chunks = 0
multi_chunk_sections = []

for section in sections:

    text = section.full_text
    words = list(re.finditer(r"\S+", text))

    # Count model tokens without truncation warnings
    from transformers import AutoTokenizer

    tokenizer = AutoTokenizer.from_pretrained(
        "sentence-transformers/all-MiniLM-L6-v2"
    )

    tokens = len(
        tokenizer(
            text,
            add_special_tokens=False,
            truncation=False
        )["input_ids"]
    )

    chunks = max(1, (tokens + 159) // 160)

    total_chunks += chunks

    if chunks > 1:
        multi_chunk_sections.append(
            (
                section.document.short_name,
                section.section_number,
                section.heading,
                tokens,
                chunks
            )
        )

print(f"Total active sections: {sections.count()}")
print(f"Estimated total chunks: {total_chunks}")
print(f"Sections needing multiple chunks: {len(multi_chunk_sections)}")

print("\nLONG SECTIONS")
print("-" * 60)

for item in multi_chunk_sections:
    print(
        f"{item[0]} | Section {item[1]} | "
        f"{item[2]} | Tokens: {item[3]} | "
        f"Estimated chunks: {item[4]}"
    )
