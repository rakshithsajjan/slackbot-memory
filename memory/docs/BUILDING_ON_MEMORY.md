# Building on the Memory System

Guide for integrating the memory system into your own applications.

## Installation as Package

### Option 1: Local Development

```bash
# In your project directory
pip install -e /path/to/memory

# Or add to requirements.txt
-e /path/to/memory
```

### Option 2: Import Directly

```bash
# Add memory to your Python path
export PYTHONPATH="/path/to/memory:$PYTHONPATH"

# In your code
import sys
sys.path.insert(0, '/path/to/memory')
from core import database
from core.processing import tier2_enrichment
from core.retrieval import query
```

## Example: Slack Bot for User Responsibilities & TODOs

### Architecture

```
Slack Messages → Your Bot → Memory System → User Graph
                              ↓
                    Database per user
                    user_john.sqlite
                    user_jane.sqlite
```

### Implementation

**1. Setup (slack_memory_bot.py)**

```python
import sys
sys.path.insert(0, '/path/to/memory')

from core import database
from core.retrieval import query, strategies

# Initialize database per user
def init_user_memory(user_id):
    db_path = f"memories/user_{user_id}.sqlite"
    database.init_memory_db(db_path)
    return db_path
```

**2. Ingest Slack Messages**

```python
from datetime import datetime
import time

def process_slack_message(user_id, message, channel, timestamp):
    """Process a Slack message into the memory system."""
    db_path = f"memories/user_{user_id}.sqlite"
    
    # Create observation
    obs_id = database.insert_observation(
        db_path,
        t_start=timestamp,
        t_end=timestamp + 1,  # 1 second duration
        ocr_text=message['text'],
        mini_summary=f"Slack message in #{channel}",
        app_context="Slack",
        metadata={
            'channel': channel,
            'user': message['user'],
            'thread_ts': message.get('thread_ts'),
            'processed': False  # Mark for enrichment
        }
    )
    
    return obs_id

# Batch process
def ingest_slack_history(user_id, messages):
    """Ingest user's Slack history."""
    for msg in messages:
        process_slack_message(
            user_id,
            msg,
            msg['channel'],
            msg['ts']
        )
```

**3. Extract Responsibilities & TODOs (Custom Extraction)**

Instead of video-based extraction, create Slack-specific extraction:

```python
import google.generativeai as genai

SLACK_EXTRACTION_PROMPT = """
Analyze this Slack message thread and extract:
- Responsibilities: What is this user responsible for?
- TODOs: What tasks need to be done?
- People: Who does the user work with?
- Projects: What projects are mentioned?

MESSAGES:
{messages}

EXISTING CONTEXT:
{existing_responsibilities}

Return JSON:
{{
  "observations": [
    {{
      "activity": {{
        "focus": "Discussed Q4 planning",
        "descriptive": "Team meeting about Q4 roadmap",
        "app": "Slack"
      }},
      "entities": [
        {{"name": "Sarah", "type": "person", "action": "use_existing"}},
        {{"name": "Q4 Planning", "type": "project", "action": "create_new"}}
      ],
      "commitments": [
        {{
          "title": "Finish Q4 roadmap by Friday",
          "due_time": "Friday",
          "entities_involved": ["Sarah"]
        }}
      ],
      "responsibilities": [
        {{
          "title": "Lead Q4 planning",
          "description": "User is leading the Q4 planning initiative"
        }}
      ],
      "topics": ["Work", "Planning"]
    }}
  ]
}}
"""

def enrich_slack_observations(db_path, genai_client):
    """Enrich Slack observations with responsibilities and TODOs."""
    
    # Get unprocessed observations
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    cur = conn.cursor()
    
    cur.execute("""
        SELECT * FROM observations 
        WHERE app_context = 'Slack' 
        AND (metadata_json LIKE '%"processed": false%')
        LIMIT 10
    """)
    
    observations = [dict(row) for row in cur.fetchall()]
    conn.close()
    
    # Batch messages for context
    messages_text = "\n".join([obs['ocr_text'] for obs in observations])
    
    # Get existing responsibilities
    existing = database.get_nodes(db_path, node_type='responsibility', limit=20)
    context = ", ".join([r['title'] for r in existing])
    
    # Call Gemini
    prompt = SLACK_EXTRACTION_PROMPT.format(
        messages=messages_text[:2000],
        existing_responsibilities=context
    )
    
    model = genai_client.GenerativeModel("gemini-2.5-flash")
    response = model.generate_content(
        prompt,
        generation_config={'response_mime_type': 'application/json'}
    )
    
    result = json.loads(response.text)
    
    # Create nodes for responsibilities (custom node type!)
    for obs_data in result.get('observations', []):
        for resp in obs_data.get('responsibilities', []):
            resp_id = database.insert_node(
                db_path,
                node_type='responsibility',  # Custom type!
                title=resp['title'],
                data={'description': resp['description']}
            )
            
            # Link to observation
            database.link_node_to_observation(db_path, resp_id, obs['observation_id'])
        
        # Process commitments (already supported)
        for commit in obs_data.get('commitments', []):
            # Parse due_time
            due_at = parse_due_time(commit['due_time'])
            
            commit_id = database.insert_node(
                db_path,
                node_type='commitment',
                title=commit['title'],
                due_at=due_at,
                data={'source': 'slack'}
            )
```

