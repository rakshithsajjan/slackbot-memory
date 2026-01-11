"""
Memory consolidation layer.

Periodic cleanup and optimization:
1. Entity deduplication (merge "Mom", "mama", "mom")
2. Session consolidation (merge fragmented sessions)
3. Pattern detection (recognize routines)
4. Memory compression (summarize old data)

Run daily/weekly to keep memory graph clean and efficient.
"""

import logging
import sqlite3
from typing import List, Dict, Any, Optional, Tuple
import json

from core import database

logger = logging.getLogger(__name__)


def consolidate_memory(
    db_path: str,
    genai_client: Any = None,
    dry_run: bool = False
) -> Dict[str, Any]:
    """
    Run all consolidation steps.
    
    Args:
        db_path: Database path
        genai_client: Optional Gemini client for intelligent merging
        dry_run: If True, report what would be done without making changes
        
    Returns:
        Statistics about consolidation
    """
    stats = {
        'entities_merged': 0,
        'sessions_merged': 0,
        'patterns_detected': 0,
        'observations_compressed': 0
    }
    
    logger.info("Starting memory consolidation...")
    
    # Step 1: Entity deduplication
    logger.info("Step 1/4: Deduplicating entities...")
    stats['entities_merged'] = deduplicate_entities(db_path, genai_client, dry_run)
    
    # Step 2: Session consolidation
    logger.info("Step 2/4: Consolidating sessions...")
    stats['sessions_merged'] = consolidate_sessions(db_path, dry_run)
    
    # Step 3: Pattern detection
    logger.info("Step 3/4: Detecting patterns...")
    stats['patterns_detected'] = detect_patterns(db_path, dry_run)
    
    # Step 4: Memory compression
    logger.info("Step 4/4: Compressing old observations...")
    stats['observations_compressed'] = compress_old_observations(db_path, dry_run)
    
    logger.info(f"Consolidation complete: {stats}")
    return stats


# ============================================================================
# ENTITY DEDUPLICATION
# ============================================================================

def deduplicate_entities(
    db_path: str,
    genai_client: Any = None,
    dry_run: bool = False
) -> int:
    """
    Find and merge duplicate entities.
    
    Examples:
    - "Mom", "mama", "mom" → merge to "Mom"
    - "+972-52-636-7766", "Dana Ann" → link as aliases of same person
    - "WhatsApp", "whatsapp" → merge
    
    Returns:
        Number of entities merged
    """
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    cur = conn.cursor()
    
    # Find potential duplicates (same type, similar name)
    cur.execute("""
        SELECT node_id, title, type, data_json
        FROM nodes
        WHERE type IN ('entity', 'topic')
        ORDER BY type, LOWER(title)
    """)
    
    entities = [dict(row) for row in cur.fetchall()]
    conn.close()
    
    merged_count = 0
    
    # Simple deduplication: exact match ignoring case
    seen = {}
    
    for entity in entities:
        key = (entity['type'], entity['title'].lower())
        
        if key in seen:
            # Duplicate found
            original_id = seen[key]
            duplicate_id = entity['node_id']
            
            logger.info(f"Duplicate: '{entity['title']}' (ID {duplicate_id}) → merging into ID {original_id}")
            
            if not dry_run:
                _merge_entities(db_path, duplicate_id, original_id)
            
            merged_count += 1
        else:
            seen[key] = entity['node_id']
    
    logger.info(f"Merged {merged_count} duplicate entities")
    return merged_count


def _merge_entities(db_path: str, from_id: int, to_id: int) -> None:
    """Merge entity from_id into to_id."""
    conn = sqlite3.connect(db_path)
    cur = conn.cursor()
    
    # Move all edges
    cur.execute("UPDATE edges SET from_node_id = ? WHERE from_node_id = ?", (to_id, from_id))
    cur.execute("UPDATE edges SET to_node_id = ? WHERE to_node_id = ?", (to_id, from_id))
    
    # Move all evidence links
    cur.execute("UPDATE evidence_links SET node_id = ? WHERE node_id = ?", (to_id, from_id))
    
    # Move aliases
    cur.execute("UPDATE aliases SET entity_node_id = ? WHERE entity_node_id = ?", (to_id, from_id))
    
    # Delete the duplicate
    cur.execute("DELETE FROM nodes WHERE node_id = ?", (from_id,))
    
    conn.commit()
    conn.close()


