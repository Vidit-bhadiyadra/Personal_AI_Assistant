import os

import numpy as np
from sentence_transformers import SentenceTransformer
from langchain_core.tools import tool
from pypdf import PdfReader
from docx import Document


DOCUMENTS_FOLDER = "data/documents"


# Local embedding model
embedding_model = SentenceTransformer(
    "all-MiniLM-L6-v2"
)


def load_documents():

    documents = []

    if not os.path.exists(DOCUMENTS_FOLDER):
        return documents

    for filename in os.listdir(DOCUMENTS_FOLDER):

        filepath = os.path.join(
            DOCUMENTS_FOLDER,
            filename
        )

        if not os.path.isfile(filepath):
            continue

        # --------------------------------
        # TXT FILE
        # --------------------------------

        if filename.lower().endswith(".txt"):

            with open(
                filepath,
                "r",
                encoding="utf-8"
            ) as file:

                content = file.read()

            documents.append({
                "filename": filename,
                "content": content
            })

        # --------------------------------
        # PDF FILE
        # --------------------------------

        elif filename.lower().endswith(".pdf"):

            try:

                reader = PdfReader(filepath)

                pages = []

                for page in reader.pages:

                    text = page.extract_text()

                    if text:
                        pages.append(text)

                content = "\n".join(pages)

                if content.strip():

                    documents.append({
                        "filename": filename,
                        "content": content
                    })

            except Exception as e:

                print(
                    f"Could not read PDF {filename}: {e}"
                )

        # --------------------------------
        # DOCX FILE
        # --------------------------------

        elif filename.lower().endswith(".docx"):

            try:

                document = Document(filepath)

                paragraphs = []

                for paragraph in document.paragraphs:

                    text = paragraph.text.strip()

                    if text:
                        paragraphs.append(text)

                content = "\n".join(paragraphs)

                if content.strip():

                    documents.append({
                        "filename": filename,
                        "content": content
                    })

            except Exception as e:

                print(
                    f"Could not read DOCX {filename}: {e}"
                )

    return documents


def split_into_chunks(
    text,
    chunk_size=500,
    overlap=100
):

    words = text.split()

    chunks = []

    start = 0

    while start < len(words):

        end = start + chunk_size

        chunk = " ".join(
            words[start:end]
        )

        chunks.append(chunk)

        if end >= len(words):
            break

        start = end - overlap

    return chunks


def create_chunks():

    documents = load_documents()

    chunks = []

    for document in documents:

        document_chunks = split_into_chunks(
            document["content"]
        )

        for chunk in document_chunks:

            chunks.append({
                "filename": document["filename"],
                "content": chunk
            })

    return chunks


def find_relevant_chunks(
    query,
    top_k=3
):

    chunks = create_chunks()

    if not chunks:
        return []

    chunk_texts = [
        chunk["content"]
        for chunk in chunks
    ]

    query_embedding = embedding_model.encode(
        query,
        normalize_embeddings=True
    )

    chunk_embeddings = embedding_model.encode(
        chunk_texts,
        normalize_embeddings=True
    )

    similarities = np.dot(
        chunk_embeddings,
        query_embedding
    )

    ranked_indexes = np.argsort(
        similarities
    )[::-1]

    results = []

    for index in ranked_indexes[:top_k]:

        results.append({
            "filename": chunks[index]["filename"],
            "content": chunks[index]["content"],
            "score": float(
                similarities[index]
            )
        })

    return results


@tool
def document_search(query: str) -> str:
    """
    Search TXT and PDF documents using
    semantic embeddings.
    """

    results = find_relevant_chunks(
        query
    )

    if not results:
        return "No documents found."

    output = []

    for result in results:

        output.append(
            f"Document: {result['filename']}\n"
            f"Relevance: {result['score']:.3f}\n"
            f"Content:\n{result['content']}"
        )

    return "\n\n".join(output)