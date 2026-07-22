import { useEffect, useRef, useState } from "react";

const COLOR = { equipment: "#2fbfa0", document: "#5aa9d6", event: "#e2725b", person: "#a494dd" };
const RADIUS = { equipment: 26, document: 20, event: 18, person: 16 };

const NODE_QUESTIONS = {
  equipment: (label) => ["general", `Tell me everything linked to ${label}.`],
  document: (label) => ["general", `Summarize the document "${label}".`],
  event: (label) => ["maint", `What happened in ${label} and what caused it?`],
  person: (label) => ["general", `What has ${label} been involved in?`],
};

// Simple deterministic force layout: repel all nodes from each other, pull
// connected nodes together, run for a fixed number of iterations. Good enough
// for graphs in the tens-of-nodes range without pulling in a physics library.
function layoutNodes(nodes, edges, width, height) {
  const pos = {};
  nodes.forEach((n, i) => {
    const angle = (i / nodes.length) * Math.PI * 2;
    pos[n.id] = {
      x: width / 2 + Math.cos(angle) * (width * 0.3),
      y: height / 2 + Math.sin(angle) * (height * 0.32),
    };
  });

  for (let iter = 0; iter < 300; iter++) {
    const force = {};
    nodes.forEach((n) => (force[n.id] = { x: 0, y: 0 }));

    for (let i = 0; i < nodes.length; i++) {
      for (let j = i + 1; j < nodes.length; j++) {
        const a = nodes[i], b = nodes[j];
        const dx = pos[a.id].x - pos[b.id].x;
        const dy = pos[a.id].y - pos[b.id].y;
        const dist = Math.max(Math.sqrt(dx * dx + dy * dy), 1);
        const repel = 1800 / (dist * dist);
        force[a.id].x += (dx / dist) * repel;
        force[a.id].y += (dy / dist) * repel;
        force[b.id].x -= (dx / dist) * repel;
        force[b.id].y -= (dy / dist) * repel;
      }
    }

    edges.forEach((e) => {
      if (!pos[e.source] || !pos[e.target]) return;
      const dx = pos[e.target].x - pos[e.source].x;
      const dy = pos[e.target].y - pos[e.source].y;
      const dist = Math.max(Math.sqrt(dx * dx + dy * dy), 1);
      const attract = (dist - 110) * 0.02;
      force[e.source].x += (dx / dist) * attract;
      force[e.source].y += (dy / dist) * attract;
      force[e.target].x -= (dx / dist) * attract;
      force[e.target].y -= (dy / dist) * attract;
    });

    nodes.forEach((n) => {
      pos[n.id].x += force[n.id].x;
      pos[n.id].y += force[n.id].y;
      const r = RADIUS[n.type] || 18;
      pos[n.id].x = Math.max(r + 10, Math.min(width - r - 10, pos[n.id].x));
      pos[n.id].y = Math.max(r + 16, Math.min(height - r - 26, pos[n.id].y));
    });
  }
  return pos;
}

export default function GraphPanel({ graphData, onNodeClick }) {
  const { nodes, edges } = graphData;
  const width = 640, height = 460;
  const [pos, setPos] = useState({});

  useEffect(() => {
    if (nodes.length === 0) {
      setPos({});
      return;
    }
    setPos(layoutNodes(nodes, edges, width, height));
  }, [nodes, edges]);

  function handleClick(node) {
    const [persona, question] = (NODE_QUESTIONS[node.type] || NODE_QUESTIONS.equipment)(node.label);
    onNodeClick(node.id, persona, question);
  }

  return (
    <div className="card">
      <div className="legend">
        <span><i style={{ background: COLOR.equipment }} />Equipment</span>
        <span><i style={{ background: COLOR.document }} />Document</span>
        <span><i style={{ background: COLOR.event }} />Event</span>
        <span><i style={{ background: COLOR.person }} />Person</span>
      </div>

      {nodes.length === 0 ? (
        <div className="empty">No entities yet. Upload a document in the Documents tab to populate the graph.</div>
      ) : (
        <svg width="100%" viewBox={`0 0 ${width} ${height}`}>
          {edges.map((e, i) => {
            const s = pos[e.source], t = pos[e.target];
            if (!s || !t) return null;
            return (
              <line
                key={i}
                x1={s.x} y1={s.y} x2={t.x} y2={t.y}
                stroke="#2c3843" strokeWidth="1.2"
              />
            );
          })}
          {nodes.map((n) => {
            const p = pos[n.id];
            if (!p) return null;
            const r = RADIUS[n.type] || 18;
            const color = COLOR[n.type] || "#8fa0ab";
            return (
              <g key={n.id} style={{ cursor: "pointer" }} onClick={() => handleClick(n)}>
                <circle cx={p.x} cy={p.y} r={r} fill={color + "22"} stroke={color} strokeWidth="1.5" />
                <text
                  x={p.x} y={p.y + r + 14}
                  textAnchor="middle" fontSize="10.5"
                  fontFamily="ui-monospace, monospace" fill="#9aa7b2"
                >
                  {n.label.length > 14 ? n.label.slice(0, 13) + "…" : n.label}
                </text>
              </g>
            );
          })}
        </svg>
      )}
    </div>
  );
}
