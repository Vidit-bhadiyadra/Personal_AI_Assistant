from agent.agent import PersonalAgent

def main():

    agent = PersonalAgent()

    print("==== Personal AI Assistant ====")
    print("Type 'exit' to quit.")

    while True:

        user_input = input("You: ")

        if user_input.lower() == "exit":
            print("Assistant: Goodbye!")
            break

        if not user_input.strip():
            continue

        try:

            response = agent.run(
                user_input,
            )

            print()
            print("Assistant:", response)
            print()

        except Exception as e:

            print()
            print("Assistant: Something went wrong.")
            print("Error:", str(e))
            print()

if __name__ == "__main__":
    main()