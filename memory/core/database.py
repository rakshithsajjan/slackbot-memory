"""
Comprehensive memory database schema and core operations.

This implements the multi-layered memory architecture with:
- Layer 0: Raw evidence (blobs)
- Layer 1: Observations (searchable atomic slices)
- Layer 2: Evidence objects (structured extractions)
- Layer 3: Memory graph (nodes, edges, relationships)
- Layer 4: Strength & summaries (patterns, importance)
- Layer 5: Retrieval (handled by memory_retrieval.py)

Evidence Grounding Architecture:
Every high-level claim or relationship can trace back to raw evidence:
  Claim/Node → evidence_links → Evidence Object → Observation → Blob
  
The evidence_links table unifies all evidence grounding:
- Set node_id to link a node (entity, claim, event) to supporting evidence
- Set edge_id to link a relationship to supporting evidence
- Exactly one of {node_id, edge_id, observation_id} must be set
- This is cleaner than separate node_evidence/edge_evidence tables
- Easy to extend later for other grounding types
"""

import logging
import sqlite3
import json
from typing import List, Dict, Any, Optional, Tuple
from datetime import datetime
import numpy as np

logger = logging.getLogger(__name__)


# ============================================================================
# SCHEMA DEFINITIONS
# ============================================================================

# Layer 0: Raw Evidence Storage
# Why: Keep pointers to original video/audio/screenshots so we can always
#      "show receipts" - never lose the raw source material
SCHEMA_BLOBS = """
CREATE TABLE IF NOT EXISTS blobs (
    blob_id INTEGER PRIMARY KEY AUTOINCREMENT,
    uri TEXT NOT NULL,
    hash TEXT,
    type TEXT NOT NULL,  -- 'video', 'audio', 'screenshot', etc.
    size INTEGER,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    metadata_json TEXT  -- Additional metadata as JSON
);

CREATE INDEX IF NOT EXISTS idx_blobs_type ON blobs(type);
CREATE INDEX IF NOT EXISTS idx_blobs_created_at ON blobs(created_at);
"""

# Layer 1: Time-Indexed Observations
# Why: The timeline substrate - atomic 1-minute slices with OCR, transcript, and summary.
#      This is what makes "what happened at 5pm?" queries fast via time indexes.
#      FTS5 enables full-text search across all text content.
SCHEMA_OBSERVATIONS = """
CREATE TABLE IF NOT EXISTS observations (
    observation_id INTEGER PRIMARY KEY AUTOINCREMENT,
    t_start REAL NOT NULL,
    t_end REAL NOT NULL,
    ocr_text TEXT,
    transcript TEXT,
    mini_summary TEXT,
    app_context TEXT,  -- e.g., "WhatsApp", "Chrome", etc.
    embedding_id INTEGER,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    metadata_json TEXT
);

CREATE INDEX IF NOT EXISTS idx_observations_time ON observations(t_start, t_end);
CREATE INDEX IF NOT EXISTS idx_observations_app ON observations(app_context);

-- Link observations to blobs
CREATE TABLE IF NOT EXISTS observation_blobs (
    observation_id INTEGER NOT NULL,
    blob_id INTEGER NOT NULL,
    FOREIGN KEY(observation_id) REFERENCES observations(observation_id) ON DELETE CASCADE,
    FOREIGN KEY(blob_id) REFERENCES blobs(blob_id) ON DELETE CASCADE,
    PRIMARY KEY(observation_id, blob_id)
);

-- Full-text search for observations
CREATE VIRTUAL TABLE IF NOT EXISTS observations_fts
USING fts5(
    ocr_text,
    transcript,
    mini_summary,
    app_context,
    content='observations',
    content_rowid='observation_id'
);
"""

# Layer 2: Structured Evidence Objects
# Why: Turn "OCR soup" into queryable primitives (messages, URLs, invoices).
#      Each evidence object links back to its source observation for provenance.
#      This enables queries like "find that invoice" or "show me all messages from Mom"
SCHEMA_EVIDENCE_OBJECTS = """
CREATE TABLE IF NOT EXISTS evidence_objects (
    evidence_id INTEGER PRIMARY KEY AUTOINCREMENT,
    type TEXT NOT NULL,  -- 'message', 'call', 'meeting', 'invoice', 'document', 'url', 'article'
    t REAL NOT NULL,  -- Primary timestamp
    content_text TEXT,
    content_json TEXT,  -- Structured data as JSON
    embedding_id INTEGER,
    source_observation_id INTEGER,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY(source_observation_id) REFERENCES observations(observation_id) ON DELETE SET NULL
);

CREATE INDEX IF NOT EXISTS idx_evidence_type ON evidence_objects(type);
CREATE INDEX IF NOT EXISTS idx_evidence_time ON evidence_objects(t);
CREATE INDEX IF NOT EXISTS idx_evidence_source ON evidence_objects(source_observation_id);

-- Full-text search for evidence objects
CREATE VIRTUAL TABLE IF NOT EXISTS evidence_objects_fts
USING fts5(
    content_text,
    content='evidence_objects',
    content_rowid='evidence_id'
);
"""

