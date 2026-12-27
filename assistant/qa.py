"""Puts it together: search the document, ask the model, return the answer with its pages."""
import re
import time
from pathlib import Path

from .document import read_labelled_passages, read_pages, read_passages
from .engine import ChatModel, EmbeddingModel
from .facts import conflict, load_cards, plain_question
from .search import KeywordSearch, MeaningSearch, merge

DOCUMENT = Path(__file__).resolve().parent.parent / "data" / "aicte_btech_ai_ds.pdf"
NOT_FOUND = "This is not in the document."

# "cite_first" is the first version, kept so the before/after test can be repeated.
CITE_FIRST = f"""You answer questions about one document, using only the numbered passages given to you.
- Put the number of the passage you used in square brackets after each fact, like [2].
- Keep the answer to one to three short sentences.
- If two passages disagree, say so and give both versions.
- If the passages do not contain the answer, reply exactly: {NOT_FOUND}
- Never use outside knowledge and never guess a number, name or date."""

QUOTE_FIRST = f"""You answer questions about one document, using only the numbered passages given to you.
Reply in exactly this form:
Quote [passage number]: "the exact words or table row, copied from that passage, that settle the question"
Answer: one to three short, complete sentences that answer the question.

Rules:
- Use a second Quote line only if you need a second passage. If two passages disagree, quote both and say in the answer that the document is inconsistent.
- For yes or no questions, start the answer with Yes or No.
- For a range table, pick the row whose range contains the number asked about.
- The quote must be about the exact thing in the question. A rule or number about something else is not an answer.
- If the passages do not state the answer, reply only: {NOT_FOUND}
- Never use outside knowledge and never guess a number, name or date."""

# A grammar is a template the model cannot leave: either the refusal, or one or two quotes and then an answer.
QUOTE_FIRST_SHAPE = f'''
root   ::= "{NOT_FOUND}" | quote quote? "Answer: " [^\\n]+
quote  ::= "Quote [" [1-9] "]: \\"" [^"\\n]+ "\\"\\n"
'''

# The second look: a separate, short question about the answer just given.
SECOND_LOOK = """You check answers. You get a question, the lines quoted from a document, and an answer.
Reply in exactly this form:
The question asks for: a few words
The lines state: a few words
Same thing: yes or no

Say no when the lines are about a different thing, such as an exam rule when the question is about fees, timing or something else."""
SECOND_LOOK_SHAPE = '''
root ::= "The question asks for: " [^\\n]+ "\\nThe lines state: " [^\\n]+ "\\nSame thing: " ("yes" | "no")
'''

PROMPTS = {"cite_first": (CITE_FIRST, None), "quote_first": (QUOTE_FIRST, QUOTE_FIRST_SHAPE)}
ASKS_IF_CONSISTENT = re.compile(r"consisten|agree|contradict|conflict", re.I)
REFUSAL = re.compile(r"\bnot (?:in|given in|stated in|specified in|mentioned in|found in|provided in) the "
                     r"(?:document|passages?)", re.I)


def where(passage):
    """How a passage is introduced to the model."""
    if passage.pages:
        return "facts collected from the tables on page " + ", ".join(map(str, passage.pages))
    return f"page {passage.page}" + (f", {passage.label}" if passage.label else "")


def plain(text):
    """Lower case letters and digits only, so line breaks and punctuation do not matter."""
    return re.sub(r"[^a-z0-9]", "", text.lower())


def read_reply(reply, found, fix_numbers=True):
    """Splits a quote-first reply into the answer and its quotes, and checks every quote against the page."""
    quotes = []
    for number, words in re.findall(r"Quote\s*\[?(\d+)\]?\s*:\s*(.+)", reply):
        number, words = int(number), words.replace("\\n", " ").strip().strip('"\u201c\u201d')
        if 1 <= number <= len(found) and plain(words):
            homes = [n for n, p in enumerate(found, 1) if plain(words) in plain(p.text)]
            if fix_numbers and homes and number not in homes:
                number = homes[0]  # right words, wrong passage number
            quotes.append({"number": number, "words": words, "verified": number in homes})
    answer = reply.split("Answer:", 1)[1].strip() if "Answer:" in reply else reply.strip()
    return answer, quotes


