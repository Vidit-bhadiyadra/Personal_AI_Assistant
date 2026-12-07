from tools.document_search import document_search


def main():

    print("=" * 50)
    print("Document Search Test")
    print("=" * 50)

    query = input("Question: ")

    result = document_search.invoke({
        "query": query
    })

    print()
    print("Result:")
    print(result)


if __name__ == "__main__":
    main()