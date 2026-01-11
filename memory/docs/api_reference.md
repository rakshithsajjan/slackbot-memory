# API Reference

## Overview

The memory system has 3 tiers + database + retrieval layers.

## Core Database

### Database Operations

```python
from core import database

# Initialize database
database.init_memory_db(db_path: str)

# Insert observations
obs_id = database.insert_observation(
    db_path, t_start, t_end, ocr_text, mini_summary, app_context
)

# Insert nodes
node_id = database.insert_node(
    db_path, node_type, title, data={}
)

# Insert edges
edge_id = database.insert_edge(
    db_path, from_node_id, to_node_id, edge_type
)
```

## Processing Tiers

**Tier 1: Real-time**
```python
from core.processing import tier1_realtime
stats = tier1_realtime.process_segments_fast(db_path, segments, video_path, clips, genai)
```

**Tier 2: Enrichment**
```python
from core.processing import tier2_enrichment
stats = tier2_enrichment.enrich_unprocessed_observations(db_path, genai)
```

**Tier 3: Consolidation**
```python
from core.processing import tier3_consolidation
stats = tier3_consolidation.consolidate_memory(db_path, genai)
```

## Retrieval

```python
from core.retrieval import strategies, query

# Retrieve by memory type
strategies.retrieve_episodic(db_path, "what happened?")
strategies.retrieve_semantic(db_path, "who is Mom?")

# Unified query
result = strategies.retrieve_memory(db_path, "your query")

# Formatted for LLM
formatted = query.query_memory(db_path, "query", format_for_llm=True)
```

See source code docstrings for complete API.

