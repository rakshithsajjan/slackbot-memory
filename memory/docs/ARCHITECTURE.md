# Memory System Architecture

## Visual Overview

```
┌─────────────────────────────────────────────────────────────────┐
│                        USER QUERIES                              │
│  "What did I do at 5pm?" │ "Who is Mom?" │ "How do I X?"       │
└──────────────────┬──────────────────────────────────────────────┘
                   │
                   ▼
┌─────────────────────────────────────────────────────────────────┐
│                   LAYER 5: RETRIEVAL ROUTER                      │
│  ┌──────────┬──────────┬──────────┬──────────┬──────────┐      │
│  │Episodic  │Semantic  │Procedural│Resource  │Prospective│      │
│  │  Query   │  Query   │  Query   │  Query   │   Query   │      │
│  └──────────┴──────────┴──────────┴──────────┴──────────┘      │
└──────────────────┬──────────────────────────────────────────────┘
                   │
                   ▼
┌─────────────────────────────────────────────────────────────────┐
│              LAYER 4: STRENGTH & SUMMARIES                       │
│  ┌────────────────────────────────────────────────┐             │
│  │  Patterns: repeat_count, retrieval_count, score│             │
│  │  "mom:whatsapp" → 50 times, score: 120         │             │
│  └────────────────────────────────────────────────┘             │
└──────────────────┬──────────────────────────────────────────────┘
                   │
                   ▼
┌─────────────────────────────────────────────────────────────────┐
│                LAYER 3: MEMORY GRAPH                             │
│  ┌──────────┐        ┌──────────┐        ┌──────────┐          │
│  │  Entity  │        │  Event   │        │  Topic   │          │
│  │   Mom    │◄───────│ WhatsApp │───────►│  Family  │          │
│  └──────────┘ INVOLVES│   Chat   │ ABOUT  └──────────┘          │
│       │              └──────────┘                               │
│       │ ASSERTS            │                                    │
│       ▼                    │ grounded by                        │
│  ┌──────────┐              │                                    │
│  │  Claim   │              │                                    │
│  │"Fashion  │              │                                    │
│  │Designer" │              │                                    │
│  └──────────┘              │                                    │
└────────────────────────────┼────────────────────────────────────┘
                             │
                             ▼
┌─────────────────────────────────────────────────────────────────┐
│           LAYER 2: EVIDENCE OBJECTS                              │
│  ┌──────────────┐  ┌──────────────┐  ┌──────────────┐          │
│  │   Message    │  │     URL      │  │   Document   │          │
│  │"Hey Mom..."  │  │ example.com  │  │  invoice.pdf │          │
│  └──────────────┘  └──────────────┘  └──────────────┘          │
└──────────────────┬──────────────────────────────────────────────┘
                   │
                   ▼
┌─────────────────────────────────────────────────────────────────┐
│            LAYER 1: OBSERVATIONS                                 │
│  ┌─────────────────────────────────────────────────────────┐    │
│  │ Time: 0-60s │ App: WhatsApp │ OCR: "Hey Mom..."        │    │
│  │ Summary: Chatting with Mom │ Embedding: [...]          │    │
│  └─────────────────────────────────────────────────────────┘    │
│  ┌─────────────────────────────────────────────────────────┐    │
│  │ Time: 120-180s │ App: Chrome │ OCR: "AI Agents..."     │    │
│  │ Summary: Reading about AI │ Embedding: [...]           │    │
│  └─────────────────────────────────────────────────────────┘    │
└──────────────────┬──────────────────────────────────────────────┘
                   │
                   ▼
┌─────────────────────────────────────────────────────────────────┐
│              LAYER 0: RAW EVIDENCE                               │
│  ┌──────────────────────────────────────────────────────────┐   │
│  │  Blobs: video files, audio files, screenshots           │   │
│  │  URI: /path/to/video.mp4                                │   │
│  │  Type: video │ Size: 1.2GB │ Hash: abc123...           │   │
│  └──────────────────────────────────────────────────────────┘   │
└─────────────────────────────────────────────────────────────────┘
```

## 3-Tier Processing Pipeline

### Tier 1: Real-time Write (~2-3s latency)

```
Video (10s buffer)
    │
    ▼
[Downsample & OCR] - Tesseract
    │
    ▼
[Fixed 10s Segments]
    │
    ▼
[Fast Gemini Call] - Activity summaries only
    │
    ▼
[Create Observations] - Marked processed=false
    │
    ✅ Immediately queryable
```

