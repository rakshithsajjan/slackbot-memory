# Slack Bot - Executive Architecture

**Version**: 1.0  
**Date**: 2026-01-10

---

## Mission

Build a minimal intelligent Slack bot that uses an LLM and the existing memory system to answer questions about workspace conversations, tasks, and relationships.

---

## Architecture in 3 Sentences

1. **Ingest**: Slack messages → `insert_observation()` → Memory system extracts entities, tasks, relationships automatically
2. **Query**: User asks `@bot` → LLM with tool calling decides which memory function to use → Returns answer
3. **Backfill**: On channel join, bot processes all historical messages from the beginning

---

## System Diagram

```
┌─────────────┐
│   Slack     │
└──────┬──────┘
       │
       ├─► New Message ──────────► insert_observation() ──► Memory System
       │                                                          │
       │                                                          ▼
       │                                                    Auto-extracts:
       │                                                    • Entities
       │                                                    • Tasks
       │                                                    • Relationships
       │
       └─► @bot query ──► LLM (gpt-4o-mini) ──► Tool Call ──► Memory Function
                              │                                     │
                              │                                     ▼
                              └────────── Result ◄─────────────────┘
                              │
                              ▼
                          Format & Reply
```

---

## Components

| Component | Technology | Purpose |
|-----------|-----------|---------|
| **Slack SDK** | `slack-bolt` | Events, messages, mentions |
| **LLM Brain** | OpenAI GPT-4o-mini | Understands queries, calls tools |
| **Memory System** | Existing (unchanged) | Storage, extraction, retrieval |
| **Database** | SQLite | Auto-managed by memory system |

**Files**: `bot.py`, `ingest.py`, `tools.py`, `llm_bot.py`

---

## LLM Tools (6 Core Functions)

The bot exposes these memory system functions as tools to the LLM:

| Tool | Purpose | Example Query |
|------|---------|---------------|
| `search_episodic_memory` | Time-based events | "what did we do last week?" |
| `search_semantic_memory` | Entities, facts | "who is Alice?", "tell me about mobile project" |
| `get_tasks` | Commitments, TODOs | "what are Alice's tasks?" |
| `search_messages` | Text search | "search for messages about API" |
| `get_entity_relationships` | Graph traversal | "who is Alice working with?" |
| `get_statistics` | Database stats | "stats" |

**How it works**: User asks naturally → LLM decides which tool(s) to call → Returns formatted answer

---

## Key Features

✅ **Natural Language**: Users ask questions naturally, no commands to learn  
✅ **Historical Backfill**: Processes all past messages when joining a channel  
✅ **Automatic Extraction**: Memory system extracts entities, tasks, topics automatically  
✅ **Context-Aware**: Temporal queries ("last week"), entity queries ("Alice's tasks")  
✅ **Relationship Tracking**: Knows who works with whom, who's assigned what  

---

## Data Flow

### Ingestion
```
Slack Message → bot.py → ingest.py → database.insert_observation()
                                             ↓
                                    Memory system background:
                                    - Extract entities
                                    - Find commitments
                                    - Create relationships
```

### Query
```
@bot question → llm_bot.py → OpenAI + tools → memory function
                                   ↓
                            Format answer → Reply to Slack
```

### Backfill (on channel join)
```
bot joins #channel → Fetch all history via Slack API
                            ↓
                     Process messages oldest→newest
                            ↓
                     Insert into memory system
                            ↓
                     "✓ Processed 5,000 messages"
```

---

## Implementation Approach

**Approach**: Use memory system **as-is** (black box)
- ✅ **No modifications** to memory system code
- ✅ **Direct observations**: One message = one observation
- ✅ **Let it work**: Memory system handles extraction automatically
- ✅ **Observe & test**: See what entities, relationships emerge

**Why**: This is a testing exercise for the memory system

---

## Example Interactions

### Task Query
```
User: @bot what are Alice's tasks?

Bot Brain:
1. LLM receives query
2. Calls get_tasks(user_name="Alice")
3. Memory returns: [commit1, commit2, commit3]
4. LLM formats: "Alice has 3 tasks: 1. Review PR... 2. Deploy API..."
5. Bot replies in Slack
```

### Temporal Query
```
User: @bot what did we discuss last week about the mobile app?

Bot Brain:
1. LLM parses: time_range="last week", topic="mobile app"
2. Calls search_episodic_memory(query="mobile app", time_range=...)
3. Memory returns observations + events + sessions
4. LLM summarizes: "Last week you discussed..."
5. Bot replies with summary + timestamps
```

### Relationship Query
```
User: @bot who is working with Sarah?

Bot Brain:
1. Calls get_entity_relationships(entity_name="Sarah")
2. Memory returns: edges with COLLABORATES_WITH, ASSIGNED_TO
3. LLM formats: "Sarah is working with: Bob (iOS auth), Charlie (UI)..."
4. Bot replies
```

---

## Timeline

**Phase 1: Ingestion** (Week 1)
- Slack integration
- Message ingestion
- Historical backfill
- Test with 10-100 messages

**Phase 2: LLM Query** (Week 1)
- Define 6 tools
- OpenAI integration
- Tool call handler
- Test basic queries

**Phase 3: Validation** (Week 2)
- Query database to inspect what was extracted
- Test complex queries
- Verify entity resolution, task extraction
- Document findings

**Estimated time**: 8-12 hours of development

---

## Privacy & Scope

- **Channel Access**: Bot only in channels it's invited to
- **No DMs**: Not storing direct messages
- **No Deletion**: Users cannot delete their messages from memory
- **Public/Private**: Keeps public and private channel data separate

---

## Success Metrics

1. **Ingestion**: Successfully processes 1000+ Slack messages
2. **Extraction**: Memory system correctly identifies people, projects, tasks
3. **Queries**: Bot answers 5 query types accurately:
   - Temporal: "what happened last week"
   - Entity: "who is X"
   - Tasks: "what are Y's tasks"
   - Search: "find messages about Z"
   - Relationships: "who works with X"
4. **Backfill**: Processes full channel history (5,000+ messages) in <2 minutes

---

## Technical Decisions

| Decision | Choice | Rationale |
|----------|--------|-----------|
| **Ingestion Strategy** | Approach A (direct observations) | Simpler, let memory system work |
| **LLM Role** | Tool calling agent | Flexible, handles ambiguity |
| **Memory Access** | Black-box via functions | No modifications, testing mode |
| **Backfill Timing** | On join + startup scan | Ensures complete history |

---

## Risk Mitigation

| Risk | Mitigation |
|------|------------|
| **Rate Limits** | 1 req/sec to Slack API, backfill in background |
| **LLM Costs** | Use gpt-4o-mini, cache common queries |
| **Large Channels** | Process in batches, show progress |
| **Entity Confusion** | Rely on memory system's alias resolution |

---

## Next Steps

1. ✅ Architecture approved
2. [ ] Set up Slack app (Socket Mode, tokens)
3. [ ] Implement `ingest.py` - message → observation
4. [ ] Implement `tools.py` - 6 memory functions
5. [ ] Implement `llm_bot.py` - OpenAI tool calling
6. [ ] Test with test channel (10 messages)
7. [ ] Backfill real channel (1000+ messages)
8. [ ] Validate extraction: inspect database
9. [ ] Document findings

---

**Full technical details**: See [`docs/architecture.md`](./architecture.md)  
**Memory system tools catalog**: See artifacts directory
