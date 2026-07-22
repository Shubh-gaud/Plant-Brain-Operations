import { useState } from "react";
import * as api from "../api.js";

export default function DocumentsPanel({ docs, onChanged }) {
  const [uploading, setUploading] = useState(false);
  const [error, setError] = useState(null);
  const [title, setTitle] = useState("");

  async function handleFile(e) {
    const file = e.target.files[0];
    e.target.value = "";
    if (!file) return;
    setUploading(true);
    setError(null);
    try {
      await api.uploadDocument(file, title.trim() || undefined);
      setTitle("");
      await onChanged();
    } catch (err) {
      setError(err.message);
    }
    setUploading(false);
  }

  async function handleDelete(docId) {
    await api.deleteDocument(docId);
    await onChanged();
  }

  return (
    <div className="card">
      <div className="uploadBox">
        <label htmlFor="pdf-upload">Upload a PDF</label>
        <input id="pdf-upload" type="file" accept="application/pdf" onChange={handleFile} />
        <input
          type="text"
          value={title}
          onChange={(e) => setTitle(e.target.value)}
          placeholder="Optional document title"
          style={{ marginTop: 8, width: "100%" }}
        />
        <div style={{ marginTop: 6 }}>
          {uploading
            ? "Parsing, chunking and extracting entities…"
            : "Drawings, maintenance logs, SOPs, inspection reports — any text-based PDF."}
        </div>
        {error && <div style={{ color: "var(--coral)", marginTop: 8, fontSize: 12 }}>{error}</div>}
      </div>

      {docs.length === 0 ? (
        <div className="empty">No documents ingested yet. Upload one above to populate the copilot and graph.</div>
      ) : (
        <div className="doclist">
          {docs.map((d) => (
            <div key={d.id} className="docrow">
              <span className="badge" style={{ background: "var(--cyan-dim)", color: "var(--cyan)" }}>
                PDF
              </span>
              <span className="title">{d.title}</span>
              <span className="meta">
                {d.pages}p &middot; {d.chunks} chunks
              </span>
              <button className="del" title="Remove document" onClick={() => handleDelete(d.id)}>
                &times;
              </button>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
