"""
RAG orchestration: retrieves relevant chunks from the vector store, optionally
expands context using the knowledge graph, and calls the Anthropic API with a
persona-specific system prompt. Citations are grounded dynamically -- the
model is instructed to tag claims with the exact chunk id it used, and we
resolve those ids back to {doc_title, page} ourselves in code, so citations
can never be hallucinated page numbers.
"""
import os
import re
import httpx

from .vectorstore import store
from .knowledge_graph import graph

ANTHROPIC_API_KEY = os.environ.get("ANTHROPIC_API_KEY", "")
ANTHROPIC_URL = "https://api.anthropic.com/v1/messages"
MODEL = os.environ.get("ANTHROPIC_MODEL", "claude-sonnet-5")

PERSONAS = {
    "general": (
        "You are a plant knowledge copilot for field engineers and technicians. "
        "Answer clearly and concisely."
    ),
    "maint": (
        "You are a maintenance and root-cause-analysis agent. Focus on failure "
        "history, patterns across work orders and inspections, and a root-cause "
        "hypothesis with a recommended next action."
    ),
    "compliance": (
        "You are a compliance intelligence agent. Compare the documented state "
        "against any standards or procedures in context, and clearly flag gaps "
        "with a severity (low/medium/high)."
    ),
}


def _build_context_block(results) -> str:
    blocks = []
    for r in results:
        c = r.chunk
        blocks.append(f"[chunk_id: {c.id} | doc: {c.doc_title} | page: {c.page}]\n{c.text}")
    return "\n\n".join(blocks)


def _resolve_citations(answer: str, results) -> str:
    """Replaces [[cite:CHUNK_ID]] tags the model emits with human-readable,
    page-accurate citations resolved from our own chunk metadata (never
    trusting the model's own claim about the page number)."""
    by_id = {r.chunk.id: r.chunk for r in results}

    def _sub(match):
        chunk_id = match.group(1)
        c = by_id.get(chunk_id)
        if not c:
            return ""
        return f'<cite data-doc="{c.doc_title}" data-page="{c.page}">{c.doc_title}, p.{c.page}</cite>'

    return re.sub(r"\[\[cite:([a-zA-Z0-9\-]+)\]\]", _sub, answer)


def _build_citations(results) -> list[dict]:
    return [
        {"chunk_id": r.chunk.id, "doc": r.chunk.doc_title, "page": r.chunk.page}
        for r in results
    ]


async def answer_question(question: str, persona: str = "general", top_k: int = 6):
    results = store.search(question, top_k=top_k)

    if not results:
        return {
            "answer": "No ingested documents match this question yet. Upload a PDF first.",
            "citations": [],
            "confidence": "Low",
            "retrieved": [],
        }

    context = _build_context_block(results)
    role = PERSONAS.get(persona, PERSONAS["general"])

    system_prompt = f"""{role}
Only use facts from the DOCUMENT CONTEXT below -- never invent facts, dates, or figures that
aren't there. Every chunk is tagged with a chunk_id. When you use information from a chunk,
tag the claim with [[cite:CHUNK_ID]] immediately after it, using the exact chunk_id shown.
If the documents don't contain the answer, say so plainly instead of guessing.
End your reply with a line "Confidence: High" or "Confidence: Medium" or "Confidence: Low"
reflecting how well the retrieved context supports the answer.
Keep the answer under 180 words.

DOCUMENT CONTEXT:
{context}"""

    if not ANTHROPIC_API_KEY:
        return {
            "answer": (
                "ANTHROPIC_API_KEY is not set on the server. Retrieval is working "
                f"({len(results)} chunks found) but the LLM call was skipped. "
                "Set the environment variable and restart the API to enable answers."
            ),
            "citations": _build_citations(results),
            "confidence": "Low",
            "retrieved": [
                {"doc": r.chunk.doc_title, "page": r.chunk.page, "score": round(r.score, 3)}
                for r in results
            ],
        }

    async with httpx.AsyncClient(timeout=30) as client:
        resp = await client.post(
            ANTHROPIC_URL,
            headers={
                "x-api-key": ANTHROPIC_API_KEY,
                "anthropic-version": "2023-06-01",
                "content-type": "application/json",
            },
            json={
                "model": MODEL,
                "max_tokens": 1000,
                "system": system_prompt,
                "messages": [{"role": "user", "content": question}],
            },
        )
        data = resp.json()

    if "content" not in data:
        return {
            "answer": f"Upstream API error: {data}",
            "citations": [],
            "confidence": "Low",
            "retrieved": [],
        }

    raw_text = "".join(block.get("text", "") for block in data["content"]).strip()

    conf_match = re.search(r"Confidence:\s*(High|Medium|Low)", raw_text, re.I)
    confidence = conf_match.group(1) if conf_match else "Medium"
    raw_text = re.sub(r"Confidence:\s*(High|Medium|Low)", "", raw_text, flags=re.I).strip()

    resolved = _resolve_citations(raw_text, results)

    return {
        "answer": resolved,
        "citations": _build_citations(results),
        "confidence": confidence,
        "retrieved": [
            {"doc": r.chunk.doc_title, "page": r.chunk.page, "score": round(r.score, 3)}
            for r in results
        ],
    }
