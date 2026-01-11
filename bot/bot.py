#!/usr/bin/env python3
"""
Main Slack bot entry point.
Handles events, routes to ingest or query handlers.
"""

import os
from dotenv import load_dotenv
from slack_bolt import App
from slack_bolt.adapter.socket_mode import SocketModeHandler
from . import config, ingest, llm_handler

# Load environment variables from .env file
load_dotenv()

# Initialize Slack app
app = App(token=os.environ.get("SLACK_BOT_TOKEN"))


@app.event("message")
def handle_message(event, client, logger):
    """
    Handle incoming messages - ingest into memory system.
    
    Flow:
    1. Receive message event
    2. Extract: text, user, channel, timestamp
    3. Call ingest.process_message()
    4. Memory system auto-extracts entities/tasks in background
    """
    # Ignore bot messages
    if event.get("bot_id") or event.get("subtype"):
        return
    
    # Extract message data
    channel_id = event.get("channel")
    user_id = event.get("user")
    text = event.get("text", "")
    ts = float(event.get("ts", 0))
    thread_ts = event.get("thread_ts")
    
    if not channel_id or not user_id:
        return
    
    try:
        # Get channel name
        channel_info = client.conversations_info(channel=channel_id)
        channel_name = channel_info["channel"]["name"]
        
        # Get user name
        user_info = client.users_info(user=user_id)
        user_name = user_info["user"]["profile"].get("real_name", "Unknown")
        
        # Ingest into memory
        ingest.process_message(
            text=text,
            user_id=user_id,
            user_name=user_name,
            channel_id=channel_id,
            channel_name=channel_name,
            timestamp=ts,
            thread_ts=thread_ts
        )
        
        logger.info(f"Ingested message from {user_name} in #{channel_name}")
    except Exception as e:
        logger.error(f"Error ingesting message: {e}")


@app.event("app_mention")
def handle_mention(event, client, say, logger):
    """
    Handle @bot mentions - answer queries using LLM + memory tools.
    
    Flow:
    1. User asks @bot question
    2. Extract query text (remove @bot mention)
    3. Call llm_handler.handle_query()
    4. LLM uses tools to retrieve from memory
    5. LLM formats answer
    6. Reply to user
    """
    user_id = event.get("user")
    channel_id = event.get("channel")
    text = event.get("text", "")
    thread_ts = event.get("thread_ts") or event.get("ts")
    
    # Remove bot mention from text
    try:
        bot_user_id = client.auth_test()["user_id"]
        query = text.replace(f"<@{bot_user_id}>", "").strip()
    except Exception as e:
        logger.error(f"Error getting bot user ID: {e}")
        query = text.strip()
    
    if not query:
        say("How can I help you?", thread_ts=thread_ts)
        return
    
    logger.info(f"Query from user {user_id}: {query}")
    
    # Handle query with LLM
    try:
        response = llm_handler.handle_query(query, user_id, channel_id)
        say(response, thread_ts=thread_ts)
    except Exception as e:
        logger.error(f"Error handling query: {e}")
        say(f"Sorry, I encountered an error: {str(e)}", thread_ts=thread_ts)


@app.event("member_joined_channel")
def handle_bot_join(event, client, logger):
    """
    Handle bot joining a channel - backfill historical messages.
    
    Flow:
    1. Bot joins channel
    2. Fetch all historical messages via conversations.history
    3. Process each message oldest → newest
    4. Send confirmation message
    """
    # Check if the bot joined
    try:
        bot_user_id = client.auth_test()["user_id"]
        if event.get("user") == bot_user_id:
            channel_id = event.get("channel")
            logger.info(f"Bot joined channel {channel_id}, starting backfill...")
            
            # Start backfill in background
            import threading
            thread = threading.Thread(
                target=ingest.backfill_channel,
                args=(channel_id, client),
                daemon=True
            )
            thread.start()
    except Exception as e:
        logger.error(f"Error handling bot join: {e}")


if __name__ == "__main__":
    # Check environment variables
    if not os.environ.get("SLACK_BOT_TOKEN"):
        print("Error: SLACK_BOT_TOKEN not set")
        exit(1)
    if not os.environ.get("SLACK_APP_TOKEN"):
        print("Error: SLACK_APP_TOKEN not set")
        exit(1)
    if not os.environ.get("OPENAI_API_KEY"):
        print("Error: OPENAI_API_KEY not set")
        exit(1)
    
    # Start the app
    handler = SocketModeHandler(app, os.environ.get("SLACK_APP_TOKEN"))
    print("⚡️ Slack bot is running!")
    handler.start()
