
import os
import django
import re


os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")
django.setup()

from sentence_transformers import SentenceTransformer
from legal_library.models import LegalSection

MODEL_NAME = "sentence-transformers/all-MiniLM-L6-v2"

CHUNK_SIZE = 200
OVERLAP = 40

# Load model and tokenizer
model = SentenceTransformer(MODEL_NAME, device="cpu")
tokenizer = model.tokenizer



def split_into_chunks(text, chunk_size=200, overlap=40):

    # Find complete words and their original character positions
    words = list(re.finditer(r"\S+", text))

    chunks = []
    start_word = 0

    while start_word < len(words):

        start_char = words[start_word].start()
        end_word = start_word

        # Extend the chunk while it stays within the token budget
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
            raise ValueError(
                "A single word exceeds the chunk token limit."
            )

        end_char = words[end_word - 1].end()
        chunks.append(text[start_char:end_char])

        if end_word >= len(words):
            break

        # Move backwards to create approximately 40 tokens of overlap
        next_start = end_word - 1
        overlap_tokens = 0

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

            overlap_tokens = count
            next_start -= 1

        # Ensure progress even with unusually long words
        start_word = max(start_word + 1, next_start)

    return chunks



# Fetch active legal sections
sections = LegalSection.objects.filter(
    is_omitted=False
).select_related("document")

if not sections.exists():
    raise ValueError("No active legal sections found.")

# Select longest section by original character count
longest_section = max(
    sections,
    key=lambda section: len(section.full_text)
)

# Use original full_text; heading is already included
original_text = longest_section.full_text

# Count original tokens without truncation
original_tokens = len(
    tokenizer(
        original_text,
        add_special_tokens=False,
        truncation=False
    )["input_ids"]
)

# Generate chunks
chunks = split_into_chunks(
    original_text,
    CHUNK_SIZE,
    OVERLAP
)

print("DOCUMENT:", longest_section.document.short_name)
print("SECTION:", longest_section.section_number)
print("HEADING:", longest_section.heading)

print("\nOriginal characters:", len(original_text))
print("Original tokens:", original_tokens)
print("Total chunks:", len(chunks))

print("\nCHUNK DETAILS")

for i, chunk in enumerate(chunks):

    actual_tokens = len(
        tokenizer(
            chunk,
            add_special_tokens=True,
            truncation=False
        )["input_ids"]
    )

    print(
        f"Chunk {i}: "
        f"{actual_tokens} model tokens | "
        f"{chunk[:100]!r}"
    )

    assert actual_tokens <= model.max_seq_length, (
        f"Chunk {i} exceeds the model limit!"
    )

print("\nAll chunks are within the model input limit.")

# Generate embeddings
print("\nGenerating embeddings...")

embeddings = model.encode(
    chunks,
    convert_to_numpy=True,
    show_progress_bar=True
)

print("\nEmbedding shape:", embeddings.shape)
print("Number of embeddings:", len(embeddings))

assert embeddings.shape == (len(chunks), 384)

print("\nChunking and embedding tests passed!")
