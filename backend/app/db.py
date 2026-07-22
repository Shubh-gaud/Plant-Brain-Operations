"""
MongoDB persistence for document metadata.

Everything else in this prototype (the TF-IDF vector index and the knowledge
graph) is intentionally in-memory -- see vectorstore.py / knowledge_graph.py
for why. Document *metadata* (id, title, filename, page/chunk counts) is the
one thing that's cheap and valuable to persist: it's what lets the API list
previously-uploaded documents (and re-ingest their PDFs from disk on startup)
across backend restarts, instead of losing the whole corpus every reload.

Uses Motor (the async Mongo driver) since the FastAPI app is async. If
MONGO_URI can't be reached, the app degrades gracefully: everything still
works for the current process, it just won't survive a restart -- the same
behavior this prototype had before Mongo was added.
"""
import os

from motor.motor_asyncio import AsyncIOMotorClient

MONGO_URI = os.environ.get("MONGO_URI", "mongodb://localhost:27017")
MONGO_DB_NAME = os.environ.get("MONGO_DB_NAME", "plant_brain")

_client: AsyncIOMotorClient | None = None
_connected = False


def get_client() -> AsyncIOMotorClient:
    global _client
    if _client is None:
        _client = AsyncIOMotorClient(MONGO_URI, serverSelectionTimeoutMS=3000)
    return _client


def get_db():
    return get_client()[MONGO_DB_NAME]


def documents_collection():
    return get_db()["documents"]


async def check_connection() -> bool:
    """Pings Mongo once at startup and caches the result so request handlers
    don't have to re-check on every call."""
    global _connected
    try:
        await get_client().admin.command("ping")
        _connected = True
    except Exception as exc:  # noqa: BLE001 - we want to degrade, not crash
        print(f"[db] MongoDB not reachable at {MONGO_URI!r} ({exc}); "
              f"falling back to in-memory only (documents won't persist across restarts).")
        _connected = False
    return _connected


def is_connected() -> bool:
    return _connected


async def save_document(doc: dict):
    if not _connected:
        return
    try:
        await documents_collection().update_one(
            {"id": doc["id"]}, {"$set": doc}, upsert=True
        )
    except Exception as exc:  # noqa: BLE001
        print(f"[db] failed to save document {doc.get('id')}: {exc}")


async def delete_document(doc_id: str):
    if not _connected:
        return
    try:
        await documents_collection().delete_one({"id": doc_id})
    except Exception as exc:  # noqa: BLE001
        print(f"[db] failed to delete document {doc_id}: {exc}")


async def load_all_documents() -> list[dict]:
    if not _connected:
        return []
    try:
        cursor = documents_collection().find({}, {"_id": 0})
        return [doc async for doc in cursor]
    except Exception as exc:  # noqa: BLE001
        print(f"[db] failed to load documents: {exc}")
        return []
