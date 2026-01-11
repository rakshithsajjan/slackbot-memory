"""
High-level query interface with formatted responses for LLM context or UI.
"""

import logging
from typing import List, Dict, Any, Optional
import json

import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent.parent.parent))

from core import database
from . import strategies as memory_retrieval

logger = logging.getLogger(__name__)


# ============================================================================
# FORMATTED QUERY RESPONSES
# ============================================================================

def query_memory(
    db_path: str,
    query: str,
    memory_types: Optional[List[str]] = None,
    format_for_llm: bool = True,
    **kwargs
) -> str:
    """
    Query the memory system and get a formatted response.
    
    Args:
        db_path: Path to SQLite database
        query: Natural language query
        memory_types: Optional list of memory types to query
        format_for_llm: If True, format response for LLM consumption
        **kwargs: Additional arguments for specific retrievers
        
    Returns:
        Formatted string response
    """
    logger.info(f"Query: '{query}'")
    
    # Retrieve from memory
    results = memory_retrieval.retrieve_memory(db_path, query, memory_types, **kwargs)
    
    if format_for_llm:
        return _format_results_for_llm(results)
    else:
        return _format_results_for_display(results)


def _format_results_for_llm(results: Dict[str, Any]) -> str:
    """
    Format memory results as context for an LLM.
    
    This creates a structured prompt that an LLM can use to answer
    the user's query.
    """
    lines = []
    lines.append(f"# Memory Query: {results['query']}\n")
    lines.append(f"Memory types searched: {', '.join(results['memory_types_queried'])}\n")
    lines.append("## Retrieved Information\n")
    
    for memory_type, data in results['results'].items():
        lines.append(f"\n### {memory_type.upper()} MEMORY\n")
        
        if memory_type == 'episodic':
            lines.append(_format_episodic_for_llm(data))
        elif memory_type == 'semantic':
            lines.append(_format_semantic_for_llm(data))
        elif memory_type == 'procedural':
            lines.append(_format_procedural_for_llm(data))
        elif memory_type == 'resource':
            lines.append(_format_resource_for_llm(data))
        elif memory_type == 'vault':
            lines.append(_format_vault_for_llm(data))
        elif memory_type == 'prospective':
            lines.append(_format_prospective_for_llm(data))
    
    return '\n'.join(lines)


def _format_results_for_display(results: Dict[str, Any]) -> str:
    """Format memory results for human-readable display."""
    return json.dumps(results, indent=2, default=str)


# ============================================================================
# MEMORY TYPE FORMATTERS FOR LLM
# ============================================================================

def _format_episodic_for_llm(data: Dict[str, Any]) -> str:
    """Format episodic memory for LLM context."""
    lines = []
    
    if data.get('events'):
        lines.append("**Events:**")
        for event in data['events'][:5]:
            time_str = f"{event.get('t_start', 0):.1f}s" if event.get('t_start') else "unknown time"
            lines.append(f"- {event['title']} (at {time_str})")
            if event.get('data_json'):
                lines.append(f"  Details: {event['data_json']}")
    
    if data.get('sessions'):
        lines.append("\n**Sessions:**")
        for session in data['sessions'][:3]:
            lines.append(f"- {session['title']}")
            if session.get('t_start') and session.get('t_end'):
                duration = session['t_end'] - session['t_start']
                lines.append(f"  Duration: {duration:.1f}s")
    
    if data.get('observations'):
        lines.append("\n**Observations (what was seen):**")
        for obs in data['observations'][:10]:
            lines.append(f"- Time {obs['t_start']:.1f}s: {obs['mini_summary']}")
            if obs.get('app_context'):
                lines.append(f"  App: {obs['app_context']}")
            if obs.get('ocr_text'):
                lines.append(f"  Text visible: {obs['ocr_text'][:100]}...")
    
    return '\n'.join(lines) if lines else "No episodic memories found."


def _format_semantic_for_llm(data: Dict[str, Any]) -> str:
    """Format semantic memory for LLM context."""
    lines = []
    
    if data.get('entities'):
        lines.append("**Entities (people, companies, apps, places):**")
        for entity in data['entities'][:10]:
            lines.append(f"- {entity['title']}")
            if entity.get('data_json'):
                etype = entity['data_json'].get('entity_type', 'unknown')
                lines.append(f"  Type: {etype}")
    
    if data.get('claims'):
        lines.append("\n**Claims (facts and preferences):**")
        for claim in data['claims'][:10]:
            lines.append(f"- {claim['title']}")
            if claim.get('data_json'):
                lines.append(f"  Details: {claim['data_json']}")
    
    if data.get('topics'):
        lines.append("\n**Topics:**")
        for topic in data['topics']:
            lines.append(f"- {topic['title']}")
    
    if data.get('relationships'):
        lines.append("\n**Relationships:**")
        for edge in data['relationships'][:10]:
            lines.append(f"- Node {edge['from_node_id']} --{edge['edge_type']}--> Node {edge['to_node_id']}")
    
    return '\n'.join(lines) if lines else "No semantic memories found."


