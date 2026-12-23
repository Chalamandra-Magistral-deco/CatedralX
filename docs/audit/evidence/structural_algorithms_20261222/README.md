# Structural Algorithms — Supplemental Evidence

Date: 2026-12-22

## Scope

Supplemental algorithmic validation of the canonical CatedralX
dependency graph.

This package is separate from:
docs/audit/evidence/graph_certification_93e8508/

## Environment

- Python: 3.14.11
- NetworkX: 3.7

## Input and results

- Nodes: 111
- Directed edges: 129
- Undirected edges: 128
- Strongly connected components: 110
- Kahn topological ordering of condensation graph: valid, 110 nodes
- Undirected connected components: 27
- Spanning forest edges: 84
- Dijkstra unit-weight distances match BFS: true

## Validation

The structural JSON assertions passed.

The script and JSON are preserved as supplemental evidence.
Their SHA-256 hashes are recorded in SHA256SUMS.txt.

## Limitations

This package does not certify runtime behavior, operational security,
availability, performance under production load, or the complete
correctness of graph extraction.

It does not replace or retroactively modify the original
structural certification.
