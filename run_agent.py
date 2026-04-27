#!/usr/bin/env python3
"""
Interactive CLI to run the Payment Collection Agent.
Usage: python run_agent.py
"""

from agent import Agent


def main():
    print("=" * 60)
    print("   Payment Collection Agent — Interactive Mode")
    print("   Type 'quit' or 'exit' to end the session.")
    print("=" * 60)
    print()

    agent = Agent()

    # Kick off the conversation
    opening = agent.next("Hi")
    print(f"Agent: {opening['message']}\n")

    while True:
        try:
            user_input = input("You: ").strip()
        except (EOFError, KeyboardInterrupt):
            print("\nSession interrupted. Goodbye!")
            break

        if user_input.lower() in ("quit", "exit", "bye"):
            print("Agent: Thank you for using our payment service. Goodbye!")
            break

        if not user_input:
            continue

        response = agent.next(user_input)
        print(f"\nAgent: {response['message']}\n")


if __name__ == "__main__":
    main()