# Layer 3A: Memory Graph - Nodes (Vertices)
# Why: Everything addressable is a node. Typed nodes enable different retrieval strategies:
#      - entity: people, companies, apps (semantic memory)
#      - event: what happened (episodic memory)
#      - session: longer activity periods (episodic memory)
#      - claim: facts/preferences (semantic memory)
#      - commitment: future obligations (prospective memory)
#      - procedure: how-to knowledge (procedural memory)
#      - topic: subject matters (semantic memory)
#      - artifact: resources/documents (resource memory)
SCHEMA_NODES = """
CREATE TABLE IF NOT EXISTS nodes (
    node_id INTEGER PRIMARY KEY AUTOINCREMENT,
    type TEXT NOT NULL,  -- 'entity', 'event', 'session', 'artifact', 'claim', 'commitment', 'procedure', 'topic'
    title TEXT NOT NULL,
    t_start REAL,  -- Optional start time
    t_end REAL,    -- Optional end time
    due_at REAL,   -- For commitments
    data_json TEXT,  -- Flexible data storage
    embedding_id INTEGER,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX IF NOT EXISTS idx_nodes_type ON nodes(type);
CREATE INDEX IF NOT EXISTS idx_nodes_title ON nodes(title);
CREATE INDEX IF NOT EXISTS idx_nodes_time ON nodes(t_start, t_end);

-- Full-text search for nodes
CREATE VIRTUAL TABLE IF NOT EXISTS nodes_fts
USING fts5(
    title,
    data_json,
    content='nodes',
    content_rowid='node_id'
);
"""

# Layer 3B: Memory Graph - Edges (Relationships)
# Why: Connects nodes together. Edge types express semantic relationships:
#      INVOLVES (event→person), ABOUT (event→topic), ASSERTS (claim→entity),
#      FULFILLS (event→commitment), USES (event→app), etc.
#      Temporal validity allows relationships to change over time (e.g., job changes).
SCHEMA_EDGES = """
CREATE TABLE IF NOT EXISTS edges (
    edge_id INTEGER PRIMARY KEY AUTOINCREMENT,
    from_node_id INTEGER NOT NULL,
    to_node_id INTEGER NOT NULL,
    edge_type TEXT NOT NULL,  -- 'INVOLVES', 'PART_OF', 'ABOUT', 'ASSERTS', 'REQUESTS', 'FULFILLS', etc.
    valid_from REAL,  -- Optional temporal validity
    valid_to REAL,
    confidence REAL DEFAULT 1.0,
    data_json TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY(from_node_id) REFERENCES nodes(node_id) ON DELETE CASCADE,
    FOREIGN KEY(to_node_id) REFERENCES nodes(node_id) ON DELETE CASCADE
);

CREATE INDEX IF NOT EXISTS idx_edges_from ON edges(from_node_id);
CREATE INDEX IF NOT EXISTS idx_edges_to ON edges(to_node_id);
CREATE INDEX IF NOT EXISTS idx_edges_type ON edges(edge_type);
"""

# Layer 3C: Unified Evidence Grounding
# Why: Links high-level abstractions (nodes, edges, or observations) to supporting evidence.
#      Answers "how do you know?" - every fact can cite its sources.
#      Unified table is cleaner than separate node_evidence/edge_evidence tables.
#      Set exactly one of {node_id, edge_id, observation_id} depending on what you're grounding.
SCHEMA_EVIDENCE_LINKS = """
CREATE TABLE IF NOT EXISTS evidence_links (
    node_id INTEGER,
    edge_id INTEGER,
    observation_id INTEGER,
    evidence_id INTEGER,  -- Can be NULL for entity/topic references
    weight REAL DEFAULT 1.0,
    FOREIGN KEY(node_id) REFERENCES nodes(node_id) ON DELETE CASCADE,
    FOREIGN KEY(edge_id) REFERENCES edges(edge_id) ON DELETE CASCADE,
    FOREIGN KEY(observation_id) REFERENCES observations(observation_id) ON DELETE CASCADE,
    FOREIGN KEY(evidence_id) REFERENCES evidence_objects(evidence_id) ON DELETE CASCADE
);

CREATE INDEX IF NOT EXISTS idx_evidence_links_node ON evidence_links(node_id) WHERE node_id IS NOT NULL;
CREATE INDEX IF NOT EXISTS idx_evidence_links_edge ON evidence_links(edge_id) WHERE edge_id IS NOT NULL;
CREATE INDEX IF NOT EXISTS idx_evidence_links_obs ON evidence_links(observation_id) WHERE observation_id IS NOT NULL;
CREATE INDEX IF NOT EXISTS idx_evidence_links_evidence ON evidence_links(evidence_id);
"""

