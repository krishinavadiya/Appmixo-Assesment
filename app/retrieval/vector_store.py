import chromadb
from app.config import CHROMA_PATH, COLLECTION_NAME
from app.retrieval.embeddings import embed_texts
_client = _collection = None

def collection():
    global _client, _collection
    if _collection is None:
        try:
            _client = chromadb.PersistentClient(path=CHROMA_PATH)
            _collection = _client.get_or_create_collection(COLLECTION_NAME, metadata={"hnsw:space":"cosine"})
        except Exception as exc:
            raise RuntimeError(f"Vector store unavailable: {exc}") from exc
    return _collection

def index_documents(docs):
    col, stats = collection(), {"added":0,"unchanged":0,"replaced_old_chunks":0}
    for doc in docs:
        chunks = doc.get("chunks",[])
        old = col.get(where={"source_url":doc["url"]}, include=["metadatas"])
        hashes = {m.get("content_hash") for m in old.get("metadatas",[])}
        if old["ids"] and hashes == {doc.get("content_hash","")}:
            stats["unchanged"] += len(old["ids"]); continue
        if old["ids"]:
            col.delete(where={"source_url":doc["url"]})
            stats["replaced_old_chunks"] += len(old["ids"])
        if not chunks: continue
        ids = [f'{doc["url"]}::{i}' for i in range(len(chunks))]
        texts = [c["text"] for c in chunks]
        metas = [{"source_url":c["source_url"],"page_title":c["page_title"],
                  "heading":c["heading"],"content_hash":c["content_hash"]} for c in chunks]
        col.add(ids=ids, documents=texts, embeddings=embed_texts(texts), metadatas=metas)
        stats["added"] += len(ids)
    stats["total_chunks"] = col.count()
    return stats

def search_chunks(question, top_k=5):
    col = collection()
    try:
        count = col.count()
        if count == 0:
            return []
        result = col.query(query_embeddings=embed_texts([question]), n_results=min(top_k, count))
    except Exception as exc:
        raise RuntimeError(f"Vector store search failed: {exc}") from exc
    return [{"text":result["documents"][0][i],"distance":result["distances"][0][i],
             **result["metadatas"][0][i]} for i in range(len(result["documents"][0]))]
