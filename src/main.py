"""
main.py - command-line chat with Horizon Assistant.
Run from the project root:  python src/main.py
"""

import sys
import uuid

from agent import ask, build_agent

EXIT_WORDS = {"exit", "quit", "q", "خروج"}


def main():
    # Make Arabic print and read correctly in the Windows terminal.
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stdin.reconfigure(encoding="utf-8")

    agent = build_agent()
    thread_id = str(uuid.uuid4())     # one conversation per run

    print("Horizon Assistant | مساعد هورايزن")
    print("Type 'exit' to quit | اكتب 'خروج' للخروج\n")

    while True:
        question = input("You: ").strip()
        if not question:
            continue
        if question.lower() in EXIT_WORDS:
            print("Goodbye! | مع السلامة")
            break
        try:
            reply = ask(agent, question, thread_id)
            print(f"\nAssistant: {reply}\n")
        except Exception as e:
            print(f"\nSomething went wrong: {e}\n")


if __name__ == "__main__":
    main()