# Layer 3E: Entity Aliases (Identity Resolution)
# Why: The same person might appear as "Mom", "mama", "Jane Smith", "+1-555-0100".
#      This table resolves multiple names/handles to one canonical entity node.
#      Tracks when each alias was first/last seen for temporal context.
SCHEMA_ALIASES = """
CREATE TABLE IF NOT EXISTS aliases (
    alias_id INTEGER PRIMARY KEY AUTOINCREMENT,
    entity_node_id INTEGER NOT NULL,
    alias_text TEXT NOT NULL,
    alias_type TEXT,  -- 'name', 'handle', 'phone', 'email', etc.
    first_seen_at REAL,
    last_seen_at REAL,
    evidence_id INTEGER,
    FOREIGN KEY(entity_node_id) REFERENCES nodes(node_id) ON DELETE CASCADE,
    FOREIGN KEY(evidence_id) REFERENCES evidence_objects(evidence_id) ON DELETE SET NULL
);

CREATE INDEX IF NOT EXISTS idx_aliases_entity ON aliases(entity_node_id);
CREATE INDEX IF NOT EXISTS idx_aliases_text ON aliases(alias_text);
"""

# Layer 4: Patterns (Strength & Importance)
# Why: Recognize routines without deleting history. "mom:whatsapp" seen 50 times
#      gets higher importance than one-off interactions. Retrieval count tracks
#      what's actually useful. Score = repeat_count + (retrieval_count * 2).
#      pattern_nodes and pattern_edges link patterns to the graph for context.
SCHEMA_PATTERNS = """
CREATE TABLE IF NOT EXISTS patterns (
    pattern_id INTEGER PRIMARY KEY AUTOINCREMENT,
    key TEXT NOT NULL UNIQUE,  -- e.g., 'jan:mom:whatsapp'
    repeat_count INTEGER DEFAULT 0,
    last_seen_at REAL,
    retrieval_count INTEGER DEFAULT 0,
    score REAL DEFAULT 0.0,
    summary TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX IF NOT EXISTS idx_patterns_key ON patterns(key);
CREATE INDEX IF NOT EXISTS idx_patterns_score ON patterns(score);

-- Link patterns to nodes and edges
CREATE TABLE IF NOT EXISTS pattern_nodes (
    pattern_id INTEGER NOT NULL,
    node_id INTEGER NOT NULL,
    FOREIGN KEY(pattern_id) REFERENCES patterns(pattern_id) ON DELETE CASCADE,
    FOREIGN KEY(node_id) REFERENCES nodes(node_id) ON DELETE CASCADE,
    PRIMARY KEY(pattern_id, node_id)
);

CREATE TABLE IF NOT EXISTS pattern_edges (
    pattern_id INTEGER NOT NULL,
    edge_id INTEGER NOT NULL,
    FOREIGN KEY(pattern_id) REFERENCES patterns(pattern_id) ON DELETE CASCADE,
    FOREIGN KEY(edge_id) REFERENCES edges(edge_id) ON DELETE CASCADE,
    PRIMARY KEY(pattern_id, edge_id)
);
"""

# Supporting: Embeddings Storage
# Why: Store pre-computed embedding vectors so we don't re-embed on every query.
#      Embeddings can be reused across observations, nodes, and evidence objects.
#      Stored as BLOB (binary) for space efficiency, with model tracking for versioning.
SCHEMA_EMBEDDINGS = """
CREATE TABLE IF NOT EXISTS embeddings (
    embedding_id INTEGER PRIMARY KEY AUTOINCREMENT,
    model TEXT NOT NULL,
    dim INTEGER NOT NULL,
    embedding BLOB NOT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX IF NOT EXISTS idx_embeddings_model ON embeddings(model);
"""


# ============================================================================
# DATABASE INITIALIZATION
# ============================================================================

def init_memory_db(db_path: str) -> None:
    """
    Initialize the comprehensive memory database with all tables.
    
    Args:
        db_path: Path to SQLite database file
    """
    logger.info(f"Initializing memory database: {db_path}")
    
    conn = sqlite3.connect(db_path)
    cur = conn.cursor()
    
    # Create all tables
    cur.executescript(SCHEMA_BLOBS)
    cur.executescript(SCHEMA_OBSERVATIONS)
    cur.executescript(SCHEMA_EVIDENCE_OBJECTS)
    cur.executescript(SCHEMA_NODES)
    cur.executescript(SCHEMA_EDGES)
    cur.executescript(SCHEMA_EVIDENCE_LINKS)
    cur.executescript(SCHEMA_ALIASES)
    cur.executescript(SCHEMA_PATTERNS)
    cur.executescript(SCHEMA_EMBEDDINGS)
    
    conn.commit()
    conn.close()
    
    logger.info("Memory database initialized successfully")


# ============================================================================
# LAYER 0: BLOBS (RAW EVIDENCE)
# ============================================================================

