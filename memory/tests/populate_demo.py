#!/usr/bin/env python3
"""
Populate the database with rich dummy data for showcasing the memory system.

Usage:
    python scripts/populate_demo.py --db demo_memory.sqlite
"""

import argparse
import logging
import sys
import time
import random
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

from core import database
from core.retrieval import query

logging.basicConfig(level=logging.INFO, format='%(levelname)s: %(message)s')
logger = logging.getLogger(__name__)


def create_rich_demo_data(db_path: str):
    """Create a rich set of demo data."""
    
    logger.info("Initializing database...")
    database.init_memory_db(db_path)
    
    current_time = time.time()
    
    # ==================================================================
    # LAYER 0: Blobs
    # ==================================================================
    logger.info("Creating blobs...")
    video_blob = database.insert_blob(db_path, "/videos/2024-01-15.mp4", "video", size=1024000000)
    audio_blob = database.insert_blob(db_path, "/audio/meeting-2024-01-15.m4a", "audio", size=50000000)
    
    # ==================================================================
    # LAYER 1: Observations
    # ==================================================================
    logger.info("Creating observations...")
    
    observations_data = [
        (0, 60, "WhatsApp: Hey Mom, how are you doing?", "Chatting with Mom on WhatsApp", "WhatsApp"),
        (120, 180, "Chrome: Reading article about AI agents", "Reading about AI technology", "Chrome"),
        (240, 300, "Slack: Team meeting notes", "Team standup on Slack", "Slack"),
        (360, 420, "Gmail: Invoice from Acme Corp", "Reviewing invoice email", "Gmail"),
        (480, 540, "WhatsApp: Dad: Can you call later?", "Quick message from Dad", "WhatsApp"),
        (600, 720, "Zoom: Meeting with Sarah and Tom", "Project planning meeting", "Zoom"),
        (780, 840, "Twitter: Scrolling tech news", "Catching up on tech news", "Twitter"),
        (900, 960, "Notion: Writing project spec", "Documenting new feature", "Notion"),
        (1020, 1080, "WhatsApp: Mom: Dinner at 7pm?", "Coordinating dinner plans", "WhatsApp"),
        (1140, 1200, "Calendar: Reviewing next week", "Planning upcoming week", "Calendar"),
        (1260, 1320, "GitHub: Code review for PR #234", "Reviewing teammate's code", "GitHub"),
        (1380, 1440, "Spotify: Listening to focus playlist", "Deep work session", "Spotify"),
        (1500, 1600, "WhatsApp: Sarah: Project deadline Friday", "Project coordination", "WhatsApp"),
        (1660, 1720, "LinkedIn: Checking job opportunities", "Career browsing", "LinkedIn"),
        (1780, 1840, "Discord: Gaming community chat", "Chatting with gaming friends", "Discord"),
        (1900, 1960, "YouTube: Tutorial on React hooks", "Learning React", "YouTube"),
        (2020, 2100, "Gmail: Reply to client about requirements", "Client communication", "Gmail"),
        (2160, 2220, "Figma: Designing new UI mockups", "Design work", "Figma"),
        (2280, 2340, "WhatsApp: Planning weekend trip with friends", "Travel planning", "WhatsApp"),
        (2400, 2460, "Settings: Updating phone backup", "Phone maintenance", "Settings"),
    ]
    
    obs_ids = []
    for t_start, t_end, ocr, summary, app in observations_data:
        obs_id = database.insert_observation(
            db_path,
            t_start=current_time + t_start,
            t_end=current_time + t_end,
            ocr_text=ocr,
            mini_summary=summary,
            app_context=app,
            blob_ids=[video_blob],
            metadata={'demo': True}
        )
        obs_ids.append(obs_id)
    
    logger.info(f"Created {len(obs_ids)} observations")
    
    # ==================================================================
    # LAYER 2: Evidence Objects
    # ==================================================================
    logger.info("Creating evidence objects...")
    
    evidence_ids = []
    
    # Messages
    messages = [
        ("message", "Hey Mom, how are you doing?", {"app": "WhatsApp", "recipient": "Mom"}, obs_ids[0]),
        ("message", "Can you call later?", {"app": "WhatsApp", "sender": "Dad"}, obs_ids[4]),
        ("message", "Dinner at 7pm?", {"app": "WhatsApp", "sender": "Mom"}, obs_ids[8]),
        ("message", "Project deadline Friday", {"app": "WhatsApp", "sender": "Sarah"}, obs_ids[12]),
    ]
    
    for etype, text, content, obs_id in messages:
        eid = database.insert_evidence_object(
            db_path, etype, current_time, text, content, obs_id
        )
        evidence_ids.append(eid)
    
    # Documents
    docs = [
        ("document", "Invoice #12345 - Acme Corp", {"type": "invoice", "amount": 1500}, obs_ids[3]),
        ("document", "Project Specification v2.0", {"type": "spec", "pages": 12}, obs_ids[7]),
    ]
    
    for etype, text, content, obs_id in docs:
        eid = database.insert_evidence_object(
            db_path, etype, current_time, text, content, obs_id
        )
        evidence_ids.append(eid)
    
    # URLs
    urls = [
        ("url", "https://example.com/ai-agents-future", {"title": "The Future of AI Agents"}, obs_ids[1]),
        ("url", "https://youtube.com/watch?v=react-hooks", {"title": "React Hooks Tutorial"}, obs_ids[15]),
    ]
    
    for etype, text, content, obs_id in urls:
        eid = database.insert_evidence_object(
            db_path, etype, current_time, text, content, obs_id
        )
        evidence_ids.append(eid)
    
    logger.info(f"Created {len(evidence_ids)} evidence objects")
    
    # ==================================================================
    # LAYER 3: Memory Graph - Entities
    # ==================================================================
    logger.info("Creating entities...")
    
    entities = {}
    
    # People
    people = [
        ("Mom", {"entity_type": "person", "relationship": "family", "contact": "frequent"}),
        ("Dad", {"entity_type": "person", "relationship": "family", "contact": "regular"}),
        ("Sarah", {"entity_type": "person", "relationship": "colleague", "role": "Project Manager"}),
        ("Tom", {"entity_type": "person", "relationship": "colleague", "role": "Developer"}),
        ("Alex", {"entity_type": "person", "relationship": "friend", "interest": "gaming"}),
        ("Emma", {"entity_type": "person", "relationship": "friend", "met": "college"}),
    ]
    
    for name, data in people:
        node_id = database.insert_node(db_path, "entity", name, data=data)
        entities[name] = node_id
        # Add aliases
        database.insert_alias(db_path, node_id, name, "name", current_time, current_time)
    
    # Apps
    apps = [
        ("WhatsApp", {"entity_type": "app", "category": "messaging", "usage": "daily"}),
        ("Chrome", {"entity_type": "app", "category": "browser", "usage": "daily"}),
        ("Slack", {"entity_type": "app", "category": "work", "usage": "daily"}),
        ("Gmail", {"entity_type": "app", "category": "email", "usage": "daily"}),
        ("Zoom", {"entity_type": "app", "category": "video", "usage": "frequent"}),
        ("GitHub", {"entity_type": "app", "category": "development", "usage": "daily"}),
        ("Notion", {"entity_type": "app", "category": "productivity", "usage": "daily"}),
        ("Figma", {"entity_type": "app", "category": "design", "usage": "frequent"}),
        ("Spotify", {"entity_type": "app", "category": "music", "usage": "daily"}),
        ("LinkedIn", {"entity_type": "app", "category": "professional", "usage": "occasional"}),
    ]
    
    for name, data in apps:
        node_id = database.insert_node(db_path, "entity", name, data=data)
        entities[name] = node_id
    
    # Companies
    companies = [
        ("Acme Corp", {"entity_type": "company", "relationship": "client"}),
        ("TechStart Inc", {"entity_type": "company", "relationship": "employer"}),
    ]
    
    for name, data in companies:
        node_id = database.insert_node(db_path, "entity", name, data=data)
        entities[name] = node_id
    
    logger.info(f"Created {len(entities)} entities")
    
    # ==================================================================
    # LAYER 3: Memory Graph - Events
    # ==================================================================
    logger.info("Creating events...")
    
    events = []
    
    event_data = [
        ("WhatsApp chat with Mom", 0, 60, {"type": "conversation", "sentiment": "positive"}),
        ("Reading AI article", 120, 180, {"type": "learning", "topic": "AI"}),
        ("Team standup", 240, 300, {"type": "meeting", "team": "engineering"}),
        ("Reviewing invoice", 360, 420, {"type": "admin", "task": "finance"}),
        ("Project planning meeting", 600, 720, {"type": "meeting", "attendees": ["Sarah", "Tom"]}),
        ("Code review session", 1140, 1200, {"type": "work", "pr_number": 234}),
        ("Deep work session", 1380, 1440, {"type": "focus", "activity": "coding"}),
        ("Client communication", 2020, 2100, {"type": "email", "client": "Acme Corp"}),
        ("UI design work", 2160, 2220, {"type": "creative", "tool": "Figma"}),
        ("Weekend planning", 2280, 2340, {"type": "social", "activity": "travel"}),
    ]
    
    for title, t_start, t_end, data in event_data:
        event_id = database.insert_node(
            db_path, "event", title,
            t_start=current_time + t_start,
            t_end=current_time + t_end,
            data=data
        )
        events.append(event_id)
    
    logger.info(f"Created {len(events)} events")
    
    # ==================================================================
    # LAYER 3: Memory Graph - Topics
    # ==================================================================
    logger.info("Creating topics...")
    
    topics = {}
    
    topic_list = [
        ("Family", {"category": "personal", "priority": "high"}),
        ("Work", {"category": "professional", "priority": "high"}),
        ("AI & Technology", {"category": "learning", "interest": "high"}),
        ("Project Management", {"category": "work", "skill": "required"}),
        ("Design", {"category": "creative", "skill": "developing"}),
        ("Social Plans", {"category": "personal", "frequency": "weekly"}),
        ("Finance", {"category": "admin", "importance": "medium"}),
        ("Learning", {"category": "development", "commitment": "ongoing"}),
    ]
    
    for name, data in topic_list:
        topic_id = database.insert_node(db_path, "topic", name, data=data)
        topics[name] = topic_id
    
    logger.info(f"Created {len(topics)} topics")
    
    # ==================================================================
    # LAYER 3: Memory Graph - Claims
    # ==================================================================
    logger.info("Creating claims...")
    
    claims = []
    
    claim_data = [
        ("Mom is a fashion designer", {"confidence": 1.0, "source": "personal knowledge"}),
        ("Dad works in finance", {"confidence": 1.0, "source": "personal knowledge"}),
        ("Sarah is the project manager", {"confidence": 1.0, "source": "work"}),
        ("I prefer morning deep work sessions", {"confidence": 0.9, "source": "observation"}),
        ("Team uses Slack for communication", {"confidence": 1.0, "source": "work"}),
        ("Acme Corp is a regular client", {"confidence": 1.0, "source": "work"}),
        ("I'm learning React development", {"confidence": 1.0, "source": "self"}),
        ("Family dinners are usually at 7pm", {"confidence": 0.8, "source": "pattern"}),
    ]
    
    for title, data in claim_data:
        claim_id = database.insert_node(db_path, "claim", title, data=data)
        claims.append(claim_id)
    
    logger.info(f"Created {len(claims)} claims")
    
    # ==================================================================
    # LAYER 3: Memory Graph - Commitments
    # ==================================================================
    logger.info("Creating commitments...")
    
    commitments = []
    
    commitment_data = [
        ("Call Dad later today", current_time + 3600 * 4, {"priority": "medium", "reminded_by": "Dad"}),
        ("Dinner with family at 7pm", current_time + 3600 * 8, {"priority": "high", "recurring": "often"}),
        ("Submit project by Friday", current_time + 86400 * 3, {"priority": "high", "deadline": "strict"}),
        ("Code review for PR #234", current_time + 86400, {"priority": "medium", "team": "engineering"}),
        ("Finish client email response", current_time + 3600 * 6, {"priority": "high", "client": "Acme Corp"}),
        ("Weekend trip planning", current_time + 86400 * 5, {"priority": "low", "social": True}),
    ]
    
    for title, due_at, data in commitment_data:
        commitment_id = database.insert_node(
            db_path, "commitment", title,
            due_at=due_at,
            data=data
        )
        commitments.append(commitment_id)
    
    logger.info(f"Created {len(commitments)} commitments")
    
    # ==================================================================
    # LAYER 3: Memory Graph - Procedures
    # ==================================================================
    logger.info("Creating procedures...")
    
    procedures = []
    
    procedure_data = [
        ("Morning routine: Check Slack, Gmail, then focus work", {"frequency": "daily", "time": "9am"}),
        ("Code review process: Read code, test locally, provide feedback", {"context": "work", "team": "engineering"}),
        ("Family communication: WhatsApp for quick msgs, calls for important", {"preference": "established"}),
    ]
    
    for title, data in procedure_data:
        proc_id = database.insert_node(db_path, "procedure", title, data=data)
        procedures.append(proc_id)
    
    logger.info(f"Created {len(procedures)} procedures")
    
    # ==================================================================
    # LAYER 3: Memory Graph - Edges (Relationships)
    # ==================================================================
    logger.info("Creating relationships...")
    
    edge_count = 0
    
    # Events -> Entities (INVOLVES)
    event_entity_links = [
        (events[0], entities["Mom"], "INVOLVES"),
        (events[0], entities["WhatsApp"], "USES"),
        (events[2], entities["Sarah"], "INVOLVES"),
        (events[2], entities["Tom"], "INVOLVES"),
        (events[2], entities["Slack"], "USES"),
        (events[4], entities["Sarah"], "INVOLVES"),
        (events[4], entities["Tom"], "INVOLVES"),
        (events[4], entities["Zoom"], "USES"),
        (events[7], entities["Acme Corp"], "INVOLVES"),
        (events[7], entities["Gmail"], "USES"),
        (events[8], entities["Figma"], "USES"),
    ]
    
    for from_id, to_id, edge_type in event_entity_links:
        database.insert_edge(db_path, from_id, to_id, edge_type)
        edge_count += 1
    
    # Events -> Topics (ABOUT)
    event_topic_links = [
        (events[0], topics["Family"], "ABOUT"),
        (events[1], topics["AI & Technology"], "ABOUT"),
        (events[1], topics["Learning"], "ABOUT"),
        (events[2], topics["Work"], "ABOUT"),
        (events[3], topics["Finance"], "ABOUT"),
        (events[4], topics["Project Management"], "ABOUT"),
        (events[4], topics["Work"], "ABOUT"),
        (events[5], topics["Work"], "ABOUT"),
        (events[7], topics["Work"], "ABOUT"),
        (events[8], topics["Design"], "ABOUT"),
        (events[9], topics["Social Plans"], "ABOUT"),
    ]
    
    for from_id, to_id, edge_type in event_topic_links:
        database.insert_edge(db_path, from_id, to_id, edge_type)
        edge_count += 1
    
    # Claims -> Entities (ASSERTS)
    claim_entity_links = [
        (claims[0], entities["Mom"], "ASSERTS"),
        (claims[1], entities["Dad"], "ASSERTS"),
        (claims[2], entities["Sarah"], "ASSERTS"),
        (claims[4], entities["Slack"], "ASSERTS"),
        (claims[5], entities["Acme Corp"], "ASSERTS"),
    ]
    
    for from_id, to_id, edge_type in claim_entity_links:
        database.insert_edge(db_path, from_id, to_id, edge_type)
        edge_count += 1
    
    # Commitments -> Events (RELATES_TO)
    commitment_event_links = [
        (commitments[0], entities["Dad"], "RELATES_TO"),
        (commitments[1], entities["Mom"], "RELATES_TO"),
        (commitments[2], entities["Sarah"], "RELATES_TO"),
        (commitments[4], entities["Acme Corp"], "RELATES_TO"),
    ]
    
    for from_id, to_id, edge_type in commitment_event_links:
        database.insert_edge(db_path, from_id, to_id, edge_type)
        edge_count += 1
    
    logger.info(f"Created {edge_count} relationships")
    
    # ==================================================================
    # LAYER 4: Patterns
    # ==================================================================
    logger.info("Creating patterns...")
    
    pattern_data = [
        ("mom:whatsapp", 15, 3, "Frequent WhatsApp chats with Mom"),
        ("work:slack", 42, 8, "Daily Slack usage for work communication"),
        ("morning:email", 28, 5, "Morning email checking routine"),
        ("sarah:meetings", 12, 4, "Regular project meetings with Sarah"),
        ("focus:spotify", 18, 2, "Using Spotify during focus work"),
        ("family:evening", 10, 1, "Evening family coordination"),
        ("github:code_review", 8, 3, "Regular code review activities"),
    ]
    
    for key, repeat_count, retrieval_count, summary in pattern_data:
        pattern_id = database.upsert_pattern(db_path, key, increment_repeat=False, summary=summary)
        
        # Update counts manually
        import sqlite3
        conn = sqlite3.connect(db_path)
        cur = conn.cursor()
        score = repeat_count + (retrieval_count * 2)
        cur.execute(
            "UPDATE patterns SET repeat_count = ?, retrieval_count = ?, score = ? WHERE pattern_id = ?",
            (repeat_count, retrieval_count, score, pattern_id)
        )
        conn.commit()
        conn.close()
    
    logger.info(f"Created {len(pattern_data)} patterns")
    
    # ==================================================================
    # Link evidence to nodes
    # ==================================================================
    logger.info("Linking evidence to nodes...")
    
    # Link some evidence to events
    if len(evidence_ids) >= 4 and len(events) >= 4:
        database.link_node_evidence(db_path, events[0], evidence_ids[0])
        database.link_node_evidence(db_path, events[3], evidence_ids[3])
    
    logger.info("✅ Demo data creation complete!")
    
    # Print stats
    stats = query.get_memory_stats(db_path)
    
    print("\n" + "="*60)
    print("📊 DEMO DATABASE STATISTICS")
    print("="*60)
    print(f"Observations:      {stats.get('observations', 0)}")
    print(f"Evidence Objects:  {stats.get('evidence_objects', 0)}")
    print(f"Nodes:             {stats.get('nodes', 0)}")
    print(f"  - Entities:      {stats.get('nodes_by_type', {}).get('entity', 0)}")
    print(f"  - Events:        {stats.get('nodes_by_type', {}).get('event', 0)}")
    print(f"  - Topics:        {stats.get('nodes_by_type', {}).get('topic', 0)}")
    print(f"  - Claims:        {stats.get('nodes_by_type', {}).get('claim', 0)}")
    print(f"  - Commitments:   {stats.get('nodes_by_type', {}).get('commitment', 0)}")
    print(f"  - Procedures:    {stats.get('nodes_by_type', {}).get('procedure', 0)}")
    print(f"Edges:             {stats.get('edges', 0)}")
    print(f"Patterns:          {stats.get('patterns', 0)}")
    print("="*60)
    print(f"\n🎉 Database ready: {db_path}")
    print(f"🌐 Start the web interface: python web/app.py --db {db_path}")
    print()


def main():
    parser = argparse.ArgumentParser(description="Populate database with demo data")
    parser.add_argument('--db', default='demo_memory.sqlite', help='Database path')
    parser.add_argument('--overwrite', action='store_true', help='Overwrite existing database')
    
    args = parser.parse_args()
    
    import os
    if os.path.exists(args.db) and not args.overwrite:
        print(f"❌ Database {args.db} already exists. Use --overwrite to replace it.")
        return 1
    
    if os.path.exists(args.db):
        os.remove(args.db)
        print(f"🗑️  Removed existing database")
    
    create_rich_demo_data(args.db)
    return 0


if __name__ == '__main__':
    sys.exit(main())

