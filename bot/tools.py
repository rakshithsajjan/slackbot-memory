"""
Memory system tools exposed to the LLM.
Each tool is a wrapper around memory retrieval functions.
"""

from typing import Optional, List, Dict, Any
from memory.core.retrieval import strategies, query as memory_query
from memory.core import database
from . import config
import time
import json


def retrieve_tasks(user_name: Optional[str] = None) -> Dict[str, Any]:
    """
    Get tasks/commitments for a user.
    
    Args:
        user_name: Name of user (e.g., "Alice", "@bob")
                   If None, retrieves all tasks
    
    Returns:
        Dictionary with commitments list
    """
    # Get all prospective memories
    result = strategies.retrieve_prospective(
        db_path=config.DB_PATH,
        query=user_name if user_name else None,
        include_past=False,
        limit=50
    )
    
    commitments = result.get("commitments", [])
    
    # Filter by user if specified
    if user_name:
        # Try to find user entity by alias
        entity_id = database.find_entity_by_alias(config.DB_PATH, user_name)
        if entity_id:
            # Filter commitments assigned to this user
            filtered = []
            for commit in commitments:
                edges = database.get_node_edges(
                    config.DB_PATH,
                    commit["node_id"],
                    direction="out",
                    edge_type="ASSIGNED_TO"
                )
                for edge in edges:
                    if edge["to_node_id"] == entity_id:
                        filtered.append(commit)
                        break
            commitments = filtered
    
    return {
        "user": user_name,
        "task_count": len(commitments),
        "tasks": commitments
    }


def search_episodic_memory(
    query: str,
    time_range: Optional[str] = None,
    channel: Optional[str] = None
) -> Dict[str, Any]:
    """
    Search for what happened at a specific time or around an event.
    
    Args:
        query: Search query (can be empty for pure time-based search)
        time_range: Human-readable time range like "last week", "yesterday"
        channel: Optional channel name filter
    
    Returns:
        Dictionary with observations, events, sessions
    """
    # Parse time range
    t_start, t_end = _parse_time_range(time_range) if time_range else (None, None)
    
    # Retrieve episodic memories
    result = strategies.retrieve_episodic(
        db_path=config.DB_PATH,
        query=query,
        t_start=t_start,
        t_end=t_end,
        limit=30
    )
    
    # Filter by channel if specified
    if channel:
        observations = result.get("observations", [])
        filtered = []
        for obs in observations:
            metadata_str = obs.get("metadata_json", "")
            if metadata_str:
                try:
                    metadata = json.loads(metadata_str) if isinstance(metadata_str, str) else metadata_str
                    if channel.lower() in metadata.get("channel_name", "").lower():
                        filtered.append(obs)
                except:
                    pass
        result["observations"] = filtered
    
    return result


def search_semantic_memory(query: str, entity_name: Optional[str] = None) -> Dict[str, Any]:
    """
    Search for facts about entities, relationships, claims.
    
    Args:
        query: Search query
        entity_name: Optional specific entity to focus on
    
    Returns:
        Dictionary with entities, claims, topics, relationships
    """
    return strategies.retrieve_semantic(
        db_path=config.DB_PATH,
        query=query,
        entity_name=entity_name,
        limit=20
    )


def search_messages(query: str, channel: Optional[str] = None) -> List[Dict[str, Any]]:
    """
    Full-text search for messages.
    
    Args:
        query: Search term
        channel: Optional channel filter
    
    Returns:
        List of matching observations
    """
    return database.search_observations(
        db_path=config.DB_PATH,
        query=query,
        limit=30
    )


def get_entity_relationships(entity_name: str) -> Dict[str, Any]:
    """
    Get relationships for an entity (who works with whom, etc.)
    
    Args:
        entity_name: Name of person/project
    
    Returns:
        Dictionary with entity info and relationships
    """
    # Find entity by alias
    entity_id = database.find_entity_by_alias(config.DB_PATH, entity_name)
    
    if not entity_id:
        return {"error": f"Entity '{entity_name}' not found"}
    
    # Get entity node
    entities = database.get_nodes(config.DB_PATH, node_type="entity", limit=100)
    entity = next((e for e in entities if e["node_id"] == entity_id), None)
    
    # Get edges
    edges = database.get_node_edges(config.DB_PATH, entity_id, direction="both")
    
    # Get connected nodes
    relationships = []
    for edge in edges:
        # Get the other node
        other_id = edge["to_node_id"] if edge["from_node_id"] == entity_id else edge["from_node_id"]
        other_nodes = database.get_nodes(config.DB_PATH, limit=1000)
        other_node = next((n for n in other_nodes if n["node_id"] == other_id), None)
        
        if other_node:
            relationships.append({
                "edge_type": edge["edge_type"],
                "direction": "out" if edge["from_node_id"] == entity_id else "in",
                "related_to": other_node["title"],
                "related_type": other_node["type"]
            })
    
    return {
        "entity": entity,
        "relationship_count": len(relationships),
        "relationships": relationships
    }


def get_statistics() -> Dict[str, Any]:
    """
    Get memory database statistics.
    
    Returns:
        Dictionary with counts, breakdowns, time range
    """
    return memory_query.get_memory_stats(config.DB_PATH)


def _parse_time_range(time_range: str) -> tuple:
    """
    Parse human-readable time range to unix timestamps.
    
    Examples:
        "last week" → (7 days ago, now)
        "yesterday" → (yesterday start, yesterday end)
        "this month" → (month start, now)
    """
    now = time.time()
    
    if "last week" in time_range.lower():
        return (now - 7 * 86400, now)
    elif "yesterday" in time_range.lower():
        return (now - 86400, now)
    elif "this week" in time_range.lower():
        return (now - 7 * 86400, now)
    elif "this month" in time_range.lower():
        return (now - 30 * 86400, now)
    else:
        return (None, None)
