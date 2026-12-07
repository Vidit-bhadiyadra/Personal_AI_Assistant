
from agent.router import SemanticRouter


def main():

    router = SemanticRouter()

    test_questions = [
        "250 multiplied by 5",
        "Is it raining in Surat?",
        "Find recent FastAPI tutorials online",
        "Find customer Vidit",
        "What training must new employees complete?",
        "Tell me about something",
    ]

    for question in test_questions:

        result = router.choose_route(question)

        print("\n" + "=" * 60)
        print("Question:", question)
        print("Selected route:", result["route"])
        print("Best score:", round(result["score"], 3))
        print(
            "Second-best score:",
            round(result["second_score"], 3)
        )
        print("Reason:", result["reason"])


if __name__ == "__main__":
    main()
