#!/usr/bin/env python3
"""
Example demonstrating the comprehensive memory system.

This script shows how to:
1. Initialize the memory database
2. Create observations, evidence, and graph nodes manually
3. Query different memory types
4. Use the memory system programmatically

This is useful for understanding the API and testing without processing videos.
"""

import os
import sys
import logging
import time

from dotenv import load_dotenv

import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent.parent))

from core import database
from core.retrieval import query, strategies as memory_retrieval

# Configure logging
logging.basicConfig(level=logging.INFO, format='%(levelname)s: %(message)s')
logger = logging.getLogger(__name__)


def example_create_memories(db_path: str) -> None:
    """
    Example: Create sample memories manually.
    
    This demonstrates how to programmatically build the memory graph
    without processing videos.
    """
    print("\n" + "="*60)
    print("EXAMPLE 1: Creating Memories Manually")
    print("="*60 + "\n")
    
    # Initialize database
    database.init_memory_db(db_path)
    logger.info(f"Initialized database: {db_path}")
    
    # Create a blob (raw evidence)
    blob_id = database.insert_blob(
        db_path,
        uri="/path/to/video.mp4",
        blob_type="video",
        metadata={"source": "iPhone screen recording"}
    )
    logger.info(f"Created blob: {blob_id}")
    
    # Create observations (time slices)
    current_time = time.time()
    
    obs1_id = database.insert_observation(
        db_path,
        t_start=current_time,
        t_end=current_time + 60,
        ocr_text="WhatsApp: Hey Mom, how are you?",
        mini_summary="Chatting with Mom on WhatsApp",
        app_context="WhatsApp",
        blob_ids=[blob_id]
    )
    logger.info(f"Created observation: {obs1_id}")
    
    obs2_id = database.insert_observation(
        db_path,
        t_start=current_time + 120,
        t_end=current_time + 180,
        ocr_text="Chrome: Reading about AI agents",
        mini_summary="Reading article about AI agents",
        app_context="Chrome",
        blob_ids=[blob_id]
    )
    logger.info(f"Created observation: {obs2_id}")
    
    # Create evidence objects
    msg_evidence = database.insert_evidence_object(
        db_path,
        evidence_type="message",
        t=current_time,
        content_text="Hey Mom, how are you?",
        content_json={"app": "WhatsApp", "recipient": "Mom"},
        source_observation_id=obs1_id
    )
    logger.info(f"Created message evidence: {msg_evidence}")
    
    url_evidence = database.insert_evidence_object(
        db_path,
        evidence_type="url",
        t=current_time + 120,
        content_text="https://example.com/ai-agents",
        content_json={"title": "The Future of AI Agents"},
        source_observation_id=obs2_id
    )
    logger.info(f"Created URL evidence: {url_evidence}")
    
    # Create entity nodes
    mom_id = database.insert_node(
        db_path,
        node_type="entity",
        title="Mom",
        data={"entity_type": "person", "relationship": "family"}
    )
    logger.info(f"Created entity node (Mom): {mom_id}")
    
    # Create alias for Mom
    database.insert_alias(
        db_path,
        entity_node_id=mom_id,
        alias_text="Mom",
        alias_type="name",
        first_seen_at=current_time
    )
    
    whatsapp_id = database.insert_node(
        db_path,
        node_type="entity",
        title="WhatsApp",
        data={"entity_type": "app"}
    )
    logger.info(f"Created entity node (WhatsApp): {whatsapp_id}")
    
    # Create event nodes
    chat_event_id = database.insert_node(
        db_path,
        node_type="event",
        title="Chatting with Mom on WhatsApp",
        t_start=current_time,
        t_end=current_time + 60,
        data={"observation_id": obs1_id}
    )
    logger.info(f"Created event node: {chat_event_id}")
    
    # Create edges (relationships)
    edge1 = database.insert_edge(
        db_path,
        from_node_id=chat_event_id,
        to_node_id=mom_id,
        edge_type="INVOLVES"
    )
    logger.info(f"Created edge (event -> Mom): {edge1}")
    
    edge2 = database.insert_edge(
        db_path,
        from_node_id=chat_event_id,
        to_node_id=whatsapp_id,
        edge_type="USES"
    )
    logger.info(f"Created edge (event -> WhatsApp): {edge2}")
    
    # Link evidence to nodes
    database.link_node_evidence(db_path, chat_event_id, msg_evidence)
    logger.info("Linked message evidence to event")
    
    # Create a topic
    topic_id = database.insert_node(
        db_path,
        node_type="topic",
        title="Family Communication"
    )
    edge3 = database.insert_edge(
        db_path,
        from_node_id=chat_event_id,
        to_node_id=topic_id,
        edge_type="ABOUT"
    )
    logger.info(f"Created topic and linked to event: {topic_id}")
    
    # Create a claim (semantic memory)
    claim_id = database.insert_node(
        db_path,
        node_type="claim",
        title="Mom is a fashion designer",
        data={"confidence": 1.0, "first_stated": current_time}
    )
    
    edge4 = database.insert_edge(
        db_path,
        from_node_id=claim_id,
        to_node_id=mom_id,
        edge_type="ASSERTS"
    )
    logger.info(f"Created claim about Mom: {claim_id}")
    
    # Create a commitment (prospective memory)
    tomorrow = current_time + 86400
    commitment_id = database.insert_node(
        db_path,
        node_type="commitment",
        title="Call Mom tomorrow",
        due_at=tomorrow,
        data={"priority": "high"}
    )
    logger.info(f"Created commitment: {commitment_id}")
    
    # Create a pattern
    pattern_id = database.upsert_pattern(
        db_path,
        key="mom:whatsapp",
        increment_repeat=True,
        summary="Regular WhatsApp chats with Mom"
    )
    database.link_pattern_node(db_path, pattern_id, mom_id)
    database.link_pattern_node(db_path, pattern_id, whatsapp_id)
    logger.info(f"Created pattern: {pattern_id}")
    
    print("\n✅ Created sample memories successfully!")