# ============================================================================
# SESSION CONSOLIDATION
# ============================================================================

def consolidate_sessions(db_path: str, dry_run: bool = False) -> int:
    """
    Merge fragmented sessions.
    
    Example:
    - "WhatsApp with Mom" (2:00-2:05)
    - "WhatsApp with Mom" (2:06-2:10)
    → Merge into one session (2:00-2:10)
    
    Returns:
        Number of sessions merged
    """
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    cur = conn.cursor()
    
    # Get all sessions ordered by time
    cur.execute("""
        SELECT node_id, title, t_start, t_end, data_json
        FROM nodes
        WHERE type = 'session'
        ORDER BY t_start
    """)
    
    sessions = [dict(row) for row in cur.fetchall()]
    conn.close()
    
    logger.info(f"Found {len(sessions)} sessions to analyze")
    
    if len(sessions) < 2:
        logger.info("Not enough sessions to merge")
        return 0
    
    merged_count = 0
    skip_next = False
    
    for i in range(len(sessions) - 1):
        if skip_next:
            skip_next = False
            continue
        
        curr = sessions[i]
        next_sess = sessions[i + 1]
        
        # Check if should merge
        same_title = curr['title'] == next_sess['title']
        time_gap = next_sess['t_start'] - curr['t_end']
        close_enough = time_gap < 120  # Within 2 minutes
        
        if same_title and close_enough:
            logger.info(f"Merging sessions: '{curr['title']}' (gap: {time_gap:.0f}s)")
            
            if not dry_run:
                _merge_sessions(db_path, curr['node_id'], next_sess['node_id'])
            
            merged_count += 1
            skip_next = True
    
    logger.info(f"Merged {merged_count} fragmented sessions")
    return merged_count


def _merge_sessions(db_path: str, session1_id: int, session2_id: int) -> None:
    """Merge session2 into session1."""
    conn = sqlite3.connect(db_path)
    cur = conn.cursor()
    
    # Get session1 data
    cur.execute("SELECT t_start, t_end, data_json FROM nodes WHERE node_id = ?", (session1_id,))
    sess1 = cur.fetchone()
    
    # Get session2 data
    cur.execute("SELECT t_start, t_end, data_json FROM nodes WHERE node_id = ?", (session2_id,))
    sess2 = cur.fetchone()
    
    # Merge time range
    new_t_start = min(sess1[0], sess2[0])
    new_t_end = max(sess1[1], sess2[1])
    
    # Merge observation IDs
    data1 = json.loads(sess1[2]) if sess1[2] else {}
    data2 = json.loads(sess2[2]) if sess2[2] else {}
    
    obs_ids = data1.get('observation_ids', []) + data2.get('observation_ids', [])
    data1['observation_ids'] = obs_ids
    
    # Update session1
    cur.execute(
        "UPDATE nodes SET t_start = ?, t_end = ?, data_json = ? WHERE node_id = ?",
        (new_t_start, new_t_end, json.dumps(data1), session1_id)
    )
    
    # Move edges from session2 to session1
    cur.execute("UPDATE edges SET from_node_id = ? WHERE from_node_id = ?", (session1_id, session2_id))
    cur.execute("UPDATE edges SET to_node_id = ? WHERE to_node_id = ?", (session1_id, session2_id))
    
    # Delete session2
    cur.execute("DELETE FROM nodes WHERE node_id = ?", (session2_id,))
    
    conn.commit()
    conn.close()


# ============================================================================
# PATTERN DETECTION
# ============================================================================

