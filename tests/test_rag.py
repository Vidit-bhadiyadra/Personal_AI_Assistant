from agent.rag import RAG


def main():

    print("=" * 50)
    print("RAG Test")
    print("=" * 50)

    rag = RAG()

    question = input("Question: ")

    answer = rag.answer(
        question
    )

    print()
    print("Answer:")
    print(answer)


if __name__ == "__main__":
    main()