#!/usr/bin/env python3
"""
Manual backfill script for existing channels.

Run this to process all historical messages from channels where the bot is already present.
"""

import os
from dotenv import load_dotenv
from slack_sdk import WebClient
from bot import ingest

# Load environment variables
load_dotenv()

def main():
    """Backfill all channels the bot is a member of."""
    
    # Initialize Slack client
    client = WebClient(token=os.environ.get("SLACK_BOT_TOKEN"))
    
    # Get bot user ID
    auth_response = client.auth_test()
    bot_user_id = auth_response["user_id"]
    
    print(f"🤖 Bot ID: {bot_user_id}")
    print(f"🔍 Finding channels...\n")
    
    # Get all channels the bot is in (public + private)
    channels = []
    cursor = None
    
    while True:
        response = client.conversations_list(
            types="public_channel,private_channel",
            exclude_archived=True,
            cursor=cursor
        )
        
        for channel in response["channels"]:
            # Check if bot is a member
            if channel.get("is_member"):
                channels.append({
                    "id": channel["id"],
                    "name": channel["name"],
                    "is_private": channel.get("is_private", False)
                })
        
        cursor = response.get("response_metadata", {}).get("next_cursor")
        if not cursor:
            break
    
    if not channels:
        print("❌ Bot is not a member of any channels!")
        print("   Invite the bot to channels with: /invite @YourBotName")
        return
    
    print(f"✅ Found {len(channels)} channel(s):\n")
    for i, ch in enumerate(channels, 1):
        privacy = "🔒" if ch["is_private"] else "📢"
        print(f"  {i}. {privacy} #{ch['name']}")
    
    print(f"\n{'='*60}")
    response = input(f"\nBackfill all {len(channels)} channel(s)? [y/N]: ")
    
    if response.lower() != 'y':
        print("Cancelled.")
        return
    
    print(f"\n{'='*60}")
    print("🚀 Starting backfill...\n")
    
    # Backfill each channel
    for i, channel in enumerate(channels, 1):
        print(f"\n[{i}/{len(channels)}] Processing #{channel['name']}...")
        print("-" * 60)
        
        try:
            ingest.backfill_channel(channel["id"], client)
            print(f"✅ Completed #{channel['name']}")
        except Exception as e:
            print(f"❌ Error in #{channel['name']}: {e}")
    
    print(f"\n{'='*60}")
    print("✅ Backfill complete!")
    print(f"\nYou can now query the bot about past conversations")
    print(f"Example: @bot what did we discuss about the mobile project?")


if __name__ == "__main__":
    main()
