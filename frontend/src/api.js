const BASE = "/api";

export async function health() {
  const res = await fetch(`${BASE}/health`);
  return res.json();
}

export async function listDocuments() {
  const res = await fetch(`${BASE}/documents`);
  return res.json();
}

export async function uploadDocument(file, title) {
  const form = new FormData();
  form.append("file", file);
  if (title) form.append("title", title);
  const res = await fetch(`${BASE}/documents`, { method: "POST", body: form });
  const data = await res.json();
  if (!res.ok) throw new Error(data.detail || "Upload failed");
  return data;
}

export async function deleteDocument(docId) {
  const res = await fetch(`${BASE}/documents/${docId}`, { method: "DELETE" });
  return res.json();
}

export async function getGraph() {
  const res = await fetch(`${BASE}/graph`);
  return res.json();
}

export async function ask(question, persona) {
  const res = await fetch(`${BASE}/ask`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ question, persona }),
  });
  return res.json();
}