**4. Query User's Responsibilities & TODOs**

```python
def get_user_responsibilities(user_id):
    """Get what user is responsible for."""
    db_path = f"memories/user_{user_id}.sqlite"
    
    # Query responsibility nodes
    responsibilities = database.get_nodes(
        db_path,
        node_type='responsibility',
        limit=50
    )
    
    return responsibilities

def get_user_todos(user_id):
    """Get user's pending TODOs."""
    db_path = f"memories/user_{user_id}.sqlite"
    
    # Query commitments (prospective memory!)
    result = strategies.retrieve_prospective(
        db_path,
        include_past=False,
        limit=50
    )
    
    return result['commitments']

def answer_question(user_id, question):
    """Answer questions about user's work."""
    db_path = f"memories/user_{user_id}.sqlite"
    
    # Use the retrieval system
    answer = query.query_memory(
        db_path,
        question,
        format_for_llm=True
    )
    
    return answer
```

**5. Slack Bot Integration**

```python
from slack_bolt import App
import threading

app = App(token=os.environ["SLACK_BOT_TOKEN"])

# Background enrichment per user
def background_enricher(user_id):
    while True:
        db_path = f"memories/user_{user_id}.sqlite"
        enrich_slack_observations(db_path, genai)
        time.sleep(30)  # Every 30 seconds

# Slack message handler
@app.message()
def handle_message(message, say):
    user_id = message['user']
    
    # Initialize user memory if needed
    db_path = init_user_memory(user_id)
    
    # Ingest message
    process_slack_message(user_id, message, message['channel'], message['ts'])
    
    # Respond to bot mentions
    if 'what am I responsible for' in message['text'].lower():
        responsibilities = get_user_responsibilities(user_id)
        say(f"Your responsibilities: {[r['title'] for r in responsibilities]}")
    
    elif 'what do I need to do' in message['text'].lower():
        todos = get_user_todos(user_id)
        say(f"Your TODOs: {[t['title'] for t in todos if not t['fulfilled']]}")

# Start background enrichment threads
for user_id in active_users:
    thread = threading.Thread(target=background_enricher, args=(user_id,))
    thread.daemon = True
    thread.start()

app.start()
```

## Key Adaptations for Slack

### 1. No Video Processing

**Skip:**
- Video downsampling
- OCR extraction
- Fixed segments

**Use directly:**
```python
# Create observations from Slack messages directly
database.insert_observation(
    db_path,
    t_start=message_timestamp,
    t_end=message_timestamp + 1,
    ocr_text=message_text,  # Use message text as "OCR"
    mini_summary=f"Message in #{channel}",
    app_context="Slack"
)
```

### 2. Custom Node Types

**Add to your extraction:**
- `responsibility` nodes (what user is responsible for)
- `project` nodes (projects mentioned)
- `team` nodes (team/department)

```python
# These just work - no schema changes needed!
database.insert_node(db_path, 'responsibility', 'Lead Q4 Planning')
database.insert_node(db_path, 'project', 'Mobile App Launch')
database.insert_node(db_path, 'team', 'Engineering')
```

### 3. Use Tier 2 Enrichment Pattern

**Don't use Tier 1 (video-specific)**

**Do use:**
- Tier 2 pattern: Batch messages → Gemini → Extract → Store
- Tier 3: Consolidation (deduplication, patterns)

