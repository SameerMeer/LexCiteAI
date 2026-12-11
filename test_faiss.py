
import faiss
import numpy as np
from sentence_transformers import SentenceTransformer

# 1. Load embedding model
model = SentenceTransformer(
    "sentence-transformers/all-MiniLM-L6-v2",
    device="cpu"
)

# 2. Our sample legal knowledge base
documents = [
    "A personal data breach must be reported to the Data Protection Board.",
    "Organizations must implement reasonable security safeguards.",
    "Python is a popular programming language."
]

# 3. Generate document embeddings
document_embeddings = model.encode(
    documents,
    convert_to_numpy=True
)

# 4. Convert to float32 and normalize vectors
document_embeddings = np.asarray(
    document_embeddings,
    dtype="float32"
)

faiss.normalize_L2(document_embeddings)

# 5. Create FAISS index
dimension = document_embeddings.shape[1]

index = faiss.IndexFlatIP(dimension)

# 6. Add embeddings
index.add(document_embeddings)

print("Total vectors stored:", index.ntotal)

# 7. User query
query = "What should an organization do to protect personal information?"

# 8. Generate query embedding
query_embedding = model.encode(
    [query],
    convert_to_numpy=True
).astype("float32")

faiss.normalize_L2(query_embedding)

# 9. Search top 2 results
scores, indices = index.search(query_embedding, 2)

# 10. Display results
print("\nSearch query:", query)
print("\nRelevant documents:")

for score, idx in zip(scores[0], indices[0]):
    print(f"\nScore: {score:.4f}")
    print("Document:", documents[idx])
