import asyncio
import sys
import logging
from dotenv import load_dotenv
from agent.graph import Graph

load_dotenv(override=True)
logging.getLogger("langchain_google_genai").setLevel(logging.ERROR)


def main() -> None:
    graph = Graph()

    print("Jira And Github assistant ready. Type quit or exit to end.\n")

    while True:
        user_input = input("Ask your question here: ").strip()

        if not user_input:
            print("Please enter a question, or type quit/exit to leave.\n")
            continue

        if user_input.lower() in ("quit", "exit"):
            print("Goodbye!")
            break

        asyncio.run(graph.stream(user_input))
        print()


if __name__ == "__main__":
    main()
