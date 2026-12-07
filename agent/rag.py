from tools.document_search import (
    find_relevant_chunks,
    embedding_model
)

import numpy as np


class RAG:

    def answer(self, question):

        # Step 1: Retrieve the most relevant document chunk
        results = find_relevant_chunks(
            question,
            top_k=1
        )

        if not results:
            return "I could not find relevant information in the documents."

        best_result = results[0]

        # Step 2: Get the text from the retrieved chunk
        text = best_result["content"]

        # Step 3: Split the chunk into sentences
        sentences = [
            sentence.strip()
            for sentence in text.split(".")
            if sentence.strip()
        ]

        if not sentences:
            return (
                f"Source: {best_result['filename']}\n\n"
                f"{text}"
            )

        # Step 4: Create embeddings for the question and sentences
        question_embedding = embedding_model.encode(
            question,
            normalize_embeddings=True
        )

        sentence_embeddings = embedding_model.encode(
            sentences,
            normalize_embeddings=True
        )

        # Step 5: Calculate similarity
        similarities = np.dot(
            sentence_embeddings,
            question_embedding
        )

        # Step 6: Find the most relevant sentence
        best_index = int(
            np.argmax(similarities)
        )

        best_sentence = sentences[best_index]

        # Step 7: Return only the relevant sentence
        return (
            f"{best_sentence}.\n\n"
            f"Source: {best_result['filename']}"
        )