class Assistant:
    def __init__(self, search="keyword", prompt="quote_first", passages_shown=5, improved=True, cpu_only=False):
        self.improved = improved
        if improved:
            pages = read_pages(DOCUMENT)
            self.passages = read_labelled_passages(pages)
            self.cards = load_cards({page: text for page, (_, text) in pages.items()})
        else:
            self.passages = read_passages(DOCUMENT)
        self.search, self.prompt, self.passages_shown = search, prompt, passages_shown
        texts = [f"{p.label}\n{p.text}" if p.label else p.text for p in self.passages]
        self.keyword = KeywordSearch(texts)
        self.embedder = None
        if search != "keyword":
            self.embedder = EmbeddingModel()
            self.meaning = MeaningSearch(self.embedder.embed(texts), self.embedder.embed)
        self.chat = ChatModel(cpu_only)

    def find(self, question):
        if self.search == "keyword":
            order = self.keyword.rank(question)
        elif self.search == "meaning":
            order = self.meaning.rank(question)
        else:
            order = merge([self.keyword.rank(question)[:30], self.meaning.rank(question)[:30]])
        found = [self.passages[i] for i in order[:self.passages_shown]]
        if self.improved:
            found = self.cards.find(question) + found
        return found

    def second_look(self, question, quotes, answer):
        lines = "\n".join(q["words"] for q in quotes)
        reply = self.chat.reply(SECOND_LOOK, f"Question: {question}\n\nQuoted lines:\n{lines}\n\nAnswer: {answer}",
                                SECOND_LOOK_SHAPE)
        return reply.endswith("yes"), reply

    def ask(self, question):
        started, asked = time.perf_counter(), question
        if self.improved:
            question = plain_question(question)
        found = self.find(question)
        clash = [(card, conflict(card)) for card in self.cards.about if conflict(card)] if self.improved else []
        if clash and ASKS_IF_CONSISTENT.search(question):
            answer = "No, the document does not agree with itself. " + " ".join(
                f"{card.label.removeprefix('Course ')}: {text}." for card, text in clash)
            return self.answer_by_code(asked, answer, [card for card, _ in clash], found, started)
        if self.improved and self.cards.answer:
            answer, card = self.cards.answer
            return self.answer_by_code(asked, answer + self.note(clash), [card], found, started)

        listing = "\n\n".join(f"[{n}] ({where(p)})\n{p.text}" for n, p in enumerate(found, 1))
        rules, shape = PROMPTS[self.prompt]
        reply = self.chat.reply(rules, f"Passages:\n{listing}\n\nQuestion: {question}", shape)
        answer, quotes = read_reply(reply, found, self.improved)
        cited = {q["number"] for q in quotes} | {int(n) for n in re.findall(r"\[(\d+)\]", answer)}
        refused, second_look = bool(REFUSAL.search(answer)), ""
        withdrawn = False
        if self.improved and not refused:
            supported, second_look = self.second_look(question, quotes, answer)
            if not supported:
                answer, refused, withdrawn = NOT_FOUND, True, True
            elif clash and re.search("credit|semester", question, re.I):
                answer += self.note(clash)
        return self.result(asked, answer, refused, quotes, found, cited, started,
                           raw=reply, withdrawn=withdrawn, second_look=second_look)

    @staticmethod
    def note(clash):
        differences = "; ".join(text for _, text in clash)
        return f" Note: the document does not agree with itself here ({differences})." if clash else ""

    def answer_by_code(self, question, answer, cards, found, started):
        """The tables or the pass rule settle this question, and code compares numbers more reliably than the model."""
        numbers = [found.index(card) + 1 for card in cards]
        quotes = [{"number": n, "words": found[n - 1].text.splitlines()[1], "verified": True} for n in numbers]
        return self.result(question, answer, False, quotes, found, set(numbers), started, by_code=True)

    def result(self, question, answer, refused, quotes, found, cited, started, raw="", withdrawn=False,
               second_look="", by_code=False):
        return {
            "question": question, "answer": answer, "refused": refused, "quotes": quotes, "raw": raw,
            "withdrawn": withdrawn, "second_look": second_look, "by_code": by_code,
            "quotes_ok": bool(quotes) and all(q["verified"] for q in quotes),
            "seconds": round(time.perf_counter() - started, 2),
            "passages": [{"number": n, "page": p.page, "printed": p.printed, "text": p.text, "label": p.label,
                          "pages": p.pages or [p.page], "is_card": bool(p.pages), "cited": n in cited}
                         for n, p in enumerate(found, 1)],
        }

    def memory_mb(self):
        return self.chat.memory_mb() + (self.embedder.memory_mb() if self.embedder else 0)
