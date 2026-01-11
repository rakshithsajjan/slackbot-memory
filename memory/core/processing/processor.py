"""
Smart processing with contextual extraction.

Uses a single LLM call per segment that includes context from previous
observations and makes intelligent decisions about sessions, entities, and updates.
"""

import logging
import sqlite3
from typing import List, Dict, Any, Optional

from core import database
from .utils import embeddings as openai_embeddings
from .utils import LiveSegment

logger = logging.getLogger(__name__)

DEFAULT_EMBEDDING_MODEL = "text-embedding-3-small"


# Track active session
_active_session = None


def process_segments_fast(
    db_path: str,
    segments: List[LiveSegment],
    video_path: str,
    clip_paths: Optional[List[str]],
    openai_client: Any,
    embedding_model: str = DEFAULT_EMBEDDING_MODEL
) -> Dict[str, Any]:
    """
    Fast processing for real-time: creates observations with summaries immediately.
    
    For each segment:
    1. Fast Gemini call → get activity descriptions
    2. Create observations immediately
    3. Mark as unprocessed (for later enrichment)
    
    Latency: ~2-3s per segment (suitable for live streaming)
    
    Args:
        db_path: Database path
        segments: List of segments
        video_path: Source video path
        clip_paths: Video clips
        openai_client: OpenAI client
        embedding_model: Embedding model
        
    Returns:
        Summary statistics
    """
    # Import tier1 functions
    from . import tier1_realtime
    
    stats = {'observations': 0}
    
    logger.info(f"Fast processing {len(segments)} segments (summaries only)")
    
    for i, segment in enumerate(segments):
        clip_path = clip_paths[i] if clip_paths and i < len(clip_paths) else None
        
        try:
            # Create blob
            blob_id = database.insert_blob(
                db_path, uri=video_path, blob_type='video',
                metadata={'clip_path': clip_path}
            )
            
            # Fast extraction (just summaries)
            observations_list = tier1_realtime._fast_extract_summaries(segment, openai_client)
            
            for obs_idx, obs_data in enumerate(observations_list):
                # Calculate timestamps
                time_in_seg = obs_data.get('time_in_segment', {})
                obs_start = segment.start_time + time_in_seg.get('start', 0)
                obs_end = segment.start_time + time_in_seg.get('end', segment.end_time - segment.start_time)
                
                focus = obs_data.get('focus', f'Activity {obs_idx+1}')
                descriptive = obs_data.get('descriptive', '')
                app = obs_data.get('app', None)
                
                mini_summary = f"{focus}. {descriptive}" if descriptive else focus
                text_for_embedding = f"{focus}\n{descriptive}\n{segment.ocr}"
                embedding = openai_embeddings.embed_texts([text_for_embedding], model=embedding_model)[0]
                
                # Create observation (mark as unprocessed)
                obs_id = database.insert_observation(
                    db_path,
                    t_start=obs_start,
                    t_end=obs_end,
                    ocr_text=segment.ocr,
                    mini_summary=mini_summary,
                    app_context=app,
                    blob_ids=[blob_id],
                    embedding=embedding,
                    embedding_model=embedding_model,
                    metadata={'processed': False}  # Mark for async enrichment
                )
                
                stats['observations'] += 1
                print(f"  ✅ {focus} ({obs_start:.1f}s-{obs_end:.1f}s)")
            
            logger.info(f"Processed segment {i+1}/{len(segments)}")
            
        except Exception as e:
            logger.error(f"Error in segment {i}: {e}")
    
    logger.info(f"Fast processing complete: {stats['observations']} observations")
    return stats


