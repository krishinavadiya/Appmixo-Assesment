import re
from app.config import TOP_K
from app.retrieval.vector_store import search_chunks
from app.services.refusal import should_refuse
from app.services.llm_service import generate_answer

_REFUSAL_PATTERNS = (
    "documentation does not cover",
    "excerpts do not contain enough evidence",
    "excerpts do not cover",
    "not covered in the supplied",
    "not covered by the supplied",
    "cannot answer this from the",
)

def _is_llm_refusal(answer: str) -> bool:
    lowered = answer.lower()
    return any(p in lowered for p in _REFUSAL_PATTERNS)

def _collect_sources(answer: str, hits: list[dict]) -> list[dict]:
    cited_indices = [
        int(idx) - 1
        for idx in re.findall(r"\[Source\s+(\d+)\]", answer)
        if 1 <= int(idx) <= len(hits)
    ]
    selected = [hits[i] for i in cited_indices] if cited_indices else hits
    sources, seen = [], set()
    for h in selected:
        key = (h["source_url"], h["heading"])
        if key not in seen:
            seen.add(key)
            sources.append({"page": h["page_title"], "section": h["heading"], "url": h["source_url"]})
    return sources

def answer_question(question):
    hits = search_chunks(question, TOP_K)
    refused, reason = should_refuse(hits)
    if refused:
        return {"answer":"I can't answer this from the indexed Kubernetes documentation.",
                "refused":True,"refusal_reason":reason,"sources":[]}
    answer = generate_answer(question, hits)
    if _is_llm_refusal(answer):
        return {"answer": answer, "refused": True,
                "refusal_reason": "Retrieved excerpts did not contain sufficient evidence to answer the question.",
                "sources": []}
    return {"answer": answer, "refused": False, "refusal_reason": None, "sources": _collect_sources(answer, hits)}
