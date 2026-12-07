
import re
from langchain_core.tools import tool


def convert_percentage(expression: str) -> str:
    # Handle: "15 percent of 800" or "15% of 800"
    expression = re.sub(
        r"(\d+(?:\.\d+)?)\s*(?:percent|per cent|%)\s+of\s+(\d+(?:\.\d+)?)",
        r"(\1 / 100 * \2)",
        expression,
        flags=re.IGNORECASE
    )

    # Handle remaining percentages: "50000 * 2%"
    expression = re.sub(
        r"(\d+(?:\.\d+)?)\s*%",
        r"(\1 / 100)",
        expression
    )

    return expression


@tool
def calculator(expression: str) -> str:
    """
    Use this tool for mathematical calculations.

    Supports:
    - 25 + 25
    - 100 / 5
    - 10 * 20
    - (50 + 10) * 2
    - 50000 * 2%
    - 15 percent of 800
    - 15% of 800
    """

    try:
        expression = convert_percentage(expression)

        # Allow only basic arithmetic characters and digits.
        if not re.fullmatch(r"[0-9\s.+\-*/()%]+", expression):
            return "Calculation error: unsupported expression."

        result = eval(
            expression,
            {"__builtins__": {}},
            {}
        )

        return str(result)

    except Exception as e:
        return f"Calculation error: {str(e)}"