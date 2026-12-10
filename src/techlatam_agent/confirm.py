"""Terminal prompts. Every answer other than an explicit yes is no (constitution IV)."""

import sys


def ask(question: str) -> bool:
    """Asks a y/N question on the terminal. No terminal, end of input or Ctrl-C all mean no."""
    if not sys.stdin.isatty():
        print(f"{question} [y/N] no (not a terminal: nothing is confirmed)")
        return False
    try:
        answer = input(f"{question} [y/N] ")
    except (EOFError, KeyboardInterrupt):
        print()
        return False
    return answer.strip().lower() in ("y", "yes")


def ask_text(prompt: str) -> str:
    """Asks for a line of text. No terminal, end of input or Ctrl-C all mean an empty answer."""
    if not sys.stdin.isatty():
        print(f"{prompt} (not a terminal: no answer)")
        return ""
    try:
        return input(f"{prompt} ").strip()
    except (EOFError, KeyboardInterrupt):
        print()
        return ""
