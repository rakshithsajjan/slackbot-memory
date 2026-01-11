"""
Memory retrieval strategies for different memory types.

- Episodic: what happened
- Semantic: who/what things are
- Procedural: how to do things
- Resource: artifacts
- Vault: sensitive info
- Prospective: future commitments
"""

import logging
import sqlite3
from typing import List, Dict, Any, Optional, Tuple
from datetime import datetime
import numpy as np

try:
    import faiss  # type: ignore
    HAS_FAISS = True
except ImportError:
    HAS_FAISS = False
    import warnings
    warnings.warn("FAISS not installed. Semantic search with embeddings will not be available. "
                  "Install with: pip install faiss-cpu")

import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent.parent.parent))

from core import database
from core.processing.utils import embeddings as openai_embeddings

logger = logging.getLogger(__name__)

DEFAULT_EMBEDDING_MODEL = "text-embedding-3-small"


# ============================================================================
# EPISODIC MEMORY (WHAT HAPPENED)
# ============================================================================

def retrieve_episodic(
    db_path: str,
    query: str,
    t_start: Optional[float] = None,
    t_end: Optional[float] = None,
    limit: int = 20
) -> Dict[str, Any]:
    """
    Retrieve episodic memories: what happened at a specific time or around an event.
    
    Examples:
    - "what did I do at 5pm?"
    - "summarize my China trip"
    - "what happened around that invoice?"
    
    Args:
        db_path: Path to SQLite database
        query: Natural language query
        t_start: Optional start time filter
        t_end: Optional end time filter
        limit: Maximum results
        
    Returns:
        Dictionary with 'events', 'sessions', and 'observations'
    """
    logger.info(f"Episodic query: '{query}' (t_start={t_start}, t_end={t_end})")
    
    # Search observations (Layer 1)
    observations = database.search_observations(
        db_path, query=query, t_start=t_start, t_end=t_end, limit=limit
    )
    
    # Get relevant events from the memory graph
    events = database.get_nodes(db_path, node_type='event', title_query=query, limit=limit)
    
    # Get relevant sessions
    sessions = database.get_nodes(db_path, node_type='session', title_query=query, limit=limit)
    
    # Filter by time if specified
    if t_start is not None or t_end is not None:
        events = [e for e in events if _time_overlaps(e, t_start, t_end)]
        sessions = [s for s in sessions if _time_overlaps(s, t_start, t_end)]
    
    return {
        'type': 'episodic',
        'query': query,
        'observations': observations,
        'events': events,
        'sessions': sessions,
        'time_range': {'start': t_start, 'end': t_end}
    }


# ============================================================================
# SEMANTIC MEMORY (WHO/WHAT THINGS ARE)
# ============================================================================

