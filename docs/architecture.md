# Slack Bot Architecture: High-Level Design

## Executive Summary

This document outlines a **minimal Slack bot** that serves as a testing ground for the memory system. The bot has two simple jobs:

1. **Ingest**: Feed Slack messages into the memory system and let it do its thing (extract entities, commitments, relationships)
2. **Query**: Answer user questions by retrieving from the memory system

**Key Principle**: Use the memory system **as-is** - no modifications, just observe how it groups people, commitments, etc.

---

## Design Goals

1. **Simple Ingestion**: Feed Slack messages → Memory system → Done
2. **Simple Retrieval**: User asks question → Query memory → Return answer
3. **Memory System Testing**: Observe how it handles entities, commitments, grouping
4. **Zero Memory System Changes**: Black-box usage only

---

## Key Questions (Simplified)

As users of this simple bot, we need to answer just a few questions:

### 1. **How do we feed Slack messages to the memory system?**

> [!IMPORTANT]
> - Do we use Approach A (direct observations) or Approach B (segments)?
> - Let's start with **Approach A** - simpler, direct message → observation
> - Each Slack message = one observation with metadata (channel, user, timestamp)

### 2. **What can users query?**

> [!TIP]
> Start with basic queries the memory system already supports:
> - `@bot what are my tasks?` → `retrieve_prospective(user_id)`
> - `@bot search <term>` → `query_memory(term)`
> - `@bot stats` → Count observations/nodes
>
> Let the memory system figure out entities, relationships, etc.

### 3. **What do we observe?**

> [!NOTE]
> This is a **testing exercise**. We want to see:
> - How does the memory system group messages?
> - Does it correctly identify people as entities?
> - Does it extract commitments from "I'll do X by Y"?
> - Can we query relationships that emerged naturally?

---

## High-Level Architecture

### Simplified Architecture

```mermaid
graph LR
    Slack[Slack Workspace]
    Bot[Simple Bot]
    Memory[Memory System]
    DB[(SQLite)]
    
    Slack -->|New Message| Bot
    Bot -->|insert_observation| Memory
    Memory -->|Auto-extract entities/tasks| DB
    
    Slack -->|@bot query| Bot
    Bot -->|query_memory / retrieve_prospective| Memory
    Memory -->|Results| Bot
    Bot -->|Answer| Slack
```

**That's it. Two flows:**
1. Message in → Store it
2. Query in → Retrieve answer

### Flow 1: Ingest Messages

```mermaid
sequenceDiagram
    participant Slack
    participant Bot
    participant Memory
    participant DB

    Slack->>Bot: message_posted(channel, user, text, ts)
    Bot->>Memory: insert_observation(text, metadata)
    
    Note over Memory: Memory system does its magic:<br/>- Extract entities<br/>- Find commitments<br/>- Create relationships
    
    Memory->>DB: Store everything
    DB-->>Bot: ✓ Done
```

**Simple. Let the memory system handle extraction.**

### Flow 2: Answer Queries (LLM with Tool Calling)

```mermaid
sequenceDiagram
    participant User
    participant Slack
    participant Bot
    participant LLM
    participant Memory

    User->>Slack: @bot what are Alice's tasks?
    Slack->>Bot: app_mention(user, query)
    
    Bot->>LLM: User asks: "what are Alice's tasks?"
    Note over LLM: Decides which tool to use
    
    LLM->>Bot: tool_call(retrieve_prospective, user="Alice")
    Bot->>Memory: retrieve_prospective("Alice")
    Memory-->>Bot: [list of commitments]
    
    Bot->>LLM: Here are the results: [...]
    LLM-->>Bot: "Alice has 3 tasks: 1. Review PR..."
    
    Bot->>Slack: "Alice has 3 tasks: 1. Review PR..."
    Slack-->>User: Shows answer
```

**LLM acts as the bot's brain. It decides which memory tools to use based on the user's natural language query.**

---

## LLM as the Bot: Tool Calling Architecture

### Core Concept

Instead of hardcoded query patterns, the **LLM is the bot**. Users talk to it naturally, and it decides which memory system functions to call.

### Tools Available to the LLM

The bot exposes these memory system functions as "tools" that the LLM can call:

#### 1. **retrieve_prospective_memory**
```python
def retrieve_prospective_memory(user_name: str = None) -> list:
    """
    Get commitments/tasks for a specific user.
    
    Args:
        user_name: Name of the user (e.g., "Alice", "@bob"). 
                   If None, retrieves for the person asking.
    
    Returns:
        List of commitments with details
    """
```

