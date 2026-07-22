import os
import uuid
import shutil

from dotenv import load_dotenv
from fastapi import FastAPI, UploadFile, File, Form, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from .pdf_ingest import ingest_pdf
from .vectorstore import store
from .knowledge_graph import graph
from . import rag

ROOT_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
load_dotenv(os.path.join(ROOT_DIR, ".env"))

STORAGE_DIR = os.path.join(os.path.dirname(__file__), "..", "storage", "pdfs")
os.makedirs(STORAGE_DIR, exist_ok=True)

app = FastAPI(title="Plant Brain API")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

app.mount("/files", StaticFiles(directory=STORAGE_DIR), name="files")

# doc_id -> {title, filename, pages}
DOCUMENTS: dict[str, dict] = {}


class AskRequest(BaseModel):
    question: str
    persona: str = "general"


@app.get("/api/health")
def health():
    stats = store.stats()
    return {"status": "ok", "documents_count": len(DOCUMENTS), **stats}


@app.post("/api/documents")
async def upload_document(file: UploadFile = File(...), title: str | None = Form(None)):
    if not file.filename.lower().endswith(".pdf"):
        raise HTTPException(400, "Only PDF files are supported in this prototype.")

    doc_id = str(uuid.uuid4())
    dest_path = os.path.join(STORAGE_DIR, f"{doc_id}.pdf")
    with open(dest_path, "wb") as f:
        shutil.copyfileobj(file.file, f)

    doc_title = title or file.filename

    chunks = ingest_pdf(dest_path, doc_id=doc_id, doc_title=doc_title)
    if not chunks:
        os.remove(dest_path)
        raise HTTPException(
            422,
            "No extractable text found in this PDF. Scanned image-only PDFs need an "
            "OCR pass (e.g. pytesseract) before chunking -- not wired up in this prototype.",
        )

    store.add(chunks)
    full_text = " ".join(c.text for c in chunks)
    entities = graph.ingest_document(doc_id, doc_title, full_text)

    DOCUMENTS[doc_id] = {
        "id": doc_id,
        "title": doc_title,
        "filename": file.filename,
        "pages": max(c.page for c in chunks),
        "chunks": len(chunks),
    }

    return {"document": DOCUMENTS[doc_id], "entities_found": entities}


@app.get("/api/documents")
def list_documents():
    return {
        "documents": list(DOCUMENTS.values()),
        "documents_count": len(DOCUMENTS),
        **store.stats(),
    }


@app.delete("/api/documents/{doc_id}")
def delete_document(doc_id: str):
    if doc_id not in DOCUMENTS:
        raise HTTPException(404, "Document not found.")
    store.remove_doc(doc_id)
    graph.remove_document(doc_id)
    path = os.path.join(STORAGE_DIR, f"{doc_id}.pdf")
    if os.path.exists(path):
        os.remove(path)
    del DOCUMENTS[doc_id]
    return {"deleted": doc_id}


@app.get("/api/graph")
def get_graph():
    return graph.to_json()


@app.post("/api/ask")
async def ask(req: AskRequest):
    return await rag.answer_question(req.question, persona=req.persona)
