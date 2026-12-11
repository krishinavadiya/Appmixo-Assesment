from app.ingestion.chunker import chunk_document

def test_code_block_is_atomic():
    code="kind: Pod\n" * 300
    doc={"url":"https://example.com","title":"Docs","content_hash":"x",
         "sections":[{"heading":"Example","blocks":[{"type":"code","text":code}]}]}
    chunks=chunk_document(doc,max_chars=100)
    assert len(chunks)==1
    assert code in chunks[0]["text"]