**Example calls:**
- `@bot what are my tasks?` → LLM calls `retrieve_prospective_memory(user_name=None)`
- `@bot what are Alice's tasks?` → LLM calls `retrieve_prospective_memory(user_name="Alice")`

#### 2. **search_memory**
```python
def search_memory(query: str, channel: str = None, time_range: str = None) -> list:
    """
    Search for messages/observations matching a query.
    
    Args:
        query: Search term or phrase
        channel: Optional channel name to filter
        time_range: Optional time range like "last week", "yesterday"
    
    Returns:
        Relevant observations with context
    """
```

**Example calls:**
- `@bot search mobile app` → LLM calls `search_memory(query="mobile app")`
- `@bot what did we discuss about the redesign in #engineering?` 
  → LLM calls `search_memory(query="redesign", channel="engineering")`

#### 3. **get_entity_info**
```python
def get_entity_info(entity_name: str) -> dict:
    """
    Get information about a person, project, or topic.
    
    Args:
        entity_name: Name of entity (person, project, topic)
    
    Returns:
        Entity details including relationships
    """
```

**Example calls:**
- `@bot who is Alice?` → LLM calls `get_entity_info(entity_name="Alice")`
- `@bot tell me about the mobile project` → LLM calls `get_entity_info(entity_name="mobile project")`

#### 4. **get_statistics**
```python
def get_statistics() -> dict:
    """
    Get database statistics.
    
    Returns:
        Counts of observations, entities, commitments, etc.
    """
```

**Example calls:**
- `@bot stats` → LLM calls `get_statistics()`

### Why This Approach?

> [!TIP]
> **Flexibility**: Users can ask questions naturally without learning specific commands
> - "What's Alice working on?" 
> - "Show me Sarah's todos"
> - "What did Bob say about the API yesterday?"
>
> The LLM figures out the intent and calls the right tool.

> [!IMPORTANT]
> **Handles Ambiguity**: LLM can ask clarifying questions
> - User: "What are the tasks?"
> - Bot: "Whose tasks? Please specify a person, or say 'my tasks'"

> [!NOTE]
> **Observability**: We can log which tools the LLM calls to understand query patterns

### Implementation Details

**Using OpenAI Function/Tool Calling:**

```python
from openai import OpenAI

client = OpenAI()

tools = [
    {
        "type": "function",
        "function": {
            "name": "retrieve_prospective_memory",
            "description": "Get tasks/commitments for a user",
            "parameters": {
                "type": "object",
                "properties": {
                    "user_name": {
                        "type": "string",
                        "description": "Name of user, or null for the person asking"
                    }
                }
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "search_memory",
            "description": "Search messages and conversations",
            "parameters": {
                "type": "object",
                "properties": {
                    "query": {"type": "string", "description": "Search term"},
                    "channel": {"type": "string", "description": "Optional channel filter"},
                    "time_range": {"type": "string", "description": "Optional time filter"}
                },
                "required": ["query"]
            }
        }
    }
    # ... other tools
]

# When user asks a question:
response = client.chat.completions.create(
    model="gpt-4o-mini",
    messages=[
        {"role": "system", "content": "You are a helpful Slack bot with access to the workspace's message history."},
        {"role": "user", "content": user_query}
    ],
    tools=tools,
    tool_choice="auto"
)

# Handle tool calls
if response.choices[0].message.tool_calls:
    for tool_call in response.choices[0].message.tool_calls:
        function_name = tool_call.function.name
        arguments = json.loads(tool_call.function.arguments)
        
        # Call the actual memory function
        result = call_memory_function(function_name, **arguments)
        
        # Send result back to LLM for final response
        ...
```

---

## Historical Message Backfill

### Problem
When the bot joins a channel, it should process all previous messages, not just new ones.

### Solution

#### 1. **On Bot Join Event**

When bot is added to a channel:

```python
@app.event("member_joined_channel")
def handle_bot_join(event, client):
    if event["user"] == bot_user_id:
        channel_id = event["channel"]
        
        # Start backfill task
        backfill_channel_history(channel_id, client)
```

#### 2. **Fetch Historical Messages**

Use Slack's `conversations.history` API:

