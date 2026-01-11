"""
Memory retrieval and query interface.

This module provides different retrieval strategies for different memory types:
- Episodic (what happened)
- Semantic (who/what things are)
- Procedural (how to do things)
- Resource (artifacts)
- Vault (sensitive info)
- Prospective (future commitments)
"""

from .strategies import (
    retrieve_episodic,
    retrieve_semantic,
    retrieve_procedural,
    retrieve_resources,
    retrieve_vault,
    retrieve_prospective,
    retrieve_memory,
    semantic_search_nodes,
)

from .query import (
    query_memory,
    what_happened_at,
    who_is,
    how_do_i,
    find_resource,
    whats_next,
    get_memory_stats,
    print_memory_stats,
)

__all__ = [
    # Retrieval strategies
    'retrieve_episodic',
    'retrieve_semantic',
    'retrieve_procedural',
    'retrieve_resources',
    'retrieve_vault',
    'retrieve_prospective',
    'retrieve_memory',
    'semantic_search_nodes',
    # Query interface
    'query_memory',
    'what_happened_at',
    'who_is',
    'how_do_i',
    'find_resource',
    'whats_next',
    'get_memory_stats',
    'print_memory_stats',
]