```python
# Custom enricher based on tier2_enrichment.py
def enrich_slack_batch(db_path, message_observations, genai_client):
    # Get existing entities
    existing = database.get_nodes(db_path, node_type='entity', limit=100)
    
    # Call Gemini with context
    extraction = call_gemini_with_slack_context(
        message_observations,
        existing
    )
    
    # Create nodes
    for entity in extraction['entities']:
        if entity['action'] == 'create_new':
            database.insert_node(db_path, 'entity', entity['name'])
    
    for commit in extraction['commitments']:
        database.insert_node(db_path, 'commitment', commit['title'], due_at=...)
```

### 4. Leverage Retrieval System

**Use the existing query system:**

```python
from core.retrieval import strategies, query

# Find responsibilities
result = query.query_memory(
    user_db,
    "what is this user responsible for?",
    memory_types=['semantic']
)

# Find TODOs
result = strategies.retrieve_prospective(
    user_db,
    include_past=False
)

# Answer questions
answer = query.query_memory(
    user_db,
    "who does this user work with on project X?",
    format_for_llm=True
)
```

## Benefits of Using Memory System

✅ **Already solved problems:**
- Entity deduplication (Tier 3)
- Context awareness (Tier 2)
- Multiple memory types (retrieval)
- Graph relationships (database)
- Pattern detection (Tier 3)

✅ **What you DON'T need to build:**
- Database schema
- Entity resolution
- Query routing
- Deduplication logic
- Graph visualization (use the web UI!)

✅ **What you DO need to build:**
- Slack API integration
- Slack-specific extraction prompts
- User database management
- Bot commands

## File Structure for Slack Bot

```
slack-memory-bot/
├── requirements.txt
│   └── -e /path/to/memory  # Use memory system as package
├── bot.py                  # Slack bot main
├── slack_processor.py      # Slack → observations
├── slack_enricher.py       # Extract responsibilities/TODOs
└── config.py               # User DB paths, etc.
```

## Example Bot (Minimal)

```python
# bot.py
import sys
sys.path.insert(0, '/path/to/memory')

from slack_bolt import App
from core import database
from core.retrieval import query

app = App(token=SLACK_TOKEN)
USER_DBS = {}  # user_id -> db_path

@app.message()
def handle_message(message):
    user = message['user']
    
    # Init user DB
    if user not in USER_DBS:
        USER_DBS[user] = f"user_{user}.sqlite"
        database.init_memory_db(USER_DBS[user])
    
    # Store message as observation
    database.insert_observation(
        USER_DBS[user],
        t_start=float(message['ts']),
        t_end=float(message['ts']) + 1,
        ocr_text=message['text'],
        mini_summary=f"Slack: {message['text'][:100]}",
        app_context="Slack",
        metadata={'processed': False}
    )

@app.command("/my-todos")
def show_todos(ack, command):
    ack()
    user = command['user_id']
    
    # Query commitments
    todos = database.get_nodes(
        USER_DBS[user],
        node_type='commitment'
    )
    
    return f"Your TODOs: {[t['title'] for t in todos]}"

app.start()
```

## Key APIs to Use

### Core Database

```python
from core import database

# Initialize
database.init_memory_db("user_123.sqlite")

# Store messages
database.insert_observation(db, t_start, t_end, text, summary, "Slack")

# Create commitments
database.insert_node(db, 'commitment', 'Finish report', due_at=...)

# Create custom node types (responsibilities)
database.insert_node(db, 'responsibility', 'Lead Q4 planning')
```

### Tier 2 Enrichment (Adapt for Slack)

```python
# Use the pattern from tier2_enrichment.py
# Call Gemini with batch of messages + context
# Extract entities, commitments, responsibilities
# Store in graph
```

### Tier 3 Consolidation

```python
from core.processing import tier3_consolidation

# Run daily
consolidation.consolidate_memory("user_123.sqlite")
# → Deduplicates entities
# → Merges similar commitments
# → Detects patterns
```

### Query System

```python
from core.retrieval import query, strategies

# What is user responsible for?
result = strategies.retrieve_semantic(
    "user_123.sqlite",
    query="responsibilities",
    entity_name=user_name
)

# What's due soon?
result = strategies.retrieve_prospective(
    "user_123.sqlite",
    include_past=False
)

# Answer questions
answer = query.query_memory(
    "user_123.sqlite",
    "who am I working with on project X?",
    format_for_llm=True
)
```

## Adapting the Prompts

### Create Slack-Specific Extractor

Based on `tier2_enrichment.py`, create:

