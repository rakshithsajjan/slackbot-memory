# Slack Bot with Memory System

Intelligent Slack bot that uses LLM tool calling to query a memory system.

## Quick Start

```bash
# 1. Install dependencies
pip install -r requirements.txt

# 2. Configure environment
cp .env.example .env
# Edit .env with your Slack and OpenAI tokens

# 3. Run the bot
python -m bot.bot
```

## Features

- 💬 **Message Ingestion**: Automatically stores all channel messages
- 🧠 **LLM Brain**: Uses GPT-4o-mini with tool calling
- 🔍 **6 Memory Tools**: Tasks, semantic search, temporal queries, etc.
- 📚 **Historical Backfill**: Processes past messages when joining channels

## Architecture

```
bot/
├── bot.py           # Main Slack app
├── llm_handler.py   # OpenAI tool calling
├── tools.py         # 6 memory system tools
├── ingest.py        # Message → observation
└── config.py        # Configuration
```

## Tools Available to LLM

1. `retrieve_tasks` - Get tasks/commitments
2. `search_episodic_memory` - Temporal queries
3. `search_semantic_memory` - Entity/fact search
4. `search_messages` - Full-text search
5. `get_entity_relationships` - Graph traversal
6. `get_statistics` - Database stats

## Example Queries

```
@bot what are Alice's tasks?
@bot what did we discuss last week?
@bot who is working on the mobile project?
@bot search for messages about API
@bot stats
```

## Documentation

- [Executive Architecture](docs/executive_architecture.md) - Brief overview
- [Architecture](docs/architecture.md) - Detailed technical plan
- [Walkthrough](docs/walkthrough.md) - Implementation walkthrough

## Setup

See [walkthrough.md](docs/walkthrough.md) for detailed setup instructions.