def process_segments_with_context(
    db_path: str,
    segments: List[LiveSegment],
    video_path: str,
    clip_paths: Optional[List[str]],
    openai_client: Any,
    embedding_model: str = DEFAULT_EMBEDDING_MODEL
) -> Dict[str, Any]:
    """
    Full processing with contextual awareness and graph building.
    
    For each segment:
    1. Create observation with summary
    2. ONE LLM call with full context → extracts everything
    3. Apply extraction decisions (create/update/close)
    
    Use this for batch processing. For live streaming, use process_segments_fast() + background enrichment.
    
    Args:
        db_path: Database path
        segments: List of segments
        video_path: Source video path
        clip_paths: Video clips
        openai_client: OpenAI client
        embedding_model: Embedding model
        
    Returns:
        Summary statistics
    """
    global _active_session
    _active_session = None
    
    stats = {
        'observations': 0,
        'evidence': 0,
        'entities': 0,
        'topics': 0,
        'sessions': 0,
        'edges': 0
    }
    
    logger.info(f"Smart processing {len(segments)} segments with context")
    
    for i, segment in enumerate(segments):
        clip_path = clip_paths[i] if clip_paths and i < len(clip_paths) else None
        
        # Print segment details
        print(f"\n{'='*80}")
        print(f"SEGMENT {i+1}/{len(segments)}")
        print(f"{'='*80}")
        print(f"Time: {segment.start_time:.1f}s - {segment.end_time:.1f}s")
        
        try:
            # Create blob reference
            blob_id = database.insert_blob(
                db_path, uri=video_path, blob_type='video',
                metadata={'clip_path': clip_path}
            )
            
            # Contextual extraction (ONE call returns multiple observations)
            print(f"\nCalling Gemini for contextual extraction...")
            from . import tier2_enrichment
            extraction = tier2_enrichment.extract_with_context(
                segment, db_path, openai_client, context_window=3
            )
            
            # Process each observation from this segment
            observations_list = extraction.get('observations', [])
            
            if not observations_list:
                logger.warning(f"No observations returned for segment {i}")
                continue
            
            print(f"\n📝 Gemini identified {len(observations_list)} observations in this segment\n")
            
            for obs_idx, obs_data in enumerate(observations_list):
                # Calculate actual timestamps
                time_in_seg = obs_data.get('time_in_segment', {})
                obs_start = segment.start_time + time_in_seg.get('start', 0)
                obs_end = segment.start_time + time_in_seg.get('end', segment.end_time - segment.start_time)
                
                # Get activity details
                activity = obs_data.get('activity', {})
                focus = activity.get('focus', f'Activity {obs_idx+1}')
                descriptive = activity.get('descriptive', '')
                app_context = activity.get('app', None)
                
                mini_summary = f"{focus}. {descriptive}" if descriptive else focus
                text_for_embedding = f"{focus}\n{descriptive}\n{segment.ocr}"
                embedding = openai_embeddings.embed_texts([text_for_embedding], model=embedding_model)[0]
                
                # Create observation
                obs_id = database.insert_observation(
                    db_path,
                    t_start=obs_start,
                    t_end=obs_end,
                    ocr_text=segment.ocr,  # Full segment OCR
                    mini_summary=mini_summary,
                    app_context=app_context,
                    blob_ids=[blob_id],
                    embedding=embedding,
                    embedding_model=embedding_model
                )
                stats['observations'] += 1
                
                print(f"  Observation {obs_idx+1}: {focus} ({obs_start:.1f}s-{obs_end:.1f}s)")
                
                # Skip if passive
                if obs_data.get('activity_type') == 'passive':
                    print(f"    → Passive, skipping graph\n")
                    continue
                
                print(f"    → Active, creating graph...")
                
                # Process entities, evidence, topics, commitments
                entity_nodes = _process_entities(db_path, obs_data.get('entities', []), obs_id, embedding_model)
                stats['entities'] += len(entity_nodes)
                
                evidence_ids = _process_evidence(db_path, obs_data.get('evidence', []), obs_id)
                stats['evidence'] += len(evidence_ids)
                
                commitment_nodes = _process_commitments(db_path, obs_data.get('commitments', []), obs_id, entity_nodes, embedding_model)
                if commitment_nodes:
                    stats['topics'] += len(commitment_nodes)
                
                topic_nodes = _process_topics(db_path, obs_data.get('topics', []), obs_id, embedding_model)
                stats['topics'] += len(topic_nodes)
                
                # Session management (pass the observation data which has session_action)
                session_result = _manage_session(
                    db_path, obs_data, obs_id, entity_nodes, topic_nodes
                )
                
                logger.debug(f"Session result: {session_result}")
                
                if session_result['created_new']:
                    stats['sessions'] += 1
                elif session_result['session_id']:
                    pass  # Continued session
                
                stats['edges'] += session_result['edges_created']
                
                print(f"    → Entities: {len(entity_nodes)}, Evidence: {len(evidence_ids)}, "
                      f"Topics: {len(topic_nodes)}, Edges: {session_result['edges_created']}\n")
            
            if (i + 1) % 5 == 0:
                logger.info(f"Processed {i + 1}/{len(segments)} segments")
        
        except Exception as e:
            logger.error(f"Error processing segment {i} at {segment.start_time:.1f}s: {e}")
    
    logger.info(f"Smart processing complete: {stats}")
    return stats


