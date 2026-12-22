from embeddings import embed_chunks, embed_question, top_chunks

chunks = [
    {"id": 0, "page": 1, "text": "The characteristic equation r - 5 = 0 gives the solution a_n = 5^n for this recurrence relation."},
    {"id": 1, "page": 2, "text": "Booth's algorithm multiplies signed binary numbers using 2's complement."},
    {"id": 2, "page": 3, "text": "Solar thermal collectors use sunlight to heat water."},
]

vectors = embed_chunks(chunks)
print("Each chunk became", vectors.shape[1], "numbers\n")

questions = [
    "How do I solve a_n = 5 a_(n-1)?",
    "How do I multiply negative binary numbers?",
    "Which device uses the sun to warm up water?",
]
for q in questions:
    best = top_chunks(embed_question(q), vectors, chunks, k=3)
    print("Question:", q)
    for b in best:
        print(f"   page {b['page']}  score {b['score']:.2f}  {b['text'][:50]}...")
    print()