def insert_blob(
    db_path: str,
    uri: str,
    blob_type: str,
    size: Optional[int] = None,
    hash_val: Optional[str] = None,
    metadata: Optional[Dict[str, Any]] = None
) -> int:
    """
    Insert a blob reference into the database.
    
    Args:
        db_path: Path to SQLite database
        uri: URI/path to the blob (e.g., file path, S3 URL)
        blob_type: Type of blob ('video', 'audio', 'screenshot', etc.)
        size: Size in bytes
        hash_val: Hash of the blob content
        metadata: Additional metadata
        
    Returns:
        blob_id of the inserted blob
    """
    conn = sqlite3.connect(db_path)
    cur = conn.cursor()
    
    metadata_json = json.dumps(metadata) if metadata else None
    
    cur.execute(
        """
        INSERT INTO blobs (uri, type, size, hash, metadata_json)
        VALUES (?, ?, ?, ?, ?)
        """,
        (uri, blob_type, size, hash_val, metadata_json)
    )
    
    blob_id = cur.lastrowid
    conn.commit()
    conn.close()
    
    logger.debug(f"Inserted blob {blob_id}: {uri}")
    return blob_id


# ============================================================================
# LAYER 1: OBSERVATIONS (SEARCHABLE ATOMIC SLICES)
# ============================================================================