def _format_procedural_for_llm(data: Dict[str, Any]) -> str:
    """Format procedural memory for LLM context."""
    lines = []
    
    if data.get('procedures'):
        lines.append("**Procedures (how the user does things):**")
        for proc in data['procedures']:
            lines.append(f"- {proc['title']}")
            if proc.get('data_json'):
                lines.append(f"  Details: {proc['data_json']}")
    
    if data.get('patterns'):
        lines.append("\n**Patterns and routines:**")
        for pattern in data['patterns'][:10]:
            lines.append(f"- {pattern['key']} (seen {pattern['repeat_count']} times)")
            if pattern.get('summary'):
                lines.append(f"  {pattern['summary']}")
    
    return '\n'.join(lines) if lines else "No procedural memories found."


def _format_resource_for_llm(data: Dict[str, Any]) -> str:
    """Format resource memory for LLM context."""
    lines = []
    
    if data.get('artifacts'):
        lines.append("**Artifacts:**")
        for artifact in data['artifacts'][:10]:
            lines.append(f"- {artifact['title']}")
            if artifact.get('data_json'):
                lines.append(f"  Details: {artifact['data_json']}")
    
    if data.get('evidence_objects'):
        lines.append("\n**Documents, URLs, and other resources:**")
        for evidence in data['evidence_objects'][:15]:
            etype = evidence['type']
            lines.append(f"- [{etype}] {evidence['content_text'][:100]}")
            if evidence.get('content_json'):
                lines.append(f"  Metadata: {evidence['content_json']}")
    
    return '\n'.join(lines) if lines else "No resource memories found."


def _format_vault_for_llm(data: Dict[str, Any]) -> str:
    """Format vault memory for LLM context."""
    lines = []
    lines.append("⚠️  SENSITIVE INFORMATION ⚠️\n")
    
    if data.get('claims'):
        lines.append("**Sensitive claims:**")
        for claim in data['claims'][:5]:
            lines.append(f"- {claim['title']}")
            # Don't expose full details in formatted output
            lines.append(f"  (stored securely)")
    
    return '\n'.join(lines) if lines else "No vault memories found."


def _format_prospective_for_llm(data: Dict[str, Any]) -> str:
    """Format prospective memory for LLM context."""
    lines = []
    
    if data.get('commitments'):
        lines.append("**Commitments and TODOs:**")
        for commitment in data['commitments']:
            status = "✅ Fulfilled" if commitment.get('fulfilled') else "⏳ Pending"
            lines.append(f"- {commitment['title']} [{status}]")
            
            if commitment.get('due_at'):
                import datetime
                due_date = datetime.datetime.fromtimestamp(commitment['due_at'])
                lines.append(f"  Due: {due_date.strftime('%Y-%m-%d %H:%M')}")
            
            if commitment.get('data_json'):
                lines.append(f"  Details: {commitment['data_json']}")
    
    return '\n'.join(lines) if lines else "No prospective memories found."


# ============================================================================
# SPECIALIZED QUERY FUNCTIONS
# ============================================================================

def what_happened_at(db_path: str, time: float, window: float = 300.0) -> str:
    """
    Query what happened at a specific time (±window).
    
    Args:
        db_path: Path to SQLite database
        time: Time in seconds
        window: Time window in seconds (default 5 minutes)
        
    Returns:
        Formatted response
    """
    results = memory_retrieval.retrieve_episodic(
        db_path,
        query="",
        t_start=time - window,
        t_end=time + window,
        limit=20
    )
    
    return _format_episodic_for_llm(results)


def who_is(db_path: str, name: str) -> str:
    """
    Query information about a person or entity.
    
    Args:
        db_path: Path to SQLite database
        name: Entity name
        
    Returns:
        Formatted response
    """
    results = memory_retrieval.retrieve_semantic(
        db_path,
        query=f"who is {name}",
        entity_name=name,
        limit=20
    )
    
    return _format_semantic_for_llm(results)


