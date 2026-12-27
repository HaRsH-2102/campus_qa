"""Ask in the terminal: python ask.py "How long is the induction program?" """
import sys

from assistant.qa import Assistant

if __name__ == "__main__":
    question = " ".join(sys.argv[1:]) or input("Your question: ")
    result = Assistant().ask(question)
    print("\n" + result["answer"])
    for p in result["passages"]:
        if p["cited"]:
            print(f"\n[{p['number']}] PDF page {p['page']} (printed page {p['printed']})\n{p['text'][:400]}...")
    print(f"\nAnswered in {result['seconds']} s, on this computer.")
