# Memory System

Multi-layered memory architecture for storing and retrieving digital life from screen recordings.

## Quick Start

```bash
# Install
pip install -r requirements.txt
export GEMINI_API_KEY=your_key
export OPENAI_API_KEY=your_key

# Process video (fast mode for live streaming)
python cli/memory.py process --video recording.mp4 --db memory.sqlite --fast

# Enrich in background
python cli/memory.py enrich --db memory.sqlite --watch

# Consolidate periodically
python cli/memory.py consolidate --db memory.sqlite

# Query
python cli/memory.py query --db memory.sqlite --query "what happened?"

# Visualize
python cli/memory.py web --db memory.sqlite
```

## 3-Tier Architecture

### Tier 1: Real-time Processing
```bash
python cli/memory.py process --video X.mp4 --db Y.sqlite --fast
```
- **Latency**: ~2-3s per 10s segment
- **Creates**: Observations with activity summaries
- **Use for**: Live streaming from phone

### Tier 2: Async Enrichment
```bash
python cli/memory.py enrich --db Y.sqlite --watch
```
- **Runs**: Continuously in background
- **Creates**: Entities, evidence, sessions, edges
- **Context**: Full memory awareness (no duplicates)
- **Use for**: Background processing

### Tier 3: Consolidation
```bash
python cli/memory.py consolidate --db Y.sqlite
```
- **Runs**: Daily or weekly
- **Does**: Deduplication, session merging, pattern detection
- **Use for**: Periodic cleanup

## Structure

```
memory/
├── cli/
│   └── memory.py          # Unified CLI (all commands)
├── core/
│   ├── database.py        # SQLite schema & operations
│   ├── processing/
│   │   ├── tier1_realtime.py      # Fast write
│   │   ├── tier2_enrichment.py    # Async enrichment
│   │   ├── tier3_consolidation.py # Cleanup
│   │   └── utils/                 # Video, OCR, embeddings
│   └── retrieval/         # Query strategies
├── tests/                 # Tests, examples, web UI
└── docs/                  # Documentation
```

## Memory Types

| Type | Example Query |
|------|---------------|
| Episodic | "What did I do at 5pm?" |
| Semantic | "Who is Mom?" |
| Procedural | "How do I write updates?" |
| Resource | "Find that invoice" |
| Prospective | "What's due next week?" |

## Features

✅ Real-time processing (~2-3s latency)  
✅ Full memory context (no duplicates)  
✅ Automatic deduplication  
✅ Session management  
✅ Pattern recognition  
✅ Interactive web visualization  
✅ Live streaming ready  

## Documentation

- [CLI Reference](docs/CLI_REFERENCE.md) - All commands and options
- [API Reference](docs/api_reference.md) - Code API
- [Architecture](docs/ARCHITECTURE.md) - Technical details
- [Web Interface](docs/web_interface.md) - Visualization guide

## Requirements

- Python 3.8+
- SQLite 3.9+ (FTS5)
- FFmpeg, Tesseract OCR
- API keys: Gemini, OpenAI

---

**Built with**: Python • SQLite • OpenAI • Google Gemini • FAISS • Flask • Vis.js
