from fastapi import FastAPI
from app.api.routes import router
app=FastAPI(title="AppMixo Kubernetes Documentation RAG",version="1.0.0")
app.include_router(router)
@app.get("/health")
def health(): return {"status":"ok"}
@app.get("/")
def root(): return {"message":"POST a question to /ask. API docs: /docs"}
