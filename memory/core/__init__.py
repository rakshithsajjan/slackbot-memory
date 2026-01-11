"""
Core memory system modules.

Includes:
- database: Database operations and schema
- processing: Video pipeline and embeddings
- retrieval: Query strategies and interface
"""

# Import database operations for backward compatibility
from .database import (
    init_memory_db,
    insert_blob,
    insert_observation,
    search_observations,
    insert_evidence_object,
    get_evidence_objects,
    insert_node,
    insert_edge,
    get_nodes,
    get_node_edges,
    link_evidence,
    link_node_evidence,
    link_edge_evidence,
    link_node_to_observation,
    upsert_pattern,
    link_pattern_node,
    get_top_patterns,
    insert_alias,
    find_entity_by_alias,
    get_embedding,
)

# Make submodules accessible
from . import processing
from . import retrieval

__all__ = [
    # Submodules
    'processing',
    'retrieval',
    # Database functions
    'init_memory_db',
    'insert_blob',
    'insert_observation',
    'search_observations',
    'insert_evidence_object',
    'get_evidence_objects',
    'insert_node',
    'insert_edge',
    'get_nodes',
    'get_node_edges',
    'link_evidence',
    'link_node_evidence',
    'link_edge_evidence',
    'link_node_to_observation',
    'upsert_pattern',
    'link_pattern_node',
    'get_top_patterns',
    'insert_alias',
    'find_entity_by_alias',
    'get_embedding',
]
