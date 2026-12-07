from ddgs import DDGS
from langchain_core.tools import tool


@tool
def search(query: str) -> str:
    """
    Search the internet for information.
    """

    try:

        results = DDGS().text(
            query,
            max_results=5
        )

        if not results:
            return "No search results found."

        output = []

        for result in results:

            title = result.get("title", "")
            body = result.get("body", "")
            href = result.get("href", "")

            output.append(
                f"Title: {title}\n"
                f"Summary: {body}\n"
                f"URL: {href}"
            )

        return "\n\n".join(output)

    except Exception as e:

        return f"Search error: {str(e)}"