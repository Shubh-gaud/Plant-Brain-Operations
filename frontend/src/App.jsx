import { useEffect, useState, useCallback } from "react";
import CopilotPanel from "./components/CopilotPanel.jsx";
import GraphPanel from "./components/GraphPanel.jsx";
import DocumentsPanel from "./components/DocumentsPanel.jsx";
import * as api from "./api.js";

const TABS = [
  { id: "copilot", label: "Copilot" },
  { id: "graph", label: "Knowledge graph" },
  { id: "docs", label: "Documents" },
];

export default function App() {
  const [tab, setTab] = useState("copilot");
  const [stats, setStats] = useState({ documents: 0, chunks: 0 });
  const [docs, setDocs] = useState([]);
  const [graphData, setGraphData] = useState({ nodes: [], edges: [] });
  const [pendingQuestion, setPendingQuestion] = useState(null);

  const refresh = useCallback(async () => {
    const [docRes, graphRes] = await Promise.all([api.listDocuments(), api.getGraph()]);
    setDocs(docRes.documents || []);
    setStats({ documents: docRes.documents_count ?? docRes.documents?.length ?? 0, chunks: docRes.chunks ?? 0 });
    setGraphData(graphRes);
  }, []);

  useEffect(() => {
    refresh();
  }, [refresh]);

  // Called when a graph node is clicked: jump to Copilot with a pre-filled question.
  function askAbout(nodeId, persona, question) {
    setTab("copilot");
    setPendingQuestion({ persona, question, key: Date.now() });
  }

  return (
    <div className="app">
      <div className="hdr">
        <div className="hdr-left">
          <div className="dot" />
          <div className="brand">
            Plant Brain
            <small>Unified asset &amp; operations knowledge</small>
          </div>
        </div>
        <div className="status">
          {stats.documents} docs ingested &middot; <b>{stats.chunks}</b> chunks indexed &middot;{" "}
          <b>{graphData.nodes.length}</b> entities
        </div>
      </div>

      <div className="note">
        Real pipeline: uploaded PDFs are parsed page-by-page, chunked, indexed in a vector store, and
        entity-extracted into the knowledge graph below. Copilot answers are generated live from whatever
        you've uploaded — citations resolve to the exact source document and page.
      </div>

      <div className="tabs">
        {TABS.map((t) => (
          <button
            key={t.id}
            className={"tab" + (tab === t.id ? " active" : "")}
            onClick={() => setTab(t.id)}
          >
            {t.label}
          </button>
        ))}
      </div>

      <div className="mainGrid">
        {tab === "copilot" && (
          <>
            <div className="mainCol">
              <CopilotPanel pendingQuestion={pendingQuestion} />
            </div>
            <div className="sideCol">
              <GraphPanel graphData={graphData} onNodeClick={askAbout} />
            </div>
          </>
        )}

        {tab === "graph" && (
          <>
            <div className="mainCol">
              <GraphPanel graphData={graphData} onNodeClick={askAbout} />
            </div>
            <div className="sideCol">
              <CopilotPanel pendingQuestion={pendingQuestion} />
            </div>
          </>
        )}

        {tab === "docs" && (
          <div className="mainCol">
            <DocumentsPanel docs={docs} onChanged={refresh} />
          </div>
        )}
      </div>

      <div className="footerNote">
        Prototype backend: FastAPI + TF-IDF vector index (swap for Qdrant/embeddings in production) + in-memory
        knowledge graph (swap for Neo4j). Upload a PDF in the Documents tab to try it end to end.
      </div>
    </div>
  );
}
