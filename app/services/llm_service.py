from openai import OpenAI, OpenAIError
from app.config import OPENAI_API_KEY, OPENAI_BASE_URL, OPENAI_MODEL

SYSTEM = """Answer using ONLY the supplied documentation excerpts. Do not use prior knowledge.
If the excerpts do not contain enough evidence, reply ONLY with: "The indexed documentation does not cover this question."
Do not invent facts or sources. Cite factual claims as [Source 1], [Source 2], matching supplied excerpts."""

def generate_answer(question, hits):
    if not OPENAI_API_KEY or OPENAI_API_KEY == "replace_me":
        raise RuntimeError("OPENAI_API_KEY is not configured.")
    context = "\n\n".join(f"[Source {i+1}] {h['source_url']} | {h['heading']}\n{h['text']}" for i,h in enumerate(hits))
    client = OpenAI(api_key=OPENAI_API_KEY, base_url=OPENAI_BASE_URL or None)
    try:
        response = client.chat.completions.create(
            model=OPENAI_MODEL, temperature=0,
            messages=[{"role":"system","content":SYSTEM},
                      {"role":"user","content":f"Question: {question}\n\nExcerpts:\n{context}"}])
    except OpenAIError as exc:
        raise RuntimeError(f"LLM request failed: {exc}") from exc
    answer = response.choices[0].message.content
    if not answer: raise RuntimeError("LLM returned an empty response.")
    return answer
