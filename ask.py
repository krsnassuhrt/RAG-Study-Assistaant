import os
import sys
import re

from openai import OpenAI, RateLimitError
from index import search

BASE_URL = "https://api.groq.com/openai/v1"
API_KEY_ENV = "GROQ_API_KEY"
MODEL = "openai/gpt-oss-120b"

K = 8
MAX_TOKENS = 1500
MIN_SCORE = 0.15
REFUSAL = "I could not find this in the provided material."

SYSTEM = (
    "You answer questions using ONLY the numbered sources provided. Rules: "
    "1) End every sentence with a citation in plain square brackets, like [1] or [2]. "
    "2) Never add facts that are not in the sources, even if you know them. "
    "3) If the sources cover only part of the question, answer that part and "
    "state which part is not covered. "
    "4) Use only terms and facts that appear in the sources. Do not draw "
    "conclusions the sources do not state. "
     "5) If you cannot point to a specific source for a claim, leave the claim out. "
    "Do not describe how something compares unless a source states the comparison. "
    "6) If the sources do not contain the answer at all, reply exactly: "
    f"'{REFUSAL}'"
)

client = OpenAI(api_key=os.environ[API_KEY_ENV], base_url=BASE_URL)


def build_prompt(question, results) -> str:
    """results is a list of (score, chunk) tuples from search()"""
    s = ""
    for num, (score,chunk)  in enumerate(results, 1) :
        pg = chunk["page"]
        file = chunk["file"]
        txt = chunk["text"]
        s  += f"[{num}] ({file},p.{pg}): {txt}\n\n"

    s += f"Question: {question}"
    return s



def call_llm(system, prompt) -> str:
    # TODO 5 (optional, after it works): wrap the call in try/except and
    #   return a friendly message if you hit a rate limit.
    try:
        response = client.chat.completions.create(
            messages= [{"role": "system", "content": system},{"role": "user", "content":prompt}],
            model = MODEL,
            max_tokens=MAX_TOKENS,
            temperature=0,
        )
    except:
        return "The free-tier rate limit was reached. Please wait a minute and try again"
    return response.choices[0].message.content or ""



def ask(question, k=K):
    results = search(question, k=k)

    if not results or results[0][0] < MIN_SCORE :
        return REFUSAL, results

    prompt = build_prompt(question, results)
    answer = call_llm(SYSTEM, prompt)
    answer = normalize_citations(answer)
    if not answer.strip():
        answer = "The model returned an empty answer. Please try again"
    return answer, results


def normalize_citations(answer):
    return re.sub(r"【(\d+)】", r"[\1]", answer)


def cited_sources(answer, results):
    """Return (number, score, chunk) only for sources the answer actually cites."""
    cited = set()
    for group in re.findall(r"\[([\d,\s]+)\]", answer):    # matches [1] and [1, 2]
        cited.update(int(n) for n in group.split(",") if n.strip())
    return [
        (n, score, chunk)
        for n, (score, chunk) in enumerate(results, 1)
        if n in cited
    ]

if __name__ == "__main__":
    question = " ".join(sys.argv[1:]) or input("Question: ")
    answer, results = ask(question)

    print("\n" + answer + "\n")
    sources = cited_sources(answer,results)
    if sources:
        print("Sources:")
        for n, score, chunk in sources:
            print(f"[{n}] {chunk['file']}, p.{chunk['page']} (score {score:.3f})")