def insert_observation(
    db_path: str,
    t_start: float,
    t_end: float,
    ocr_text: Optional[str] = None,
    transcript: Optional[str] = None,
    mini_summary: Optional[str] = None,
    app_context: Optional[str] = None,
    blob_ids: Optional[List[int]] = None,
    embedding: Optional[np.ndarray] = None,
    embedding_model: Optional[str] = None,
    metadata: Optional[Dict[str, Any]] = None
) -> int:
    """
    Insert an observation (atomic time slice) into the database.
    
    Args:
        db_path: Path to SQLite database
        t_start: Start time in seconds
        t_end: End time in seconds
        ocr_text: OCR extracted text
        transcript: Audio transcript
        mini_summary: Brief summary of the observation
        app_context: Application context (e.g., "WhatsApp", "Chrome")
        blob_ids: List of blob IDs associated with this observation
        embedding: Optional embedding vector
        embedding_model: Model used for embedding
        metadata: Additional metadata
        
    Returns:
        observation_id of the inserted observation
    """
    conn = sqlite3.connect(db_path)
    cur = conn.cursor()
    
    # Insert embedding if provided
    embedding_id = None
    if embedding is not None and embedding_model is not None:
        embedding_id = _insert_embedding(cur, embedding, embedding_model)
    
    metadata_json = json.dumps(metadata) if metadata else None
    
    cur.execute(
        """
        INSERT INTO observations (t_start, t_end, ocr_text, transcript, mini_summary, 
                                 app_context, embedding_id, metadata_json)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (t_start, t_end, ocr_text, transcript, mini_summary, app_context, embedding_id, metadata_json)
    )
    
    observation_id = cur.lastrowid
    
    # Link to blobs
    if blob_ids:
        for blob_id in blob_ids:
            cur.execute(
                "INSERT INTO observation_blobs (observation_id, blob_id) VALUES (?, ?)",
                (observation_id, blob_id)
            )
    
    # Insert into FTS
    cur.execute(
        """
        INSERT INTO observations_fts(rowid, ocr_text, transcript, mini_summary, app_context)
        VALUES (?, ?, ?, ?, ?)
        """,
        (observation_id, ocr_text or '', transcript or '', mini_summary or '', app_context or '')
    )
    
    conn.commit()
    conn.close()
    
    logger.debug(f"Inserted observation {observation_id}: {t_start:.1f}s - {t_end:.1f}s")
    return observation_id


def search_observations(
    db_path: str,
    query: Optional[str] = None,
    t_start: Optional[float] = None,
    t_end: Optional[float] = None,
    app_context: Optional[str] = None,
    limit: int = 50
) -> List[Dict[str, Any]]:
    """
    Search observations by text query and/or temporal/contextual filters.
    
    Args:
        db_path: Path to SQLite database
        query: Full-text search query
        t_start: Filter by start time >= this value
        t_end: Filter by end time <= this value
        app_context: Filter by app context
        limit: Maximum results
        
    Returns:
        List of observation dictionaries
    """
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    cur = conn.cursor()
    
    if query:
        # Sanitize query for FTS5 - escape special characters
        fts_query = _sanitize_fts_query(query)
        
        # Full-text search
        sql = """
            SELECT o.* FROM observations o
            JOIN observations_fts fts ON o.observation_id = fts.rowid
            WHERE observations_fts MATCH ?
        """
        params = [fts_query]
        
        if t_start is not None:
            sql += " AND o.t_start >= ?"
            params.append(t_start)
        if t_end is not None:
            sql += " AND o.t_end <= ?"
            params.append(t_end)
        if app_context:
            sql += " AND o.app_context = ?"
            params.append(app_context)
        
        sql += " ORDER BY o.t_start DESC LIMIT ?"
        params.append(limit)
        
        cur.execute(sql, params)
    else:
        # Time-based or app-based filter
        sql = "SELECT * FROM observations WHERE 1=1"
        params = []
        
        if t_start is not None:
            sql += " AND t_start >= ?"
            params.append(t_start)
        if t_end is not None:
            sql += " AND t_end <= ?"
            params.append(t_end)
        if app_context:
            sql += " AND app_context = ?"
            params.append(app_context)
        
        sql += " ORDER BY t_start DESC LIMIT ?"
        params.append(limit)
        
        cur.execute(sql, params)
    
    rows = cur.fetchall()
    conn.close()
    
    return [dict(row) for row in rows]


# ============================================================================
# LAYER 2: EVIDENCE OBJECTS (STRUCTURED EXTRACTIONS)
# ============================================================================

def insert_evidence_object(
    db_path: str,
    evidence_type: str,
    t: float,
    content_text: Optional[str] = None,
    content_json: Optional[Dict[str, Any]] = None,
    source_observation_id: Optional[int] = None,
    embedding: Optional[np.ndarray] = None,
    embedding_model: Optional[str] = None
) -> int:
    """
    Insert an evidence object (structured extraction) into the database.
    
    Args:
        db_path: Path to SQLite database
        evidence_type: Type of evidence ('message', 'call', 'meeting', 'invoice', etc.)
        t: Primary timestamp
        content_text: Text content
        content_json: Structured data as dictionary
        source_observation_id: ID of the source observation
        embedding: Optional embedding vector
        embedding_model: Model used for embedding
        
    Returns:
        evidence_id of the inserted evidence object
    """
    conn = sqlite3.connect(db_path)
    cur = conn.cursor()
    
    # Insert embedding if provided
    embedding_id = None
    if embedding is not None and embedding_model is not None:
        embedding_id = _insert_embedding(cur, embedding, embedding_model)
    
    content_json_str = json.dumps(content_json) if content_json else None
    
    cur.execute(
        """
        INSERT INTO evidence_objects (type, t, content_text, content_json, 
                                      source_observation_id, embedding_id)
        VALUES (?, ?, ?, ?, ?, ?)
        """,
        (evidence_type, t, content_text, content_json_str, source_observation_id, embedding_id)
    )
    
    evidence_id = cur.lastrowid
    
    # Insert into FTS
    if content_text:
        cur.execute(
            "INSERT INTO evidence_objects_fts(rowid, content_text) VALUES (?, ?)",
            (evidence_id, content_text)
        )
    
    conn.commit()
    conn.close()
    
    logger.debug(f"Inserted evidence object {evidence_id}: {evidence_type}")
    return evidence_id


def get_evidence_objects(
    db_path: str,
    evidence_type: Optional[str] = None,
    t_start: Optional[float] = None,
    t_end: Optional[float] = None,
    limit: int = 100
) -> List[Dict[str, Any]]:
    """
    Retrieve evidence objects with optional filters.
    
    Args:
        db_path: Path to SQLite database
        evidence_type: Filter by evidence type
        t_start: Filter by time >= this value
        t_end: Filter by time <= this value
        limit: Maximum results
        
    Returns:
        List of evidence object dictionaries
    """
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    cur = conn.cursor()
    
    sql = "SELECT * FROM evidence_objects WHERE 1=1"
    params = []
    
    if evidence_type:
        sql += " AND type = ?"
        params.append(evidence_type)
    if t_start is not None:
        sql += " AND t >= ?"
        params.append(t_start)
    if t_end is not None:
        sql += " AND t <= ?"
        params.append(t_end)
    
    sql += " ORDER BY t DESC LIMIT ?"
    params.append(limit)
    
    cur.execute(sql, params)
    rows = cur.fetchall()
    conn.close()
    
    results = []
    for row in rows:
        obj = dict(row)
        if obj['content_json']:
            obj['content_json'] = json.loads(obj['content_json'])
        results.append(obj)
    
    return results


# ============================================================================
# LAYER 3: MEMORY GRAPH (NODES & EDGES)
# ============================================================================

def insert_node(
    db_path: str,
    node_type: str,
    title: str,
    t_start: Optional[float] = None,
    t_end: Optional[float] = None,
    due_at: Optional[float] = None,
    data: Optional[Dict[str, Any]] = None,
    embedding: Optional[np.ndarray] = None,
    embedding_model: Optional[str] = None
) -> int:
    """
    Insert a node into the memory graph.
    
    Args:
        db_path: Path to SQLite database
        node_type: Type of node ('entity', 'event', 'session', 'artifact', 'claim', 
                   'commitment', 'procedure', 'topic')
        title: Node title/name
        t_start: Optional start time
        t_end: Optional end time
        due_at: Due date for commitments
        data: Additional data as dictionary
        embedding: Optional embedding vector
        embedding_model: Model used for embedding
        
    Returns:
        node_id of the inserted node
    """
    conn = sqlite3.connect(db_path)
    cur = conn.cursor()
    
    # Insert embedding if provided
    embedding_id = None
    if embedding is not None and embedding_model is not None:
        embedding_id = _insert_embedding(cur, embedding, embedding_model)
    
    data_json = json.dumps(data) if data else None
    
    cur.execute(
        """
        INSERT INTO nodes (type, title, t_start, t_end, due_at, data_json, embedding_id)
        VALUES (?, ?, ?, ?, ?, ?, ?)
        """,
        (node_type, title, t_start, t_end, due_at, data_json, embedding_id)
    )
    
    node_id = cur.lastrowid
    
    # Insert into FTS
    cur.execute(
        "INSERT INTO nodes_fts(rowid, title, data_json) VALUES (?, ?, ?)",
        (node_id, title, data_json or '')
    )
    
    conn.commit()
    conn.close()
    
    logger.debug(f"Inserted node {node_id}: {node_type} - {title}")
    return node_id


def insert_edge(
    db_path: str,
    from_node_id: int,
    to_node_id: int,
    edge_type: str,
    valid_from: Optional[float] = None,
    valid_to: Optional[float] = None,
    confidence: float = 1.0,
    data: Optional[Dict[str, Any]] = None
) -> int:
    """
    Insert an edge between two nodes in the memory graph.
    
    Args:
        db_path: Path to SQLite database
        from_node_id: Source node ID
        to_node_id: Target node ID
        edge_type: Type of edge ('INVOLVES', 'PART_OF', 'ABOUT', 'ASSERTS', etc.)
        valid_from: Optional temporal validity start
        valid_to: Optional temporal validity end
        confidence: Confidence score (0.0 to 1.0)
        data: Additional data as dictionary
        
    Returns:
        edge_id of the inserted edge
    """
    conn = sqlite3.connect(db_path)
    cur = conn.cursor()
    
    data_json = json.dumps(data) if data else None
    
    cur.execute(
        """
        INSERT INTO edges (from_node_id, to_node_id, edge_type, valid_from, valid_to, 
                          confidence, data_json)
        VALUES (?, ?, ?, ?, ?, ?, ?)
        """,
        (from_node_id, to_node_id, edge_type, valid_from, valid_to, confidence, data_json)
    )
    
    edge_id = cur.lastrowid
    conn.commit()
    conn.close()
    
    logger.debug(f"Inserted edge {edge_id}: {from_node_id} --{edge_type}-> {to_node_id}")
    return edge_id


def link_evidence(
    db_path: str,
    evidence_id: int,
    node_id: Optional[int] = None,
    edge_id: Optional[int] = None,
    observation_id: Optional[int] = None,
    weight: float = 1.0
) -> None:
    """
    Link evidence to a node, edge, or observation.
    
    Args:
        db_path: Path to SQLite database
        evidence_id: ID of the evidence object
        node_id: Optional node to link (exactly one of node_id/edge_id/observation_id required)
        edge_id: Optional edge to link
        observation_id: Optional observation to link
        weight: Evidence weight/strength
    """
    # Allow either evidence_id OR node reference (for entity/topic links)
    if evidence_id is None:
        # This is a node reference link (entity/topic to observation)
        evidence_id_val = None
    else:
        evidence_id_val = evidence_id
    
    # Validate at least one target is set
    targets_set = sum([node_id is not None, edge_id is not None, observation_id is not None])
    if targets_set == 0:
        raise ValueError("At least one of node_id, edge_id, or observation_id must be set")
    
    conn = sqlite3.connect(db_path)
    cur = conn.cursor()
    cur.execute(
        """
        INSERT OR REPLACE INTO evidence_links 
        (node_id, edge_id, observation_id, evidence_id, weight) 
        VALUES (?, ?, ?, ?, ?)
        """,
        (node_id, edge_id, observation_id, evidence_id_val, weight)
    )
    conn.commit()
    conn.close()


# Convenience functions
def link_node_evidence(db_path: str, node_id: int, evidence_id: int, weight: float = 1.0) -> None:
    """Link a node to supporting evidence."""
    link_evidence(db_path, evidence_id, node_id=node_id, weight=weight)


def link_edge_evidence(db_path: str, edge_id: int, evidence_id: int, weight: float = 1.0) -> None:
    """Link an edge to supporting evidence."""
    link_evidence(db_path, evidence_id, edge_id=edge_id, weight=weight)


def link_node_to_observation(db_path: str, node_id: int, observation_id: int) -> None:
    """
    Link a node (entity/topic) to an observation.
    
    This is a workaround since evidence_links requires evidence_id.
    We use a NULL evidence_id to indicate this is a reference link.
    """
    conn = sqlite3.connect(db_path)
    cur = conn.cursor()
    cur.execute(
        """
        INSERT OR IGNORE INTO evidence_links 
        (node_id, edge_id, observation_id, evidence_id, weight) 
        VALUES (?, NULL, ?, NULL, 1.0)
        """,
        (node_id, observation_id)
    )
    conn.commit()
    conn.close()


def get_nodes(
    db_path: str,
    node_type: Optional[str] = None,
    title_query: Optional[str] = None,
    limit: int = 100
) -> List[Dict[str, Any]]:
    """
    Retrieve nodes with optional filters.
    
    Args:
        db_path: Path to SQLite database
        node_type: Filter by node type
        title_query: FTS query on title
        limit: Maximum results
        
    Returns:
        List of node dictionaries
    """
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    cur = conn.cursor()
    
    if title_query:
        # Sanitize query for FTS5
        fts_query = _sanitize_fts_query(title_query)
        
        sql = """
            SELECT n.* FROM nodes n
            JOIN nodes_fts fts ON n.node_id = fts.rowid
            WHERE nodes_fts MATCH ?
        """
        params = [fts_query]
        
        if node_type:
            sql += " AND n.type = ?"
            params.append(node_type)
        
        sql += " LIMIT ?"
        params.append(limit)
    else:
        sql = "SELECT * FROM nodes WHERE 1=1"
        params = []
        
        if node_type:
            sql += " AND type = ?"
            params.append(node_type)
        
        sql += " ORDER BY created_at DESC LIMIT ?"
        params.append(limit)
    
    cur.execute(sql, params)
    rows = cur.fetchall()
    conn.close()
    
    results = []
    for row in rows:
        node = dict(row)
        if node['data_json']:
            node['data_json'] = json.loads(node['data_json'])
        results.append(node)
    
    return results


def get_node_edges(
    db_path: str,
    node_id: int,
    direction: str = 'both',  # 'in', 'out', 'both'
    edge_type: Optional[str] = None
) -> List[Dict[str, Any]]:
    """
    Get edges connected to a node.
    
    Args:
        db_path: Path to SQLite database
        node_id: Node ID to query
        direction: Edge direction ('in', 'out', 'both')
        edge_type: Optional filter by edge type
        
    Returns:
        List of edge dictionaries
    """
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    cur = conn.cursor()
    
    if direction == 'out':
        sql = "SELECT * FROM edges WHERE from_node_id = ?"
        params = [node_id]
    elif direction == 'in':
        sql = "SELECT * FROM edges WHERE to_node_id = ?"
        params = [node_id]
    else:  # both
        sql = "SELECT * FROM edges WHERE from_node_id = ? OR to_node_id = ?"
        params = [node_id, node_id]
    
    if edge_type:
        sql += " AND edge_type = ?"
        params.append(edge_type)
    
    cur.execute(sql, params)
    rows = cur.fetchall()
    conn.close()
    
    results = []
    for row in rows:
        edge = dict(row)
        if edge['data_json']:
            edge['data_json'] = json.loads(edge['data_json'])
        results.append(edge)
    
    return results


# ============================================================================
# LAYER 4: PATTERNS (STRENGTH & SUMMARIES)
# ============================================================================

def upsert_pattern(
    db_path: str,
    key: str,
    increment_repeat: bool = True,
    increment_retrieval: bool = False,
    summary: Optional[str] = None
) -> int:
    """
    Insert or update a pattern.
    
    Args:
        db_path: Path to SQLite database
        key: Pattern key (e.g., 'jan:mom:whatsapp')
        increment_repeat: Whether to increment repeat_count
        increment_retrieval: Whether to increment retrieval_count
        summary: Optional summary text
        
    Returns:
        pattern_id
    """
    conn = sqlite3.connect(db_path)
    cur = conn.cursor()
    
    # Get current time as seconds since epoch
    import time
    current_time = time.time()
    
    # Check if pattern exists
    cur.execute("SELECT pattern_id, repeat_count, retrieval_count FROM patterns WHERE key = ?", (key,))
    row = cur.fetchone()
    
    if row:
        pattern_id, repeat_count, retrieval_count = row
        
        new_repeat = repeat_count + 1 if increment_repeat else repeat_count
        new_retrieval = retrieval_count + 1 if increment_retrieval else retrieval_count
        new_score = new_repeat + (new_retrieval * 2)  # Weight retrievals more
        
        updates = ["last_seen_at = ?", "score = ?"]
        params = [current_time, new_score]
        
        if increment_repeat:
            updates.append("repeat_count = ?")
            params.append(new_repeat)
        if increment_retrieval:
            updates.append("retrieval_count = ?")
            params.append(new_retrieval)
        if summary:
            updates.append("summary = ?")
            params.append(summary)
        
        params.append(pattern_id)
        
        cur.execute(
            f"UPDATE patterns SET {', '.join(updates)} WHERE pattern_id = ?",
            params
        )
    else:
        cur.execute(
            """
            INSERT INTO patterns (key, repeat_count, retrieval_count, last_seen_at, score, summary)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (key, 1 if increment_repeat else 0, 1 if increment_retrieval else 0, 
             current_time, 1.0, summary)
        )
        pattern_id = cur.lastrowid
    
    conn.commit()
    conn.close()
    
    return pattern_id


