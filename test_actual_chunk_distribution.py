
import os
import re
import django

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")
django.setup()

from legal_library.models import LegalSection
from sentence_transformers import SentenceTransformer

print("Loading tokenizer...")

model = SentenceTransformer("sentence-transformers/all-MiniLM-L6-v2")
tokenizer = model.tokenizer

print("Tokenizer loaded.")


def split_into_chunks(text, chunk_size=200, overlap=40):

    words = list(re.finditer(r"\S+", text))

    chunks = []
    start_word = 0

    while start_word < len(words):

        start_char = words[start_word].start()
        end_word = start_word

        while end_word < len(words):

            candidate_end = words[end_word].end()
            candidate = text[start_char:candidate_end]

            token_count = len(
                tokenizer.backend_tokenizer.encode(
                    candidate,
                    add_special_tokens=False
                ).ids
            )

            if token_count > chunk_size:
                break

            end_word += 1

        if end_word == start_word:
            raise ValueError("A single word exceeds chunk limit.")

        end_char = words[end_word - 1].end()
        chunks.append(text[start_char:end_char])

        if end_word >= len(words):
            break

        next_start = end_word - 1

        while next_start > start_word:

            candidate = text[
                words[next_start - 1].start():end_char
            ]

            count = len(
                tokenizer.backend_tokenizer.encode(
                    candidate,
                    add_special_tokens=False
                ).ids
            )

            if count > overlap:
                break

            next_start -= 1

        start_word = max(start_word + 1, next_start)

    return chunks


sections = list(
    LegalSection.objects
    .filter(is_omitted=False)
    .select_related("document")
)

print("\nDEBUG: IT ACT SECTION 2")
print("-" * 50)

test_section = LegalSection.objects.get(
    document__short_name="IT Act",
    section_number="2"
)

test_text = test_section.full_text

print("Text characters:", len(test_text))

actual_tokens = len(
    tokenizer.backend_tokenizer.encode(
        test_text,
        add_special_tokens=False
    ).ids
)

print("Actual tokenizer tokens:", actual_tokens)

print("\nTOKENIZER COMPARISON")
print("-" * 50)

print("Tokenizer class:", type(tokenizer).__name__)
print("Tokenizer name:", tokenizer.name_or_path)
print("Model max sequence length:", model.max_seq_length)

method_1 = tokenizer(
    test_text,
    add_special_tokens=False,
    truncation=False
)

method_2 = tokenizer.backend_tokenizer.encode(
    test_text,
    add_special_tokens=False
)

print("Wrapper token count:", len(method_1["input_ids"]))
print("Backend token count:", len(method_2.ids))

print("First 30 wrapper IDs:", method_1["input_ids"][:30])
print("First 30 backend IDs:", method_2.ids[:30])

print("Text preview:", repr(test_text[:500]))


test_chunks = split_into_chunks(test_text)

print("Chunks generated:", len(test_chunks))

for i, chunk in enumerate(test_chunks):
    chunk_tokens = len(
        tokenizer.backend_tokenizer.encode(
            chunk,
            add_special_tokens=False
        ).ids
    )

    print(f"Chunk {i}: {chunk_tokens} tokens")


total_chunks = 0
multi_chunk_sections = []

for section in sections:

    chunks = split_into_chunks(section.full_text)
    total_chunks += len(chunks)

    if len(chunks) > 1:
        multi_chunk_sections.append(
            (
                section.document.short_name,
                section.section_number,
                section.heading,
                len(chunks)
            )
        )

print("\nACTUAL CHUNK DISTRIBUTION")
print("-" * 60)

print(f"Active sections: {len(sections)}")
print(f"Actual total chunks: {total_chunks}")
print(f"Sections with multiple chunks: {len(multi_chunk_sections)}")
print(f"Sections with one chunk: {len(sections) - len(multi_chunk_sections)}")

print("\nMULTI-CHUNK SECTIONS")
print("-" * 60)

for document, number, heading, count in multi_chunk_sections:
    print(
        f"{document} | Section {number} | "
        f"{heading} | Chunks: {count}"
    )

print("\nDistribution test completed.")
