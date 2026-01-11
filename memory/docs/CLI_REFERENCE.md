# CLI Reference

## Unified Command: `cli/memory.py`

All commands through one interface.

### Process Video

```bash
# Fast mode (real-time, for live streaming)
python cli/memory.py process --video recording.mp4 --db memory.sqlite --fast

# Full mode (creates everything immediately)
python cli/memory.py process --video recording.mp4 --db memory.sqlite

# Options
--segment-duration 10      # Segment size in seconds
--ocr-workers 4            # Parallel OCR processes
--fps 2.0                  # Downsampling FPS
--skip-graph               # Observations only, no extraction
--keep-downsampled         # Keep intermediate video
```

### Enrich Observations

```bash
# One-time enrichment
python cli/memory.py enrich --db memory.sqlite

# Continuous watching (for live streaming)
python cli/memory.py enrich --db memory.sqlite --watch

# Options
--batch-size 10           # Observations per batch
--interval 30             # Check interval (seconds)
```

### Consolidate Memory

```bash
# Dry run (see what would happen)
python cli/memory.py consolidate --db memory.sqlite --dry-run

# Run all consolidation steps
python cli/memory.py consolidate --db memory.sqlite

# Run specific steps
python cli/memory.py consolidate --db memory.sqlite --entities-only
python cli/memory.py consolidate --db memory.sqlite --sessions-only
python cli/memory.py consolidate --db memory.sqlite --patterns-only
```

### Query

```bash
# Natural language query
python cli/memory.py query --db memory.sqlite --query "what did I do at 5pm?"

# Query about a person
python cli/memory.py query --db memory.sqlite --who "Mom"

# Show upcoming commitments
python cli/memory.py query --db memory.sqlite --whats-next
```

### Statistics

```bash
python cli/memory.py stats --db memory.sqlite
```

### Web Interface

```bash
# Start web server
python cli/memory.py web --db memory.sqlite

# Custom port
python cli/memory.py web --db memory.sqlite --port 8080

# Options
--host 0.0.0.0           # Bind to all interfaces
--debug                  # Enable debug mode
```

## Complete Workflow

### For Live Streaming:

```bash
# Terminal 1: Process video as it arrives
python cli/memory.py process --video stream.mp4 --db live.sqlite --fast

# Terminal 2: Continuous enrichment
python cli/memory.py enrich --db live.sqlite --watch

# Periodically (cron job):
python cli/memory.py consolidate --db live.sqlite
```

### For Batch Processing:

```bash
# Process all at once
python cli/memory.py process --video recording.mp4 --db batch.sqlite

# View results
python cli/memory.py stats --db batch.sqlite
python cli/memory.py web --db batch.sqlite
```

## Legacy Commands

Old individual scripts still work:
```bash
python cli/process_video.py --video X.mp4 --db Y.sqlite --fast
python cli/enrich_observations.py --db Y.sqlite
python cli/consolidate.py --db Y.sqlite
python cli/query.py --db Y.sqlite --query "what?"
```

