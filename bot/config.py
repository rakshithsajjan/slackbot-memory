"""
Configuration settings for the Slack bot.
"""

import os
from pathlib import Path

# Database path
DB_PATH = os.getenv("DB_PATH", "slack_memory.sqlite")

# Slack credentials (loaded from environment)
SLACK_BOT_TOKEN = os.getenv("SLACK_BOT_TOKEN")
SLACK_APP_TOKEN = os.getenv("SLACK_APP_TOKEN")

# OpenAI API key
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY")

# Ensure DB directory exists
Path(DB_PATH).parent.mkdir(parents=True, exist_ok=True)