def link_pattern_node(db_path: str, pattern_id: int, node_id: int) -> None:
    """Link a pattern to a node."""
    conn = sqlite3.connect(db_path)
    cur = conn.cursor()
    cur.execute(
        "INSERT OR IGNORE INTO pattern_nodes (pattern_id, node_id) VALUES (?, ?)",
        (pattern_id, node_id)
    )
    conn.commit()
    conn.close()


def get_top_patterns(db_path: str, limit: int = 20) -> List[Dict[str, Any]]:
    """Get top patterns by score."""
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    cur = conn.cursor()
    
    cur.execute(
        "SELECT * FROM patterns ORDER BY score DESC, last_seen_at DESC LIMIT ?",
        (limit,)
    )
    
    rows = cur.fetchall()
    conn.close()
    
    return [dict(row) for row in rows]


# ============================================================================
# ALIASES (ENTITY RESOLUTION)
# ============================================================================

def insert_alias(
    db_path: str,
    entity_node_id: int,
    alias_text: str,
    alias_type: Optional[str] = None,
    first_seen_at: Optional[float] = None,
    last_seen_at: Optional[float] = None,
    evidence_id: Optional[int] = None
) -> int:
    """
    Insert an alias for an entity.
    
    Args:
        db_path: Path to SQLite database
        entity_node_id: ID of the entity node
        alias_text: The alias text (name, handle, etc.)
        alias_type: Type of alias ('name', 'handle', 'phone', 'email', etc.)
        first_seen_at: When first observed
        last_seen_at: When last observed
        evidence_id: Optional supporting evidence
        
    Returns:
        alias_id
    """
    conn = sqlite3.connect(db_path)
    cur = conn.cursor()
    
    cur.execute(
        """
        INSERT INTO aliases (entity_node_id, alias_text, alias_type, first_seen_at, 
                            last_seen_at, evidence_id)
        VALUES (?, ?, ?, ?, ?, ?)
        """,
        (entity_node_id, alias_text, alias_type, first_seen_at, last_seen_at, evidence_id)
    )
    
    alias_id = cur.lastrowid
    conn.commit()
    conn.close()
    
    return alias_id