### Tier 2: Async Enrichment (background)

```
[Find Unprocessed Observations]
    │
    ▼
[Retrieve Memory Context]
    ├──► Last 3 observations
    └──► Existing entities in DB
    │
    ▼
[Full Gemini Call] - With context
    │
    ├──► Entities (create new or reuse existing)
    ├──► Evidence (messages, URLs, commitments)
    ├──► Topics
    ├──► Sessions (continue, new, or close)
    │
    ▼
[Create Graph Nodes & Edges]
    │
    ▼
[Mark as processed=true]
```

### Tier 3: Consolidation (periodic)

```
[Daily/Weekly Job]
    │
    ├──► [Entity Deduplication]
    │    └──► Merge "Mom" + "mom" → one entity
    │
    ├──► [Session Consolidation]
    │    └──► Merge fragmented sessions
    │
    ├──► [Pattern Detection]
    │    └──► "mom:whatsapp" → routine
    │
    └──► [Memory Compression]
         └──► Archive old observations
```

### 2. Query Pipeline

```
User Query: "What did I talk to Mom about?"
    │
    ▼
[Query Classifier]
    │
    ├──► Episodic? ✓
    ├──► Semantic? ✓
    └──► Procedural? ✗
    │
    ▼
[Parallel Retrieval]
    │
    ├──► [Episodic Retrieval]
    │    └──► Search observations by time + text
    │         └──► Get events with "Mom"
    │
    ├──► [Semantic Retrieval]
    │    └──► Find "Mom" entity
    │         └──► Get all edges to/from Mom
    │              └──► Get related topics
    │
    ▼
[Merge & Rank Results]
    │
    ▼
[Format for LLM]
    │
    ▼
Formatted Context
    │
    ▼
[LLM generates answer]
    │
    ▼
Response to user
```

## Database Schema Relationships

```
                    embeddings
                        ▲
                        │ (embedding_id)
                        │
        ┌───────────────┼───────────────┐
        │               │               │
    observations   evidence_objects   nodes
        │               │               │
        │               │               │
        ▼               ▼               ▼
observation_blobs  node_evidence   edges
        │                               │
        ▼                               ▼
     blobs                        edge_evidence
                                        │
                                        ▼
                                  evidence_objects

    aliases ──► nodes (entity_node_id)

    patterns ──┬──► pattern_nodes ──► nodes
               └──► pattern_edges ──► edges
```

## Memory Type Mapping

### Episodic Memory
- **Primary**: `observations` (time-indexed)
- **Secondary**: `nodes` (type='event', type='session')
- **Retrieval**: Time-based + semantic search

### Semantic Memory
- **Primary**: `nodes` (type='entity', type='claim', type='topic')
- **Secondary**: `edges` (relationships), `aliases` (entity resolution)
- **Retrieval**: Entity-centric + graph traversal

### Procedural Memory
- **Primary**: `nodes` (type='procedure')
- **Secondary**: `patterns` (routines)
- **Retrieval**: Pattern matching + semantic search

### Resource Memory
- **Primary**: `evidence_objects` (type='document', 'url', 'article', 'invoice')
- **Secondary**: `nodes` (type='artifact')
- **Retrieval**: Full-text search + semantic search

### Vault Memory
- **Primary**: `nodes` (type='claim' with sensitive tag)
- **Secondary**: `evidence_objects` (with encryption metadata)
- **Retrieval**: Same as semantic but with auth checks

### Prospective Memory
- **Primary**: `nodes` (type='commitment')
- **Secondary**: `edges` (type='FULFILLS')
- **Retrieval**: Time-based (due_at) + status tracking

## Key Design Patterns

### 1. Evidence Grounding
Every high-level node/edge can link back to evidence objects, which link to observations, which link to blobs.

```
Claim: "Mom is a fashion designer"
    └──► node_evidence ──► evidence_object (message)
              └──► source_observation_id ──► observation
                        └──► observation_blobs ──► blob
```

### 2. Entity Resolution
Multiple names/handles resolve to one canonical entity.

```
Entity: Mom (node_id=5)
    └──► aliases
         ├──► "Mom"
         ├──► "mama"
         └──► "+1-555-0100"
```

### 3. Temporal Validity
Relationships can be time-bound.