def detect_patterns(db_path: str, dry_run: bool = False) -> int:
    """
    Detect recurring patterns and update pattern table.
    
    Examples:
    - "mom:whatsapp" appears 20x → high score
    - "morning:email" appears every day → routine
    
    Returns:
        Number of patterns detected
    """
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    cur = conn.cursor()
    
    # Simpler pattern detection: entity + app combinations from sessions
    cur.execute("""
        SELECT 
            GROUP_CONCAT(DISTINCT n1.title) as entities,
            n2.title as app,
            COUNT(*) as count
        FROM edges e1
        JOIN nodes s ON e1.from_node_id = s.node_id AND s.type = 'session'
        JOIN nodes n1 ON e1.to_node_id = n1.node_id AND n1.type = 'entity'
        JOIN edges e2 ON s.node_id = e2.from_node_id
        JOIN nodes n2 ON e2.to_node_id = n2.node_id AND n2.type = 'entity'
        WHERE n2.data_json LIKE '%app%'
        GROUP BY n2.title
        HAVING count >= 2
        ORDER BY count DESC
        LIMIT 20
    """)
    
    patterns = [dict(row) for row in cur.fetchall()]
    logger.info(f"Found {len(patterns)} potential patterns")
    conn.close()
    
    pattern_count = 0
    
    for pattern in patterns:
        # Use 'entities' (plural) as returned by the SQL query
        entity_clean = pattern.get('entities', '').lower().replace(' ', '_') if pattern.get('entities') else 'unknown'
        app_clean = pattern.get('app', '').lower().replace(' ', '_') if pattern.get('app') else 'unknown'
        pattern_key = f"{entity_clean}:{app_clean}"
        
        logger.info(f"Pattern detected: {pattern_key} ({pattern['count']}x)")
        
        if not dry_run:
            database.upsert_pattern(
                db_path,
                key=pattern_key,
                increment_repeat=False,
                summary=f"{pattern.get('entities', 'unknown')} on {pattern.get('app', 'unknown')}"
            )
            
            # Update count manually
            conn = sqlite3.connect(db_path)
            cur = conn.cursor()
            cur.execute(
                "UPDATE patterns SET repeat_count = ?, score = ? WHERE key = ?",
                (pattern['count'], pattern['count'], pattern_key)
            )
            conn.commit()
            conn.close()
        
        pattern_count += 1
    
    logger.info(f"Detected {pattern_count} patterns")
    return pattern_count


# ============================================================================
# MEMORY COMPRESSION
# ============================================================================

def compress_old_observations(
    db_path: str,
    dry_run: bool = False,
    age_days: int = 30
) -> int:
    """
    Compress old observations to save space.
    
    For observations older than age_days (by creation date, not video time):
    - Keep the graph nodes/edges
    - Optionally remove raw OCR text
    - Add "archived" flag
    
    Returns:
        Number of observations compressed
    """
    import time
    
    # Use created_at timestamp, not t_start (which is video-relative)
    cutoff_time = time.time() - (age_days * 86400)
    
    conn = sqlite3.connect(db_path)
    cur = conn.cursor()
    
    # Find old observations by creation date, not video time
    cur.execute(
        "SELECT COUNT(*) FROM observations WHERE created_at < datetime(?, 'unixepoch')",
        (cutoff_time,)
    )
    
    count = cur.fetchone()[0]
    
    if count == 0:
        conn.close()
        logger.info("No old observations to compress")
        return 0
    
    logger.info(f"Found {count} observations older than {age_days} days")
    
    if not dry_run:
        # Mark as archived (keep for now, don't delete)
        cur.execute("""
            UPDATE observations
            SET metadata_json = json_set(
                COALESCE(metadata_json, '{}'),
                '$.archived',
                true
            )
            WHERE created_at < datetime(?, 'unixepoch')
        """, (cutoff_time,))
        
        conn.commit()
    
    conn.close()
    
    logger.info(f"Marked {count} observations as archived")
    return count

