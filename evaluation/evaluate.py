import json
from pathlib import Path
from app.config import TOP_K
from app.retrieval.vector_store import search_chunks
from app.services.rag_service import answer_question

def run():
    cases=json.loads(Path("evaluation/questions.json").read_text(encoding="utf-8"))
    ret_ok=ret_n=ref_ok=ref_n=0
    failures=[]
    for case in cases:
        q=case["question"]; result=answer_question(q)
        if case["expected_refusal"]:
            ref_n+=1
            if result["refused"]: ref_ok+=1
            else: failures.append({"question":q,"failure":"Expected refusal"})
            continue
        ret_n+=1
        hits=search_chunks(q,TOP_K)
        source=case.get("expected_source_contains")
        source_ok=bool(hits) and (not source or any(source in h["source_url"] for h in hits))
        keyword_ok=all(k.lower() in result["answer"].lower() for k in case.get("expected_keywords",[]))
        if not result["refused"] and source_ok: ret_ok+=1
        else: failures.append({"question":q,"failure":"Relevant source missing or refused","retrieved":[h["source_url"] for h in hits]})
        if not keyword_ok: failures.append({"question":q,"failure":"Expected answer keywords missing"})
    print(f"Retrieval/source accuracy: {ret_ok}/{ret_n} ({ret_ok/ret_n:.1%})" if ret_n else "No in-scope examples")
    print(f"Correct refusals: {ref_ok}/{ref_n} ({ref_ok/ref_n:.1%})" if ref_n else "No out-of-scope examples")
    print("Failures:",json.dumps(failures,indent=2))
if __name__=="__main__": run()