def find_entity_by_alias(db_path: str, alias_text: str) -> Optional[int]:
    """
    Find an entity node ID by alias text.
    
    Args:
        db_path: Path to SQLite database
        alias_text: The alias to search for
        
    Returns:
        entity_node_id if found, None otherwise
    """
    conn = sqlite3.connect(db_path)
    cur = conn.cursor()
    
    cur.execute(
        "SELECT entity_node_id FROM aliases WHERE alias_text = ? LIMIT 1",
        (alias_text,)
    )
    
    row = cur.fetchone()
    conn.close()
    
    return row[0] if row else None


# ============================================================================
# HELPER FUNCTIONS
# ============================================================================

def _insert_embedding(
    cur: sqlite3.Cursor,
    embedding: np.ndarray,
    model: str
) -> int:
    """
    Insert an embedding vector and return its ID.
    
    Args:
        cur: SQLite cursor
        embedding: 1D numpy array
        model: Model name
        
    Returns:
        embedding_id
    """
    if embedding.ndim != 1:
        raise ValueError("Expected a 1D embedding vector")
    
    dim = int(embedding.shape[0])
    embedding_f32 = embedding.astype("float32")
    blob = embedding_f32.tobytes()
    
    cur.execute(
        "INSERT INTO embeddings (model, dim, embedding) VALUES (?, ?, ?)",
        (model, dim, blob)
    )
    
    return cur.lastrowid


def get_embedding(db_path: str, embedding_id: int) -> Optional[np.ndarray]:
    """Retrieve an embedding vector by ID."""
    conn = sqlite3.connect(db_path)
    cur = conn.cursor()
    
    cur.execute("SELECT embedding, dim FROM embeddings WHERE embedding_id = ?", (embedding_id,))
    row = cur.fetchone()
    conn.close()
    
    if row:
        blob, dim = row
        return np.frombuffer(blob, dtype="float32")
    return None


def _sanitize_fts_query(query: str) -> str:
    """
    Sanitize a query string for FTS5 search.
    
    FTS5 has special characters that need to be quoted or escaped:
    - Double quotes for phrase search
    - Special chars: + - * ( ) " ? : etc.
    
    Args:
        query: Raw query string
        
    Returns:
        Sanitized query safe for FTS5 MATCH
    """
    # Remove or escape FTS5 special characters
    # Simple approach: just extract words and OR them together
    import re
    
    # Extract alphanumeric words (3+ chars)
    words = re.findall(r'\b\w{3,}\b', query.lower())
    
    if not words:
        # Fallback: quote the entire query
        return f'"{query}"'
    
    # Join with OR for broader matching
    return ' OR '.join(words)

