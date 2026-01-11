"""
Tier 1: Real-time processing.

Fast write path for live streaming:
- Extracts activity summaries quickly
- Creates observations immediately
- Marks for async enrichment

Latency: ~2-3s per 10s segment
"""

import json
import logging
import sqlite3
from typing import List, Dict, Any, Optional

from core import database
from .utils import embeddings, LiveSegment

logger = logging.getLogger(__name__)


FAST_SUMMARY_PROMPT = """
Quickly summarize what's happening in this screen recording segment.

SEGMENT:
Time: {start_time:.1f}s - {end_time:.1f}s ({duration:.1f}s)
OCR: {ocr_text}

Return ONLY a JSON object:
{{
  "observations": [
    {{
      "time_in_segment": {{"start": 0, "end": 5.3}},
      "focus": "WhatsApp – Chat with Mom",
      "descriptive": "User reading messages from Mom about dinner",
      "app": "WhatsApp"
    }},
    {{
      "time_in_segment": {{"start": 5.3, "end": 10}},
      "focus": "WhatsApp – Typing response",
      "descriptive": "User typing a reply message",
      "app": "WhatsApp"
    }}
  ]
}}

Rules:
- Break segment into distinct screen states/activities (1-5 observations)
- Each observation: focus (app + activity), descriptive (what user doing), app name
- Time boundaries within segment (relative timestamps)
- Be concise - just activity description, no entity extraction
- Return valid JSON only

JSON:"""


def _fast_extract_summaries(
    segment: LiveSegment,
    openai_client: Any,
    model: str = "gpt-5-mini"
) -> List[Dict[str, Any]]:
    """
    Fast extraction of activity summaries only (no entities/evidence).
    
    For real-time processing with <2s latency.
    
    Args:
        segment: LiveSegment object
        openai_client: OpenAI client
        model: OpenAI model (gpt-5-mini)
        
    Returns:
        List of observation summaries
    """
    duration = segment.end_time - segment.start_time
    
    prompt = FAST_SUMMARY_PROMPT.format(
        start_time=segment.start_time,
        end_time=segment.end_time,
        duration=duration,
        ocr_text=segment.ocr[:1500]
    )
    
    try:
        response = openai_client.chat.completions.create(
            model=model,
            messages=[{"role": "user", "content": prompt}],
            response_format={"type": "json_object"}
        )
        
        result = json.loads(response.choices[0].message.content)
        observations = result.get('observations', [])
        
        logger.debug(f"Fast extracted {len(observations)} observation summaries")
        return observations
        
    except Exception as e:
        logger.error(f"Fast extraction failed: {e}")
        # Fallback: one observation with basic info
        return [{
            'time_in_segment': {'start': 0, 'end': duration},
            'focus': 'Activity',
            'descriptive': '',
            'app': None
        }]


def process_segments_fast(
    db_path: str,
    segments: List[LiveSegment],
    video_path: str,
    clip_paths: Optional[List[str]],
    openai_client: Any,
    embedding_model: str = "text-embedding-3-small"
) -> Dict[str, Any]:
    """
    Fast processing for real-time: creates observations with summaries immediately.
    
    For each segment:
    1. Fast OpenAI call → get activity descriptions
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
            observations_list = _fast_extract_summaries(segment, openai_client)
            
            for obs_idx, obs_data in enumerate(observations_list):
                # Calculate timestamps (video-relative for timeline)
                time_in_seg = obs_data.get('time_in_segment', {})
                obs_start = segment.start_time + time_in_seg.get('start', 0)
                obs_end = segment.start_time + time_in_seg.get('end', segment.end_time - segment.start_time)
                
                focus = obs_data.get('focus', f'Activity {obs_idx+1}')
                descriptive = obs_data.get('descriptive', '')
                app = obs_data.get('app', None)
                
                mini_summary = f"{focus}. {descriptive}" if descriptive else focus
                text_for_embedding = f"{focus}\n{descriptive}\n{segment.ocr}"
                embedding_vec = embeddings.embed_texts([text_for_embedding], model=embedding_model)[0]
                
                # Create observation (mark as unprocessed)
                obs_id = database.insert_observation(
                    db_path,
                    t_start=obs_start,
                    t_end=obs_end,
                    ocr_text=segment.ocr,
                    mini_summary=mini_summary,
                    app_context=app,
                    blob_ids=[blob_id],
                    embedding=embedding_vec,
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