def _process_entities(
    db_path: str,
    entities: List[Dict[str, Any]],
    obs_id: int,
    embedding_model: str
) -> List[int]:
    """Process entity extraction decisions."""
    entity_ids = []
    
    for entity in entities:
        if entity.get('action') == 'use_existing':
            # Find existing entity
            existing_id = database.find_entity_by_alias(db_path, entity['name'])
            if existing_id:
                entity_ids.append(existing_id)
                database.link_node_to_observation(db_path, existing_id, obs_id)
        else:
            # Create new entity
            embedding = openai_embeddings.embed_texts([entity['name']], model=embedding_model)[0]
            entity_id = database.insert_node(
                db_path,
                node_type='entity',
                title=entity['name'],
                data={'entity_type': entity['type']},
                embedding=embedding,
                embedding_model=embedding_model
            )
            
            # Create alias
            database.insert_alias(
                db_path,
                entity_node_id=entity_id,
                alias_text=entity['name'],
                alias_type=entity['type'],
                first_seen_at=obs_id  # Using obs_id as proxy for time
            )
            
            entity_ids.append(entity_id)
            database.link_node_to_observation(db_path, entity_id, obs_id)
    
    return entity_ids


def _process_evidence(
    db_path: str,
    evidence_list: List[Dict[str, Any]],
    obs_id: int
) -> List[int]:
    """Process evidence extraction."""
    evidence_ids = []
    
    for ev in evidence_list:
        evidence_id = database.insert_evidence_object(
            db_path,
            evidence_type=ev['type'],
            t=0,  # Will be set from observation
            content_text=ev['content'],
            content_json=ev.get('metadata', {}),
            source_observation_id=obs_id
        )
        evidence_ids.append(evidence_id)
    
    return evidence_ids


def _process_topics(
    db_path: str,
    topics: List[str],
    obs_id: int,
    embedding_model: str
) -> List[int]:
    """Process topic extraction."""
    topic_ids = []
    
    for topic_name in topics:
        # Check if topic exists
        existing_topics = database.get_nodes(db_path, node_type='topic', title_query=topic_name, limit=1)
        
        if existing_topics:
            topic_id = existing_topics[0]['node_id']
        else:
            embedding = openai_embeddings.embed_texts([topic_name], model=embedding_model)[0]
            topic_id = database.insert_node(
                db_path,
                node_type='topic',
                title=topic_name,
                embedding=embedding,
                embedding_model=embedding_model
            )
        
        topic_ids.append(topic_id)
        database.link_node_to_observation(db_path, topic_id, obs_id)
    
    return topic_ids