def how_do_i(db_path: str, action: str) -> str:
    """
    Query how the user typically does something.
    
    Args:
        db_path: Path to SQLite database
        action: Action description
        
    Returns:
        Formatted response
    """
    results = memory_retrieval.retrieve_procedural(
        db_path,
        query=f"how do I {action}",
        limit=10
    )
    
    return _format_procedural_for_llm(results)


def find_resource(db_path: str, description: str) -> str:
    """
    Find a document, article, or other resource.
    
    Args:
        db_path: Path to SQLite database
        description: Description of what to find
        
    Returns:
        Formatted response
    """
    results = memory_retrieval.retrieve_resources(
        db_path,
        query=description,
        limit=20
    )
    
    return _format_resource_for_llm(results)


def whats_next(db_path: str) -> str:
    """
    Query upcoming commitments and TODOs.
    
    Args:
        db_path: Path to SQLite database
        
    Returns:
        Formatted response
    """
    import time
    current_time = time.time()
    
    results = memory_retrieval.retrieve_prospective(
        db_path,
        query=None,
        time_window=(current_time, current_time + 86400 * 7),  # Next 7 days
        include_past=False,
        limit=20
    )
    
    return _format_prospective_for_llm(results)


# ============================================================================
# STATISTICS AND INSIGHTS
# ============================================================================

def get_memory_stats(db_path: str) -> Dict[str, Any]:
    """
    Get statistics about the memory database.
    
    Args:
        db_path: Path to SQLite database
        
    Returns:
        Dictionary with statistics
    """
    import sqlite3
    conn = sqlite3.connect(db_path)
    cur = conn.cursor()
    
    stats = {}
    
    # Count tables
    tables = [
        'blobs', 'observations', 'evidence_objects', 'nodes', 'edges',
        'aliases', 'patterns', 'embeddings'
    ]
    
    for table in tables:
        cur.execute(f"SELECT COUNT(*) FROM {table}")
        stats[table] = cur.fetchone()[0]
    
    # Node type breakdown
    cur.execute("SELECT type, COUNT(*) FROM nodes GROUP BY type")
    stats['nodes_by_type'] = {row[0]: row[1] for row in cur.fetchall()}
    
    # Edge type breakdown
    cur.execute("SELECT edge_type, COUNT(*) FROM edges GROUP BY edge_type")
    stats['edges_by_type'] = {row[0]: row[1] for row in cur.fetchall()}
    
    # Evidence type breakdown
    cur.execute("SELECT type, COUNT(*) FROM evidence_objects GROUP BY type")
    stats['evidence_by_type'] = {row[0]: row[1] for row in cur.fetchall()}
    
    # Top patterns
    cur.execute("SELECT key, score, repeat_count FROM patterns ORDER BY score DESC LIMIT 10")
    stats['top_patterns'] = [
        {'key': row[0], 'score': row[1], 'repeat_count': row[2]}
        for row in cur.fetchall()
    ]
    
    # Time range
    cur.execute("SELECT MIN(t_start), MAX(t_end) FROM observations")
    time_range = cur.fetchone()
    if time_range[0] and time_range[1]:
        stats['time_range'] = {
            'start': time_range[0],
            'end': time_range[1],
            'duration': time_range[1] - time_range[0]
        }
    
    conn.close()
    
    return stats


def print_memory_stats(db_path: str) -> None:
    """Print memory statistics in a human-readable format."""
    stats = get_memory_stats(db_path)
    
    print("\n=== MEMORY SYSTEM STATISTICS ===\n")
    
    print("## Core Counts:")
    for key in ['blobs', 'observations', 'evidence_objects', 'nodes', 'edges', 'patterns']:
        print(f"  {key:20s}: {stats.get(key, 0):,}")
    
    if stats.get('nodes_by_type'):
        print("\n## Nodes by Type:")
        for node_type, count in sorted(stats['nodes_by_type'].items()):
            print(f"  {node_type:20s}: {count:,}")
    
    if stats.get('edges_by_type'):
        print("\n## Edges by Type:")
        for edge_type, count in sorted(stats['edges_by_type'].items()):
            print(f"  {edge_type:20s}: {count:,}")
    
    if stats.get('top_patterns'):
        print("\n## Top Patterns:")
        for pattern in stats['top_patterns']:
            print(f"  {pattern['key']:30s} - score: {pattern['score']:.1f}, "
                  f"seen: {pattern['repeat_count']}x")
    
    if stats.get('time_range'):
        duration_hours = stats['time_range']['duration'] / 3600
        print(f"\n## Time Coverage:")
        print(f"  Total duration: {duration_hours:.1f} hours")
    
    print("\n" + "="*40 + "\n")