```python
def backfill_channel_history(channel_id, client):
    """
    Fetch and process all historical messages from a channel.
    """
    has_more = True
    cursor = None
    message_count = 0
    
    while has_more:
        # Fetch batch of messages (up to 1000 per call)
        response = client.conversations_history(
            channel=channel_id,
            limit=1000,
            cursor=cursor
        )
        
        messages = response["messages"]
        
        # Process each message
        for message in reversed(messages):  # Process oldest first
            if message.get("type") == "message" and not message.get("subtype"):
                # Insert into memory system
                insert_observation(
                    text=message["text"],
                    user=message["user"],
                    timestamp=message["ts"],
                    channel=channel_id
                )
                message_count += 1
        
        # Check if there are more messages
        has_more = response.get("has_more", False)
        cursor = response.get("response_metadata", {}).get("next_cursor")
        
        # Rate limiting: Slack allows ~1 request per second for this endpoint
        time.sleep(1)
    
    print(f"✓ Backfilled {message_count} messages from channel {channel_id}")
```

#### 3. **Startup Scan**

On bot startup, scan all channels and backfill if needed:

```python
def startup_backfill(client):
    """
    On bot startup, ensure all channels are backfilled.
    """
    # Get all channels the bot is in
    channels = client.conversations_list(types="public_channel,private_channel")
    
    for channel in channels["channels"]:
        if channel["is_member"]:
            channel_id = channel["id"]
            
            # Check if we've already backfilled this channel
            last_processed = get_last_processed_timestamp(channel_id)
            
            if last_processed is None:
                # Never processed, do full backfill
                print(f"Backfilling {channel['name']}...")
                backfill_channel_history(channel_id, client)
            else:
                # Catch up on any messages since last processed
                catch_up_messages(channel_id, client, since=last_processing)
```

#### 4. **Track Processing State**

Store what's been processed to avoid duplicates:

```python
# In database or config file
processed_state = {
    "channel_id": {
        "last_message_ts": "1641234567.123456",
        "message_count": 1543,
        "last_updated": "2026-01-10T11:00:00Z"
    }
}
```

### Performance Considerations

> [!WARNING]
> **Rate Limits**: Slack's `conversations.history` has rate limits (~1 request/sec for Tier 2)
> - For 10,000 messages, expect ~10+ API calls = ~10-15 seconds
> - For large channels (100k+ messages), run backfill as background job

> [!TIP]
> **Batching**: Process messages in batches before inserting
> - Group 100 messages → create observations
> - Let memory system extract entities from the batch
> - More efficient than one-by-one processing

### Example Timeline

**Bot joins #engineering channel with 5,000 messages:**

1. `member_joined_channel` event fires
2. Bot starts backfill: "Processing history for #engineering..."
3. Fetches messages in batches of 1,000 (5 API calls @ 1/sec = ~5 seconds)
4. Inserts 5,000 observations into memory system (~30-60 seconds)
5. Memory system extracts entities, commitments, edges (background)
6. Bot sends message: "✓ Processed 5,000 messages from #engineering"

**Total time: ~1-2 minutes**

---

## The One Decision: Use Approach A (Simple & Direct)

**Why Approach A?**
- ✅ **Simpler**: One message → one observation. No fake segments.
- ✅ **Let memory system work**: We want to see what IT does, not what WE design
- ✅ **Easier to debug**: Direct mapping, fewer layers
- ✅ **Faster to build**: Already matches existing implementation

**What we do:**
```python
# That's it!
memory.database.insert_observation(
    db_path=db_path,
    ocr_text=message.text,
    mini_summary=f"{channel_name} - {user_name}",
    metadata={
        "channel": channel_id,
        "user": user_id,
        "timestamp": message.ts,
        "thread": thread_ts or None
    }
)
```

