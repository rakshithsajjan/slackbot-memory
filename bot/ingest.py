"""
Message ingestion - converts Slack messages to memory observations.
"""

import time
from memory.core import database
from . import config


def process_message(
    text: str,
    user_id: str,
    user_name: str,
    channel_id: str,
    channel_name: str,
    timestamp: float,
    thread_ts: str = None
):
    """
    Process a single Slack message into the memory system.
    
    Args:
        text: Message text
        user_id: Slack user ID
        user_name: User's display name
        channel_id: Slack channel ID
        channel_name: Channel name
        timestamp: Message timestamp (unix)
        thread_ts: Thread timestamp if in thread
    
    Flow:
        Slack message → insert_observation() → Memory system extracts:
        - Entities (people, projects, topics)
        - Commitments ("I'll do X by Y")
        - Relationships (who mentioned whom)
    """
    # Initialize DB if needed
    database.init_memory_db(config.DB_PATH)
    
    # Prepare metadata
    metadata = {
        "channel_id": channel_id,
        "channel_name": channel_name,
        "user_id": user_id,
        "user_name": user_name,
        "thread_ts": thread_ts,
        "source": "slack"
    }
    
    # Insert observation
    # t_start = t_end = message timestamp (single point in time)
    obs_id = database.insert_observation(
        db_path=config.DB_PATH,
        t_start=timestamp,
        t_end=timestamp,
        ocr_text=text,  # Use ocr_text field for message content
        mini_summary=f"#{channel_name} - {user_name}: {text[:50]}...",
        app_context="Slack",
        metadata=metadata
    )
    
    print(f"✓ Inserted observation {obs_id}: {user_name} in #{channel_name}")
    
    # Note: Memory system will extract entities/tasks in background
    # via tier2_enrichment if configured


def backfill_channel(channel_id: str, client):
    """
    Backfill all historical messages from a channel.
    
    Args:
        channel_id: Slack channel ID
        client: Slack client instance
    
    Flow:
        1. Fetch messages in batches (1000 per call)
        2. Process oldest → newest
        3. Rate limit: ~1 request/second
        4. Send completion message
    """
    print(f"Starting backfill for channel {channel_id}...")
    
    has_more = True
    cursor = None
    total_count = 0
    
    # Get channel info
    channel_info = client.conversations_info(channel=channel_id)
    channel_name = channel_info["channel"]["name"]
    
    while has_more:
        # Fetch batch of messages
        response = client.conversations_history(
            channel=channel_id,
            limit=1000,
            cursor=cursor
        )
        
        messages = response["messages"]
        
        # Process oldest first (reverse order)
        for message in reversed(messages):
            # Skip bot messages and system messages
            if message.get("bot_id") or message.get("subtype"):
                continue
            
            # Get user info
            user_id = message.get("user")
            if not user_id:
                continue
                
            try:
                user_info = client.users_info(user=user_id)
                user_name = user_info["user"]["profile"]["real_name"]
            except:
                user_name = "Unknown"
            
            # Process message
            process_message(
                text=message.get("text", ""),
                user_id=user_id,
                user_name=user_name,
                channel_id=channel_id,
                channel_name=channel_name,
                timestamp=float(message["ts"]),
                thread_ts=message.get("thread_ts")
            )
            
            total_count += 1
        
        # Check for more messages
        has_more = response.get("has_more", False)
        cursor = response.get("response_metadata", {}).get("next_cursor")
        
        # Rate limiting
        time.sleep(1)
    
    print(f"✓ Backfilled {total_count} messages from #{channel_name}")
    
    # Send confirmation to channel
    client.chat_postMessage(
        channel=channel_id,
        text=f"✓ Processed {total_count} historical messages. I'm now ready to answer questions!"
    )
