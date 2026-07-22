"""
Entity extraction + knowledge graph.

Extraction here uses regex patterns tuned for common industrial tag formats
(e.g. P-104, V-201, TK-100, WO-2650) plus simple date/person heuristics --
this runs with zero external dependencies so it works fully offline in this
sandbox. In production, swap `extract_entities` for an LLM-based structured
extraction call (ask the model for JSON: equipment tags, dates, personnel,
doc references) or a fine-tuned NER model, and swap the in-memory graph
below for Neo4j -- the node/edge shapes are designed to map directly onto
Cypher CREATE statements.
"""
import re
from dataclasses import dataclass, field


EQUIPMENT_PATTERN = re.compile(r"\b([A-Z]{1,4}-\d{2,5}[A-Z]?)\b")
DATE_PATTERN = re.compile(r"\b(\d{4}-\d{2}-\d{2})\b")
WORKORDER_PATTERN = re.compile(r"\bWO-\d{3,6}\b")
PERSON_PATTERN = re.compile(r"\b([A-Z]\. [A-Z][a-z]+)\b")


@dataclass
class GraphNode:
    id: str
    label: str
    type: str  # equipment | document | event | person


@dataclass
class GraphEdge:
    source: str
    target: str
    relation: str


class KnowledgeGraph:
    def __init__(self):
        self.nodes: dict[str, GraphNode] = {}
        self.edges: list[GraphEdge] = []

    def _add_node(self, node_id: str, label: str, ntype: str):
        if node_id not in self.nodes:
            self.nodes[node_id] = GraphNode(id=node_id, label=label, type=ntype)

    def _add_edge(self, source: str, target: str, relation: str):
        if source == target:
            return
        key = (source, target, relation)
        if not any((e.source, e.target, e.relation) == key for e in self.edges):
            self.edges.append(GraphEdge(source=source, target=target, relation=relation))

    def ingest_document(self, doc_id: str, doc_title: str, full_text: str):
        """Extracts entities from a document's full text and wires them into the
        graph. Relations between events/people and equipment are drawn only when
        they co-occur within the same sentence -- whole-document co-occurrence
        would over-link (every tag mentioned anywhere gets tied to every work
        order). Swap this for real relation extraction (dependency parsing or an
        LLM structured-extraction call) in production."""
        self._add_node(doc_id, doc_title, "document")

        equipment = set(EQUIPMENT_PATTERN.findall(full_text)) - set(
            WORKORDER_PATTERN.findall(full_text)
        )
        work_orders = set(WORKORDER_PATTERN.findall(full_text))
        people = set(PERSON_PATTERN.findall(full_text))

        for tag in equipment:
            self._add_node(tag, tag, "equipment")
            self._add_edge(doc_id, tag, "mentions")
        for wo in work_orders:
            self._add_node(wo, wo, "event")
            self._add_edge(doc_id, wo, "records")
        for person in people:
            self._add_node(person, person, "person")
            self._add_edge(doc_id, person, "authored_or_named_by")

        sentences = re.split(r"(?<=[.!?])\s+", full_text)
        for sentence in sentences:
            wos_here = set(WORKORDER_PATTERN.findall(sentence))
            equip_here = set(EQUIPMENT_PATTERN.findall(sentence)) - wos_here
            people_here = set(PERSON_PATTERN.findall(sentence))
            for wo in wos_here:
                for tag in equip_here:
                    self._add_edge(wo, tag, "concerns")
                for person in people_here:
                    self._add_edge(person, wo, "performed")

        return {
            "equipment": sorted(equipment),
            "work_orders": sorted(work_orders),
            "people": sorted(people),
        }

    def remove_document(self, doc_id: str):
        # remove the doc node and any edges touching it; keep entity nodes that
        # are still referenced elsewhere, drop orphans
        self.edges = [e for e in self.edges if e.source != doc_id and e.target != doc_id]
        self.nodes.pop(doc_id, None)
        referenced = {e.source for e in self.edges} | {e.target for e in self.edges}
        for node_id in list(self.nodes.keys()):
            if self.nodes[node_id].type != "document" and node_id not in referenced:
                self.nodes.pop(node_id, None)

    def neighbors(self, node_id: str, depth: int = 1) -> set[str]:
        frontier = {node_id}
        visited = {node_id}
        for _ in range(depth):
            nxt = set()
            for e in self.edges:
                if e.source in frontier and e.target not in visited:
                    nxt.add(e.target)
                if e.target in frontier and e.source not in visited:
                    nxt.add(e.source)
            visited |= nxt
            frontier = nxt
        return visited

    def to_json(self):
        return {
            "nodes": [
                {"id": n.id, "label": n.label, "type": n.type}
                for n in self.nodes.values()
            ],
            "edges": [
                {"source": e.source, "target": e.target, "relation": e.relation}
                for e in self.edges
            ],
        }


# module-level singleton graph shared across requests
graph = KnowledgeGraph()