def _process_commitments(
    db_path: str,
    commitments: List[Dict[str, Any]],
    obs_id: int,
    entity_ids: List[int],
    embedding_model: str
) -> List[int]:
    """
    Process commitment extraction and create commitment nodes.
    
    Commitments are future tasks/promises extracted from messages.
    """
    import time
    
    commitment_ids = []
    
    for commitment in commitments:
        title = commitment.get('title', '')
        due_time_str = commitment.get('due_time', '')
        
        # Parse due_time (simplified - could be enhanced)
        due_at = None
        current_time = time.time()
        
        if due_time_str and 'tomorrow' in due_time_str.lower():
            due_at = current_time + 86400  # +1 day
        elif due_time_str and 'today' in due_time_str.lower():
            due_at = current_time
        elif due_time_str and 'week' in due_time_str.lower():
            due_at = current_time + (86400 * 7)  # +1 week
        
        # Create commitment node
        embedding = openai_embeddings.embed_texts([title], model=embedding_model)[0]
        commitment_id = database.insert_node(
            db_path,
            node_type='commitment',
            title=title,
            due_at=due_at,
            data={
                'due_time_description': due_time_str,
                'entities_involved': commitment.get('entities_involved', []),
                'observation_id': obs_id
            },
            embedding=embedding,
            embedding_model=embedding_model
        )
        
        commitment_ids.append(commitment_id)
        
        # Link to observation
        database.link_node_to_observation(db_path, commitment_id, obs_id)
        
        # Link to entities involved
        for entity_id in entity_ids:
            try:
                database.insert_edge(
                    db_path,
                    from_node_id=commitment_id,
                    to_node_id=entity_id,
                    edge_type='INVOLVES'
                )
            except:
                pass
    
    return commitment_ids


def _manage_session(
    db_path: str,
    extraction: Dict[str, Any],
    obs_id: int,
    entity_ids: List[int],
    topic_ids: List[int]
) -> Dict[str, Any]:
    """
    Manage session based on LLM's decision.
    
    Returns:
        {'created_new': bool, 'edges_created': int, 'session_id': int}
    """
    global _active_session
    
    result = {'created_new': False, 'edges_created': 0, 'session_id': None}
    
    # Get session info from observation data
    session_action = extraction.get('session_action')
    
    # If no session_action, don't create session (passive activity)
    if not session_action:
        return result
    
    session_info = extraction.get('session_info', {})
    
    if session_action == 'close' and _active_session:
        # Close current session
        logger.debug(f"Closing session {_active_session}")
        _active_session = None
        return result
    
    if session_action == 'continue' and _active_session:
        # Add to existing session
        logger.debug(f"Continuing session {_active_session}")
        result['session_id'] = _active_session
        
        # Link new entities/topics to existing session
        for entity_id in entity_ids:
            try:
                database.insert_edge(
                    db_path,
                    from_node_id=_active_session,
                    to_node_id=entity_id,
                    edge_type='INVOLVES'
                )
                result['edges_created'] += 1
            except:
                pass  # Edge might already exist
        
        for topic_id in topic_ids:
            try:
                database.insert_edge(
                    db_path,
                    from_node_id=_active_session,
                    to_node_id=topic_id,
                    edge_type='ABOUT'
                )
                result['edges_created'] += 1
            except:
                pass
        
        return result
    
    # Create new session (even if no entities yet - app-level session)
    if session_action in ['new', 'continue']:
        title = session_info.get('title', 'Activity')
        
        # Get observation time
        conn = sqlite3.connect(db_path)
        conn.row_factory = sqlite3.Row
        cur = conn.cursor()
        cur.execute("SELECT t_start, t_end FROM observations WHERE observation_id = ?", (obs_id,))
        obs = dict(cur.fetchone())
        conn.close()
        
        session_id = database.insert_node(
            db_path,
            node_type='session',
            title=title,
            t_start=obs['t_start'],
            t_end=obs['t_end'],
            data={
                'app': session_info.get('app'),
                'observation_ids': [obs_id]
            }
        )
        
        _active_session = session_id
        result['created_new'] = True
        result['session_id'] = session_id
        
        # Link entities and topics
        for entity_id in entity_ids:
            try:
                database.insert_edge(
                    db_path,
                    from_node_id=session_id,
                    to_node_id=entity_id,
                    edge_type='INVOLVES'
                )
                result['edges_created'] += 1
            except Exception as e:
                logger.warning(f"Failed to create edge session->entity: {e}")
        
        for topic_id in topic_ids:
            try:
                database.insert_edge(
                    db_path,
                    from_node_id=session_id,
                    to_node_id=topic_id,
                    edge_type='ABOUT'
                )
                result['edges_created'] += 1
            except Exception as e:
                logger.warning(f"Failed to create edge session->topic: {e}")
        
        logger.debug(f"Created new session {session_id}: {title}")
    
    return result

