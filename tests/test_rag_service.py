from app.services import rag_service


def test_llm_refusal_sets_refused_true_and_clears_sources(monkeypatch):
    hits = [{
        "text": "Pods are the smallest deployable units.",
        "distance": 0.45,
        "source_url": "https://example.com/pods",
        "page_title": "Pods",
        "heading": "Overview",
    }]
    monkeypatch.setattr(rag_service, "search_chunks", lambda q, k: hits)
    monkeypatch.setattr(rag_service, "generate_answer", lambda q, h: "The indexed documentation does not cover this question.")

    res = rag_service.answer_question("What is a StatefulSet?")
    assert res["refused"] is True
    assert res["sources"] == []
    assert res["refusal_reason"]


def test_sources_filtered_to_cited_indices(monkeypatch):
    hits = [
        {"text": "Pod text", "distance": 0.2, "source_url": "https://example.com/pods", "page_title": "Pods", "heading": "Pods"},
        {"text": "Other text", "distance": 0.3, "source_url": "https://example.com/other", "page_title": "Other", "heading": "Other"},
    ]
    monkeypatch.setattr(rag_service, "search_chunks", lambda q, k: hits)
    monkeypatch.setattr(rag_service, "generate_answer", lambda q, h: "A Pod runs containers [Source 1].")

    res = rag_service.answer_question("What is a Pod?")
    assert res["refused"] is False
    assert res["sources"] == [{"page": "Pods", "section": "Pods", "url": "https://example.com/pods"}]