def example_query_memories(db_path: str) -> None:
    """
    Example: Query different types of memories.
    """
    print("\n" + "="*60)
    print("EXAMPLE 2: Querying Memories")
    print("="*60 + "\n")
    
    # Episodic query
    print("\n--- EPISODIC QUERY: What happened? ---")
    result = memory_retrieval.retrieve_episodic(
        db_path,
        query="WhatsApp",
        limit=5
    )
    print(f"Found {len(result['observations'])} observations")
    print(f"Found {len(result['events'])} events")
    
    # Semantic query
    print("\n--- SEMANTIC QUERY: Who is Mom? ---")
    result = memory_retrieval.retrieve_semantic(
        db_path,
        query="Mom",
        entity_name="Mom",
        limit=5
    )
    print(f"Found {len(result['entities'])} entities")
    print(f"Found {len(result['claims'])} claims")
    print(f"Found {len(result['relationships'])} relationships")
    
    # Prospective query
    print("\n--- PROSPECTIVE QUERY: What's next? ---")
    result = memory_retrieval.retrieve_prospective(
        db_path,
        query=None,
        include_past=False,
        limit=5
    )
    print(f"Found {len(result['commitments'])} commitments")
    for commitment in result['commitments']:
        status = "✅" if commitment.get('fulfilled') else "⏳"
        print(f"  {status} {commitment['title']}")
    
    # Unified query
    print("\n--- UNIFIED QUERY: Natural language ---")
    query_text = "what did I do with Mom?"
    formatted_result = query.query_memory(
        db_path,
        query_text,
        format_for_llm=True
    )
    print(formatted_result[:500] + "...")  # Print first 500 chars


def example_statistics(db_path: str) -> None:
    """
    Example: Get memory statistics.
    """
    print("\n" + "="*60)
    print("EXAMPLE 3: Memory Statistics")
    print("="*60 + "\n")
    
    query.print_memory_stats(db_path)


def example_graph_traversal(db_path: str) -> None:
    """
    Example: Traverse the memory graph.
    """
    print("\n" + "="*60)
    print("EXAMPLE 4: Graph Traversal")
    print("="*60 + "\n")
    
    # Find Mom entity
    entities = database.get_nodes(db_path, node_type='entity', title_query='Mom', limit=1)
    
    if not entities:
        print("No Mom entity found (run example 1 first)")
        return
    
    mom = entities[0]
    print(f"Found entity: {mom['title']} (ID: {mom['node_id']})")
    
    # Get all edges connected to Mom
    edges = database.get_node_edges(db_path, mom['node_id'], direction='both')
    print(f"\nMom is connected to {len(edges)} other nodes:")
    
    for edge in edges:
        if edge['from_node_id'] == mom['node_id']:
            # Outgoing edge
            other_node_id = edge['to_node_id']
            direction = f"--{edge['edge_type']}-->"
        else:
            # Incoming edge
            other_node_id = edge['from_node_id']
            direction = f"<--{edge['edge_type']}--"
        
        # Get the other node
        other_nodes = database.get_nodes(db_path, limit=1000)
        other_node = next((n for n in other_nodes if n['node_id'] == other_node_id), None)
        
        if other_node:
            print(f"  {mom['title']} {direction} {other_node['title']} ({other_node['type']})")


def example_patterns(db_path: str) -> None:
    """
    Example: Work with patterns.
    """
    print("\n" + "="*60)
    print("EXAMPLE 5: Patterns and Routines")
    print("="*60 + "\n")
    
    # Get top patterns
    patterns = database.get_top_patterns(db_path, limit=10)
    
    print(f"Top {len(patterns)} patterns:\n")
    for pattern in patterns:
        print(f"  Pattern: {pattern['key']}")
        print(f"    Score: {pattern['score']:.1f}")
        print(f"    Seen: {pattern['repeat_count']}x")
        print(f"    Retrieved: {pattern['retrieval_count']}x")
        if pattern.get('summary'):
            print(f"    Summary: {pattern['summary']}")
        print()


def main() -> int:
    """Run all examples."""
    load_dotenv()
    
    # Use a test database
    db_path = "example_memory.sqlite"
    
    print("\n" + "="*60)
    print("COMPREHENSIVE MEMORY SYSTEM - EXAMPLES")
    print("="*60)
    
    # Clean start
    if os.path.exists(db_path):
        os.remove(db_path)
        print(f"\nRemoved existing database: {db_path}")
    
    try:
        # Run examples
        example_create_memories(db_path)
        example_query_memories(db_path)
        example_statistics(db_path)
        example_graph_traversal(db_path)
        example_patterns(db_path)
        
        print("\n" + "="*60)
        print("✅ All examples completed successfully!")
        print("="*60)
        print(f"\nTest database: {db_path}")
        print("You can explore it with:")
        print(f"  sqlite3 {db_path}")
        print(f"  python query_memory.py --db {db_path} --stats")
        print()
        
        return 0
        
    except Exception as e:
        logger.error(f"Example failed: {e}", exc_info=True)
        print(f"\n❌ Error: {e}")
        return 1


if __name__ == "__main__":
    sys.exit(main())

