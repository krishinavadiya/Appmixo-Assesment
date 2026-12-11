import json
from pathlib import Path
from app.ingestion.chunker import chunk_document
from app.retrieval.vector_store import index_documents

def run_indexing(folder="data/scraped"):
    docs=[]
    for path in Path(folder).glob("*.json"):
        doc=json.loads(path.read_text(encoding="utf-8"))
        doc["chunks"]=chunk_document(doc)
        docs.append(doc)
    return index_documents(docs)

if __name__=="__main__": print(run_indexing())
