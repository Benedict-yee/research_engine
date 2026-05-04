from __future__ import annotations
from app.models import NodeDefinition

MANDATORY_NODES = {
    "INPUT_ANALYSIS",
    "KEYWORD_EXTRACTION",
    "ABSTRACT_GENERATION",
    "ABSTRACT_SEARCH_KEYWORDS",
    "DATA_AGGREGATION",
    "DATA_PROCESSING",
    "ANALYSIS",
    "REPORT_WRITING",
    "REVIEW",
}


def validate_dag(nodes: list[NodeDefinition]) -> list[str]:
    errors: list[str] = []

    # Unique IDs
    ids = [n.id for n in nodes]
    if len(ids) != len(set(ids)):
        errors.append("Node IDs must be unique.")

    id_set = set(ids)
    type_set = {n.node_type for n in nodes}

    # Mandatory nodes present
    missing = MANDATORY_NODES - type_set
    if missing:
        errors.append(f"Missing mandatory node types: {missing}")

    # WEB_SEARCH >= keyword count (need at least 1)
    web_search_count = sum(1 for n in nodes if n.node_type == "WEB_SEARCH")
    if web_search_count == 0:
        errors.append("At least one WEB_SEARCH node is required.")

    # Dependency references exist
    for node in nodes:
        for dep in node.depends_on:
            if dep not in id_set:
                errors.append(f"Node '{node.id}' depends on unknown node '{dep}'.")

    # Cycle detection
    if _has_cycle(nodes):
        errors.append("DAG contains a cycle.")

    return errors


def _has_cycle(nodes: list[NodeDefinition]) -> bool:
    graph: dict[str, list[str]] = {n.id: list(n.depends_on) for n in nodes}
    visited: set[str] = set()
    in_stack: set[str] = set()

    def dfs(node_id: str) -> bool:
        visited.add(node_id)
        in_stack.add(node_id)
        for dep in graph.get(node_id, []):
            if dep not in visited:
                if dfs(dep):
                    return True
            elif dep in in_stack:
                return True
        in_stack.discard(node_id)
        return False

    for node_id in graph:
        if node_id not in visited:
            if dfs(node_id):
                return True
    return False