**What memory system does (automatically):**
- Extracts entities (people, projects, topics)
- Identifies commitments ("I'll do X by Y")
- Creates relationships (who talks to who, who's assigned what)
- Groups related observations

**We just observe the results!**

---

## Technical Stack (Minimal)

| Component | Technology | Purpose |
|-----------|-----------|---------|
| **Slack** | `slack-bolt` | Listen to messages, send replies |
| **LLM** | OpenAI GPT-4o-mini | Bot's brain (tool calling) |
| **Memory** | Existing memory system | Storage + retrieval (unchanged) |
| **Database** | SQLite | Auto-created by memory system |

### File Structure (4 files!)

```
slackbot-memory/
├── bot.py              # Slack event handlers (main file)
├── ingest.py           # message → insert_observation()
├── tools.py            # Memory system tools for LLM
├── llm_bot.py          # LLM with tool calling handler
└── memory/             # Existing memory system (no changes)
```

---

## Implementation (One Weekend!)

### **MVP: Keep It Simple**

**What we build:**
1. Listen to Slack messages → call `insert_observation()`
2. Listen to `@bot` mentions → call `query_memory()` or `retrieve_prospective()`
3. Format response → send back to Slack

**That's the whole bot.**

### Checklist

**Phase 1: Ingestion**
- [ ] Set up Slack app (Socket Mode, bot token)
- [ ] Handle `message` event → call `insert_observation()`
- [ ] Handle `member_joined_channel` → trigger backfill
- [ ] Implement `backfill_channel_history()` to process historical messages
- [ ] Test with small channel (10-100 messages)

**Phase 2: LLM Bot with Tools**
- [ ] Define memory system tools (retrieve_prospective, search_memory, get_entity_info, get_statistics)
- [ ] Set up OpenAI client with tool/function calling
- [ ] Handle `app_mention` event → send query to LLM
- [ ] Implement tool call handler → execute memory functions
- [ ] Send tool results back to LLM → get final response
- [ ] Format and send response to Slack

**Phase 3: Testing**
- [ ] Test queries: "what are my tasks?", "what are Alice's tasks?"
- [ ] Test search: "find messages about mobile app"
- [ ] Test entity queries: "who is working on the redesign?"
- [ ] Verify backfill works on channel join
- [ ] Inspect database to see extracted entities/commitments

**Time estimate: 8-12 hours**

---

## What We're Testing

This simple bot lets us **observe** the memory system:

### Questions We Want Answered:

1. **Entity Extraction**: Does it identify "Alice", "@alice", "alice_smith" as the same person?
2. **Commitment Detection**: Does "I'll do X by Friday" get extracted automatically?
3. **Relationships**: Can we query "Who is working with Alice?" and get results?
4. **Grouping**: How does it cluster related conversations?
5. **Retrieval Quality**: Are search results relevant?

### How We Test:

1. **Feed real Slack data** → Let memory system process it
2. **Query the database** → See what entities, commitments, edges were created
3. **Ask the bot questions** → Does it find the right information?
4. **Observe, don't engineer** → We're testing the system, not building features

---

## Next Steps

1. ✅ Architecture defined (this doc)
2. [ ] Create `bot.py` - basic Slack app setup
3. [ ] Create `ingest.py` - message → observation
4. [ ] Create `query.py` - query handling
5. [ ] Test with 10 messages
6. [ ] Inspect database - what did memory system create?
7. [ ] Try queries - do they work?
8. [ ] **Observe and learn!**

---

## Appendix: Example Scenarios

### Scenario 1: Task Assignment

**Slack Conversation:**
```
Alice: @Bob can you review the PR by EOD?
Bob: Sure, I'll get it done
```

**Expected Memory Graph:**
```
Nodes:
- Entity: Alice (user_id: U123)
- Entity: Bob (user_id: U456)
- Commitment: "Review PR by EOD" (assigned_to: Bob, due: 2026-01-10 17:00)

Edges:
- Alice --[ASSIGNED_TASK]--> Bob
- Commitment --[ASSIGNED_TO]--> Bob

Evidence:
- Observation 1: "Alice: @Bob can you review the PR by EOD?"
- Observation 2: "Bob: Sure, I'll get it done"
```

### Scenario 2: Topic-Based Search

**User Query:**
```
@bot what have we discussed about the mobile redesign?
```

**Bot Workflow:**
1. Extract intent: "search" + topic: "mobile redesign"
2. Query: `query_memory("mobile redesign", top_k=10)`
3. Retrieve observations + entities involved
4. LLM generates summary:

**Bot Response:**
```
Here's what I found about the mobile redesign:

📅 **Jan 8, 10:30 AM** - #engineering
Alice suggested using React Native for the mobile app

📅 **Jan 9, 2:00 PM** - #design  
Sarah proposed a new navigation pattern

🔗 **Related people**: Alice, Bob, Sarah
🔗 **Related tasks**: "Prototype navigation by Friday" (assigned to Bob)
```

### Scenario 3: Multi-hop Query

**User Query:**
```
@bot who is helping Sarah with the iOS project?
```

**Bot Workflow:**
1. Find entity: Sarah
2. Find topic: "iOS project"
3. Graph traversal:
   - Get all edges connected to Sarah
   - Filter for edges related to "iOS project"
   - Find entities with COLLABORATES_WITH or ASSIGNED_TO edges

**Bot Response:**
```
Based on recent conversations:

👥 **Bob** - Mentioned he's working on iOS authentication  
👥 **Charlie** - Assigned to iOS UI redesign  

📌 Last discussed in #mobile-team on Jan 10 at 9:00 AM
```

---

*This architecture document is a living document and will evolve as we make implementation decisions.*
