"""Ask in the terminal: python ask.py "How long is the induction program?" """
import sys

from assistant.qa import Assistant

if __name__ == "__main__":
    question = " ".join(sys.argv[1:]) or input("Your question: ")
    result = Assistant().ask(question)
    print("\n" + result["answer"])
    for p in result["passages"]:
        if p["cited"]:
            source = "Table facts from PDF page" if p["is_card"] else "PDF page"
            print(f"\n[{p['number']}] {source} {', '.join(map(str, p['pages']))}\n{p['text'][:400]}")
    print(f"\nAnswered in {result['seconds']} s, on this computer.")