```python
# slack_extractor.py

SLACK_EXTRACTION_PROMPT = """
Analyze these Slack messages and extract:

MESSAGES:
{messages}

EXISTING ENTITIES:
{existing_entities}

EXISTING RESPONSIBILITIES:
{existing_responsibilities}

Return JSON:
{{
  "entities": [
    {{"name": "Sarah", "type": "person", "action": "use_existing"}},
    {{"name": "Mobile App", "type": "project", "action": "create_new"}}
  ],
  "commitments": [
    {{
      "title": "Review Sarah's PR by EOD",
      "due_time": "today EOD",
      "entities_involved": ["Sarah"]
    }}
  ],
  "responsibilities": [
    {{
      "title": "Mobile App Tech Lead",
      "scope": "Technical decisions, code reviews, architecture"
    }}
  ],
  "topics": ["Engineering", "Mobile"]
}}
"""

def extract_from_slack(messages, db_path, genai_client):
    # Get context
    existing_entities = database.get_nodes(db_path, node_type='entity')
    existing_resp = database.get_nodes(db_path, node_type='responsibility')
    
    # Call Gemini
    # ... similar to tier2_enrichment.py
    
    # Create nodes
    for resp in extraction['responsibilities']:
        database.insert_node(db_path, 'responsibility', resp['title'], data=resp)
```

## Differences from Video Processing

| Video System | Slack Bot |
|--------------|-----------|
| Video → OCR → Observations | Slack messages → Observations |
| Fixed 10s segments | Per-message or per-thread |
| tier1_realtime (fast summaries) | Direct message storage |
| tier2_enrichment (entities) | Slack-specific extraction |
| tier3_consolidation | Same! (dedup, patterns) |

## What to Reuse vs Build

### ✅ Reuse (Don't rebuild!)

- `core/database.py` - Entire schema and operations
- `core/retrieval/` - All query strategies
- Tier 3 consolidation - Deduplication, patterns
- Web UI - Visualize user's graph
- `evidence_links` table - Link everything

### 🔨 Build Custom

- Slack API integration
- Message → observation conversion
- Slack-specific extraction prompts (responsibilities, projects)
- Bot commands (/my-todos, /my-responsibilities)
- Per-user database management

## Testing

```python
# 1. Create test user DB
database.init_memory_db("test_user.sqlite")

# 2. Add fake messages
for msg in test_messages:
    database.insert_observation(
        "test_user.sqlite",
        t_start=msg['ts'],
        t_end=msg['ts']+1,
        ocr_text=msg['text'],
        mini_summary=f"Slack: {msg['text'][:50]}",
        app_context="Slack"
    )

# 3. Run enrichment
enrich_slack_observations("test_user.sqlite", genai)

# 4. Query
todos = database.get_nodes("test_user.sqlite", node_type='commitment')
print(f"Found {len(todos)} TODOs")

# 5. Visualize
python cli/memory.py web --db test_user.sqlite
```

## Production Considerations

### Per-User Databases

```python
# Separate DB per user
user_123.sqlite
user_456.sqlite

# Or shared DB with user_id in observations
# (requires schema modification)
```

### Background Processing

```python
# Continuous enrichment per user
import threading

def enricher_worker(user_id):
    while True:
        enrich_slack_observations(f"user_{user_id}.sqlite", genai)
        time.sleep(30)

# One thread per active user
for user in active_users:
    thread = threading.Thread(target=enricher_worker, args=(user,))
    thread.daemon = True
    thread.start()
```

### Scheduled Consolidation

```python
# Cron job or scheduler
from apscheduler.schedulers.background import BackgroundScheduler

scheduler = BackgroundScheduler()

def consolidate_all_users():
    for user_db in glob.glob("memories/user_*.sqlite"):
        tier3_consolidation.consolidate_memory(user_db, genai)

scheduler.add_job(consolidate_all_users, 'cron', hour=2)  # 2 AM daily
scheduler.start()
```

## Summary for Your Engineer

**Tell them:**

1. **Install memory system** as dependency
2. **Don't rebuild** database, retrieval, or deduplication
3. **Adapt Tier 2** extraction for Slack (not video)
4. **Add custom node type** `'responsibility'` (just use it, no schema change)
5. **Use existing** commitment/entity/topic types
6. **Leverage retrieval** system for queries
7. **Reuse Tier 3** consolidation as-is
8. **Visualize** with the web UI

**Estimated effort:** 2-3 days (vs 2-3 weeks building from scratch)

---

See `tests/populate_demo.py` for example of programmatic memory creation.

