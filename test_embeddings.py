
from sentence_transformers import SentenceTransformer

print("Loading embedding model...")

model = SentenceTransformer(
    "sentence-transformers/all-MiniLM-L6-v2",
    device="cpu"
)

print("Model loaded successfully!")

sentences = [
    "A personal data breach must be reported.",
    "Unauthorized disclosure of personal information.",
    "Python is a programming language."
]

print("\nGenerating embeddings...")

embeddings = model.encode(
    sentences,
    convert_to_numpy=True
)

print("\nEmbedding shape:", embeddings.shape)
print("First sentence vector dimensions:", len(embeddings[0]))

print("\nEmbedding test completed successfully!")