def retrieve_semantic(
    db_path: str,
    query: str,
    entity_name: Optional[str] = None,
    limit: int = 20
) -> Dict[str, Any]:
    """
    Retrieve semantic memories: facts about entities, relationships, and claims.
    
    Examples:
    - "who is Adam?"
    - "Mom is a fashion designer"
    - "I'm vegan now"
    - "what do I usually talk to Mom about?"
    
    Args:
        db_path: Path to SQLite database
        query: Natural language query
        entity_name: Optional specific entity to focus on
        limit: Maximum results
        
    Returns:
        Dictionary with 'entities', 'claims', 'relationships'
    """
    logger.info(f"Semantic query: '{query}' (entity={entity_name})")
    
    # Search for entities
    entities = []
    if entity_name:
        # First try to find by alias
        entity_id = database.find_entity_by_alias(db_path, entity_name)
        if entity_id:
            entities = database.get_nodes(db_path, node_type='entity', limit=1)
            entities = [e for e in entities if e['node_id'] == entity_id]
        else:
            entities = database.get_nodes(db_path, node_type='entity', title_query=entity_name, limit=limit)
    else:
        entities = database.get_nodes(db_path, node_type='entity', title_query=query, limit=limit)
    
    # Get claims related to the query or entity
    claims = database.get_nodes(db_path, node_type='claim', title_query=query, limit=limit)
    
    # Get topics
    topics = database.get_nodes(db_path, node_type='topic', title_query=query, limit=limit//2)
    
    # Get relationships for found entities
    relationships = []
    for entity in entities[:5]:  # Limit to first 5 entities
        edges = database.get_node_edges(db_path, entity['node_id'], direction='both')
        relationships.extend(edges)
    
    return {
        'type': 'semantic',
        'query': query,
        'entities': entities,
        'claims': claims,
        'topics': topics,
        'relationships': relationships[:limit]
    }


# ============================================================================
# PROCEDURAL MEMORY (HOW TO DO THINGS)
# ============================================================================

def retrieve_procedural(
    db_path: str,
    query: str,
    limit: int = 10
) -> Dict[str, Any]:
    """
    Retrieve procedural memories: how the user does things their way.
    
    Examples:
    - "how do I write updates?"
    - "how do I reply to Mom?"
    - "my meeting routine"
    
    Args:
        db_path: Path to SQLite database
        query: Natural language query
        limit: Maximum results
        
    Returns:
        Dictionary with 'procedures'
    """
    logger.info(f"Procedural query: '{query}'")
    
    # Get procedures from memory graph
    procedures = database.get_nodes(db_path, node_type='procedure', title_query=query, limit=limit)
    
    # Get related patterns (routines)
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    cur = conn.cursor()
    
    # Search patterns that might be routines
    cur.execute(
        """
        SELECT p.* FROM patterns p
        WHERE p.key LIKE ? OR p.summary LIKE ?
        ORDER BY p.score DESC
        LIMIT ?
        """,
        (f"%{query}%", f"%{query}%", limit)
    )
    
    patterns = [dict(row) for row in cur.fetchall()]
    conn.close()
    
    return {
        'type': 'procedural',
        'query': query,
        'procedures': procedures,
        'patterns': patterns
    }


# ============================================================================
# RESOURCE MEMORY (ARTIFACTS)
# ============================================================================

def retrieve_resources(
    db_path: str,
    query: str,
    resource_type: Optional[str] = None,
    limit: int = 20
) -> Dict[str, Any]:
    """
    Retrieve resource memories: documents, articles, media, etc.
    
    Examples:
    - "what was that article?"
    - "find the invoice"
    - "that PDF about marketing"
    
    Args:
        db_path: Path to SQLite database
        query: Natural language query
        resource_type: Optional filter by type ('document', 'url', 'article', etc.)
        limit: Maximum results
        
    Returns:
        Dictionary with 'artifacts' and 'evidence_objects'
    """
    logger.info(f"Resource query: '{query}' (type={resource_type})")
    
    # Get artifacts from memory graph
    artifacts = database.get_nodes(db_path, node_type='artifact', title_query=query, limit=limit)
    
    # Get evidence objects (structured extractions)
    if resource_type:
        evidence = database.get_evidence_objects(db_path, evidence_type=resource_type, limit=limit)
    else:
        # Search for common resource types
        evidence = []
        for etype in ['document', 'url', 'article', 'invoice']:
            evidence.extend(database.get_evidence_objects(db_path, evidence_type=etype, limit=limit//4))
    
    # Full-text search on evidence objects
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    cur = conn.cursor()
    
    # Sanitize query for FTS5
    fts_query = database._sanitize_fts_query(query)
    
    cur.execute(
        """
        SELECT e.* FROM evidence_objects e
        JOIN evidence_objects_fts fts ON e.evidence_id = fts.rowid
        WHERE evidence_objects_fts MATCH ?
        LIMIT ?
        """,
        (fts_query, limit)
    )
    
    fts_results = [dict(row) for row in cur.fetchall()]
    conn.close()
    
    # Merge and deduplicate
    evidence_ids = {e['evidence_id'] for e in evidence}
    for result in fts_results:
        if result['evidence_id'] not in evidence_ids:
            evidence.append(result)
            evidence_ids.add(result['evidence_id'])
    
    return {
        'type': 'resource',
        'query': query,
        'artifacts': artifacts,
        'evidence_objects': evidence[:limit]
    }


# ============================================================================
# VAULT MEMORY (SENSITIVE INFO)
# ============================================================================

def retrieve_vault(
    db_path: str,
    query: str,
    limit: int = 10
) -> Dict[str, Any]:
    """
    Retrieve vault memories: sensitive information with privacy controls.
    
    Examples:
    - "my passport number"
    - "bank account details"
    - "home address"
    
    Note: This should have additional auth/permission checks in production.
    
    Args:
        db_path: Path to SQLite database
        query: Natural language query
        limit: Maximum results
        
    Returns:
        Dictionary with 'claims' (tagged as sensitive)
    """
    logger.info(f"Vault query: '{query}' [SENSITIVE]")
    
    # Get claims with 'vault' or 'sensitive' tags in their data
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    cur = conn.cursor()
    
    cur.execute(
        """
        SELECT * FROM nodes
        WHERE type = 'claim'
        AND (data_json LIKE '%vault%' OR data_json LIKE '%sensitive%')
        LIMIT ?
        """,
        (limit,)
    )
    
    sensitive_claims = [dict(row) for row in cur.fetchall()]
    
    # Also search by title
    # Sanitize query for FTS5
    fts_query = database._sanitize_fts_query(query)
    
    cur.execute(
        """
        SELECT n.* FROM nodes n
        JOIN nodes_fts fts ON n.node_id = fts.rowid
        WHERE n.type = 'claim'
        AND nodes_fts MATCH ?
        AND (n.data_json LIKE '%vault%' OR n.data_json LIKE '%sensitive%')
        LIMIT ?
        """,
        (fts_query, limit)
    )
    
    fts_claims = [dict(row) for row in cur.fetchall()]
    conn.close()
    
    # Merge and deduplicate
    claim_ids = {c['node_id'] for c in sensitive_claims}
    for claim in fts_claims:
        if claim['node_id'] not in claim_ids:
            sensitive_claims.append(claim)
            claim_ids.add(claim['node_id'])
    
    return {
        'type': 'vault',
        'query': query,
        'claims': sensitive_claims[:limit],
        'warning': 'Contains sensitive information'
    }


# ============================================================================
# PROSPECTIVE MEMORY (FUTURE COMMITMENTS)
# ============================================================================

def retrieve_prospective(
    db_path: str,
    query: Optional[str] = None,
    time_window: Optional[Tuple[float, float]] = None,
    include_past: bool = False,
    limit: int = 20
) -> Dict[str, Any]:
    """
    Retrieve prospective memories: future commitments, todos, reminders.
    
    Examples:
    - "what do I have to do right now?"
    - "did I do what I promised?"
    - "upcoming meetings"
    
    Args:
        db_path: Path to SQLite database
        query: Optional natural language query
        time_window: Optional (start, end) time range
        include_past: Include past commitments
        limit: Maximum results
        
    Returns:
        Dictionary with 'commitments' and their status
    """
    logger.info(f"Prospective query: '{query}' (window={time_window}, include_past={include_past})")
    
    import time
    
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    cur = conn.cursor()
    
    # Build query for commitments
    sql = "SELECT * FROM nodes WHERE type = 'commitment'"
    params = []
    
    if not include_past:
        current_time = time.time()
        sql += " AND (due_at IS NULL OR due_at >= ?)"
        params.append(current_time)
    
    if time_window:
        sql += " AND due_at >= ? AND due_at <= ?"
        params.extend(time_window)
    
    if query:
        # Sanitize query for FTS5
        fts_query = database._sanitize_fts_query(query)
        sql += " AND node_id IN (SELECT rowid FROM nodes_fts WHERE nodes_fts MATCH ?)"
        params.append(fts_query)
    
    sql += " ORDER BY due_at ASC NULLS LAST LIMIT ?"
    params.append(limit)
    
    cur.execute(sql, params)
    commitments = [dict(row) for row in cur.fetchall()]
    conn.close()
    
    # Check fulfillment status for each commitment
    for commitment in commitments:
        # Look for FULFILLS edges pointing to this commitment
        fulfillment_edges = database.get_node_edges(
            db_path, commitment['node_id'], direction='in', edge_type='FULFILLS'
        )
        commitment['fulfilled'] = len(fulfillment_edges) > 0
        commitment['fulfillment_count'] = len(fulfillment_edges)
    
    return {
        'type': 'prospective',
        'query': query,
        'commitments': commitments,
        'time_window': time_window
    }


# ============================================================================
# UNIFIED RETRIEVAL ROUTER
# ============================================================================

def retrieve_memory(
    db_path: str,
    query: str,
    memory_types: Optional[List[str]] = None,
    **kwargs
) -> Dict[str, Any]:
    """
    Unified memory retrieval router.
    
    Automatically determines which memory types to query based on the query,
    or uses specified memory types.
    
    Args:
        db_path: Path to SQLite database
        query: Natural language query
        memory_types: Optional list of memory types to query
                     ['episodic', 'semantic', 'procedural', 'resource', 'vault', 'prospective']
        **kwargs: Additional arguments passed to specific retrievers
        
    Returns:
        Dictionary with results from each memory type queried
    """
    logger.info(f"Unified memory query: '{query}' (types={memory_types})")
    
    # Auto-detect memory types if not specified
    if memory_types is None:
        memory_types = _classify_query(query)
    
    results = {
        'query': query,
        'memory_types_queried': memory_types,
        'results': {}
    }
    
    # Query each memory type
    if 'episodic' in memory_types:
        results['results']['episodic'] = retrieve_episodic(
            db_path, query, 
            t_start=kwargs.get('t_start'),
            t_end=kwargs.get('t_end'),
            limit=kwargs.get('limit', 20)
        )
    
    if 'semantic' in memory_types:
        results['results']['semantic'] = retrieve_semantic(
            db_path, query,
            entity_name=kwargs.get('entity_name'),
            limit=kwargs.get('limit', 20)
        )
    
    if 'procedural' in memory_types:
        results['results']['procedural'] = retrieve_procedural(
            db_path, query,
            limit=kwargs.get('limit', 10)
        )
    
    if 'resource' in memory_types:
        results['results']['resource'] = retrieve_resources(
            db_path, query,
            resource_type=kwargs.get('resource_type'),
            limit=kwargs.get('limit', 20)
        )
    
    if 'vault' in memory_types:
        results['results']['vault'] = retrieve_vault(
            db_path, query,
            limit=kwargs.get('limit', 10)
        )
    
    if 'prospective' in memory_types:
        results['results']['prospective'] = retrieve_prospective(
            db_path, query,
            time_window=kwargs.get('time_window'),
            include_past=kwargs.get('include_past', False),
            limit=kwargs.get('limit', 20)
        )
    
    return results


def _classify_query(query: str) -> List[str]:
    """
    Classify a query to determine which memory types to search.
    
    This is a simple keyword-based classifier. In production, this could
    use an LLM for better classification.
    
    Args:
        query: Natural language query
        
    Returns:
        List of memory type strings
    """
    query_lower = query.lower()
    types = []
    
    # Episodic keywords
    if any(word in query_lower for word in ['when', 'what happened', 'did i', 'was i', 'at', 'around', 'during', 'yesterday', 'last week']):
        types.append('episodic')
    
    # Semantic keywords
    if any(word in query_lower for word in ['who is', 'what is', 'who are', 'about', 'tell me about', 'usually', 'always', 'never']):
        types.append('semantic')
    
    # Procedural keywords
    if any(word in query_lower for word in ['how do i', 'how to', 'routine', 'process', 'steps', 'way i']):
        types.append('procedural')
    
    # Resource keywords
    if any(word in query_lower for word in ['document', 'article', 'pdf', 'link', 'url', 'invoice', 'file', 'find']):
        types.append('resource')
    
    # Vault keywords
    if any(word in query_lower for word in ['password', 'account', 'number', 'address', 'ssn', 'credit card', 'bank']):
        types.append('vault')
    
    # Prospective keywords
    if any(word in query_lower for word in ['todo', 'to do', 'need to', 'have to', 'should', 'must', 'upcoming', 'planned', 'schedule']):
        types.append('prospective')
    
    # Default to episodic and semantic if no specific type detected
    if not types:
        types = ['episodic', 'semantic']
    
    return types


def _time_overlaps(node: Dict[str, Any], t_start: Optional[float], t_end: Optional[float]) -> bool:
    """Check if a node's time range overlaps with the query time range."""
    node_start = node.get('t_start')
    node_end = node.get('t_end')
    
    if node_start is None and node_end is None:
        return True  # No time info, include it
    
    if t_start is not None and node_end is not None and node_end < t_start:
        return False
    
    if t_end is not None and node_start is not None and node_start > t_end:
        return False
    
    return True


# ============================================================================
# SEMANTIC SEARCH WITH EMBEDDINGS
# ============================================================================

def semantic_search_nodes(
    db_path: str,
    query: str,
    node_type: Optional[str] = None,
    k: int = 10,
    embedding_model: str = DEFAULT_EMBEDDING_MODEL
) -> List[Dict[str, Any]]:
    """
    Perform semantic search over nodes using embeddings.
    
    Args:
        db_path: Path to SQLite database
        query: Natural language query
        node_type: Optional filter by node type
        k: Number of results
        embedding_model: Embedding model name
        
    Returns:
        List of node dictionaries with similarity scores
    """
    if not HAS_FAISS:
        logger.warning("FAISS not available. Returning empty results.")
        return []
    
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    cur = conn.cursor()
    
    # Get nodes with embeddings
    sql = """
        SELECT n.*, e.embedding, e.dim
        FROM nodes n
        JOIN embeddings e ON n.embedding_id = e.embedding_id
        WHERE e.model = ?
    """
    params = [embedding_model]
    
    if node_type:
        sql += " AND n.type = ?"
        params.append(node_type)
    
    cur.execute(sql, params)
    rows = cur.fetchall()
    conn.close()
    
    if not rows:
        return []
    
    # Extract embeddings and build FAISS index
    nodes = []
    embeddings = []
    
    for row in rows:
        node = dict(row)
        embedding_blob = node.pop('embedding')
        dim = node.pop('dim')
        embedding = np.frombuffer(embedding_blob, dtype='float32')
        
        nodes.append(node)
        embeddings.append(embedding)
    
    embeddings_matrix = np.array(embeddings, dtype='float32')
    
    # Normalize for cosine similarity
    norms = np.linalg.norm(embeddings_matrix, axis=1, keepdims=True)
    norms[norms == 0] = 1.0
    normalized_embeddings = embeddings_matrix / norms
    
    # Build FAISS index
    dim = embeddings_matrix.shape[1]
    index = faiss.IndexFlatIP(dim)
    index.add(normalized_embeddings)
    
    # Embed query
    query_embedding = openai_embeddings.embed_texts([query], model=embedding_model)
    query_norms = np.linalg.norm(query_embedding, axis=1, keepdims=True)
    query_norms[query_norms == 0] = 1.0
    query_normalized = query_embedding / query_norms
    
    # Search
    scores, indices = index.search(query_normalized, min(k, len(nodes)))
    
    results = []
    for idx, score in zip(indices[0], scores[0]):
        node = nodes[idx].copy()
        if node.get('data_json'):
            import json
            node['data_json'] = json.loads(node['data_json'])
        node['score'] = float(score)
        results.append(node)
    
    return results