```
Edge: User --WORKS_AT--> Company A
    valid_from: 2020-01-01
    valid_to: 2023-06-30

Edge: User --WORKS_AT--> Company B
    valid_from: 2023-07-01
    valid_to: NULL (current)
```

### 4. Pattern Recognition
Repeated interactions become patterns with importance scores.

```
Pattern: "mom:whatsapp"
    repeat_count: 50
    retrieval_count: 10
    score: 70 (50 + 10*2)
    └──► pattern_nodes
         ├──► node_id: 5 (Mom entity)
         └──► node_id: 12 (WhatsApp entity)
```

## File Structure

```
memory/
├── cli/
│   └── memory.py              # Unified CLI (all commands)
├── core/
│   ├── database.py            # SQLite schema & operations
│   ├── processing/
│   │   ├── tier1_realtime.py      # Fast write
│   │   ├── tier2_enrichment.py    # Async enrichment
│   │   ├── tier3_consolidation.py # Cleanup
│   │   ├── processor.py           # Shared functions
│   │   └── utils/                 # Video, OCR, embeddings
│   └── retrieval/             # Query strategies
│       ├── strategies.py
│       └── query.py
├── tests/                     # Tests, examples, web UI
├── docs/                      # Documentation
└── requirements.txt           # Dependencies
```

## API Usage

### Tier 1: Real-time Processing

```python
from core.processing import tier1_realtime

stats = tier1_realtime.process_segments_fast(
    db_path, segments, video_path, clips, genai_client
)
```

### Tier 2: Async Enrichment

```python
from core.processing import tier2_enrichment

stats = tier2_enrichment.enrich_unprocessed_observations(
    db_path, genai_client, batch_size=10
)
```

### Tier 3: Consolidation

```python
from core.processing import tier3_consolidation

stats = tier3_consolidation.consolidate_memory(
    db_path, genai_client, dry_run=False
)
```

### Database Operations

```python
from core import database

# Create observation
database.insert_observation(db_path, t_start, t_end, ocr_text, mini_summary)

# Create entity
database.insert_node(db_path, 'entity', 'Mom', data={'type': 'person'})

# Create edge
database.insert_edge(db_path, from_id, to_id, 'INVOLVES')
```

### Query Interface

```python
from core.retrieval import query, strategies

# High-level
result = query.query_memory(db_path, "what happened?")

# Specific memory types
strategies.retrieve_episodic(db_path, "what did I do?")
strategies.retrieve_semantic(db_path, "who is Mom?")
```

### Unified CLI

```bash
python cli/memory.py process --video X.mp4 --db Y.sqlite --fast
python cli/memory.py enrich --db Y.sqlite --watch
python cli/memory.py consolidate --db Y.sqlite
python cli/memory.py query --db Y.sqlite --query "what?"
python cli/memory.py stats --db Y.sqlite
python cli/memory.py web --db Y.sqlite
```

## Performance Characteristics

### Time Complexity
- **Observation lookup by time**: O(log N) with index
- **FTS search**: O(M) where M = matching documents
- **Semantic search**: O(N * D) for FAISS, where D = embedding dim
- **Graph traversal**: O(E) where E = edges from node

### Space Complexity
- **Observations**: ~500 bytes each
- **Embeddings**: 1536 * 4 bytes = 6KB (OpenAI text-embedding-3-small)
- **Nodes**: ~200-500 bytes each
- **Edges**: ~100 bytes each

### Scalability
- **SQLite**: Handles millions of rows efficiently
- **FAISS**: In-memory index, scales to 100K+ vectors
- **For larger scale**: Consider PostgreSQL + pgvector, or separate vector DB

## Extension Points

### Add Custom Evidence Types

Edit the extraction prompt in `tier2_enrichment.py`:
```python
CONTEXTUAL_EXTRACTION_PROMPT = """
...
Evidence Types:
- message, url, document, call, meeting, commitment
- your_custom_type  # Add here
...
"""
```

### Add Custom Node Types

```python
from core import database

# Just use the database API with your custom type
database.insert_node(
    db_path,
    node_type='location',  # Any custom type
    title='San Francisco',
    data={'coordinates': [37.7749, -122.4194]}
)
```

### Extend Consolidation

Add custom deduplication logic in `tier3_consolidation.py`:
```python
def your_custom_consolidation(db_path):
    # Your logic here
    pass
```

---

**Last Updated**: December 2025

