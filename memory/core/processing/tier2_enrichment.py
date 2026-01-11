"""
Contextual extraction with memory awareness.

Single LLM call per segment that:
1. Sees previous observations for context
2. Decides whether to create new entities or use existing
3. Manages sessions (continue, close, start new)
4. Extracts all structured data at once
"""

import json
import logging
import time
from typing import List, Dict, Any, Optional
import sqlite3

logger = logging.getLogger(__name__)


CONTEXTUAL_EXTRACTION_PROMPT = """
Tier 2: Async enrichment.

Background processing that adds:
- Entities (with deduplication)
- Evidence (messages, URLs, documents)
- Sessions (with continuity management)  
- Topics
- Commitments
- Edges/relationships

Uses full memory context for intelligent decisions.
"""

# First part: Contextual Extractor
"""
Contextual extraction with memory awareness.

Single LLM call per segment that:
1. Sees previous observations for context
2. Decides whether to create new entities or use existing
3. Manages sessions (continue, close, start new)
4. Extracts all structured data at once
"""

import json
import logging
import time
import sqlite3
from typing import List, Dict, Any, Optional
from openai import OpenAI

from core import database
from .utils import embeddings


logger = logging.getLogger(__name__)


# ============================================================================
# CONTEXTUAL EXTRACTION
# ============================================================================

CONTEXTUAL_EXTRACTION_PROMPT = """
You are analyzing a screen recording segment with context from previous observations.

CURRENT SEGMENT:
Time: {start_time:.1f}s - {end_time:.1f}s
Duration: {duration:.1f}s
# OCR Text: {ocr_text}

PREVIOUS CONTEXT (last {context_count} observations):
{previous_context}

EXISTING ENTITIES IN MEMORY:
{existing_entities}

Your task: Analyze this segment and break it into distinct observations (activities).

IMPORTANT:
- One segment can contain MULTIPLE observations (e.g., scrolled chat list, then opened specific chat)
- Each observation = a distinct activity or screen state
- Use previous context to understand session continuity
- Check existing entities to avoid duplicates

Return ONLY a JSON object with this structure:
{{
  "observations": [
    {{
      "time_in_segment": {{
        "start": 0.0,
        "end": 3.5
      }},
      "activity": {{
        "focus": "WhatsApp – Chat List",
        "descriptive": "User scrolling through WhatsApp chats",
        "app": "WhatsApp"
      }},
      "activity_type": "passive"
    }},
    {{
      "time_in_segment": {{
        "start": 3.5,
        "end": 10.0
      }},
      "activity": {{
        "focus": "WhatsApp – Chat with Mom",
        "descriptive": "User opened chat with Mom and reading messages",
        "app": "WhatsApp"
      }},
      "session_action": "new",
      "entities": [
        {{
          "name": "Mom",
          "type": "person",
          "action": "use_existing|create_new"
        }}
      ],
      "evidence": [
        {{
          "type": "message",
          "content": "Hey Mom, dinner at 7pm?",
          "metadata": {{"sender": "You", "recipient": "Mom"}}
        }}
      ],
      "commitments": [
        {{
          "title": "Dinner with Mom at 7pm",
          "due_time": "7pm today",
          "entities_involved": ["Mom"]
        }}
      ],
      "topics": ["Family"],
      "activity_type": "active"
    }}
  ],
  "session_continuity": {{
    "previous_session_continues": true|false,
    "current_session_title": "WhatsApp with Mom"
  }}
}}

RULES:

Multiple Observations Per Segment:
- Look for distinct activities within the segment
- Example: First 3s = scrolling chat list (passive), then 7s = opened specific chat (active)
- Each observation gets its own time_in_segment (relative to segment start)
- Can have 1-5 observations per segment depending on what happened

Activity Description:
- focus: Short description of app/activity (e.g., "WhatsApp – Chat with Mom")
- descriptive: What user is doing
- app: Primary app being used

Session Management (IMPORTANT - set for ACTIVE observations):
- "new": Start a new session (e.g., opened chat with Mom)
- "continue": Continue existing session (e.g., still chatting with Mom)
- "close": End current session (e.g., left chat to home screen)
- For ACTIVE observations, ALWAYS set session_action (don't leave it null)

Entity Management:
- Types: person, company, app, place, phone
- Phone numbers: ALWAYS extract as type "phone" (e.g., "+972 52-636-7766")
- Contact names: Extract visible names (e.g., "DANA ANN" from chat header)
- Chat participants: If chatting with someone, extract their name/number
- Check existing_entities list first
- If exists, use "use_existing" with existing_id
- For new entities, use "create_new"

Evidence Types:
- message: Chat messages with sender/recipient
- url: Web links
- document: Files, PDFs, invoices
- call: Phone/video calls
- meeting: Scheduled meetings (e.g., "Isla coffe? 6pm")
- commitment: Future tasks/promises (e.g., "speak to Omer tomorrow")

For meetings/commitments:
- Meetings: When people agree to meet (e.g., "Isla coffe? 6pm" = meeting at Isla cafe at 6pm)
- Extract time, place, people involved
- Include due_time in metadata
- Commitments: Future tasks mentioned (e.g., "speak to Omer tomorrow")
- Note entities involved in both

Evidence Rules:
- Extract clear, readable content only
- For meetings: extract time, place, people
- For commitments: extract what, when, who
- Max 5 pieces per segment

Commitments:
- Extract future tasks, promises, plans
- Include temporal reference (tomorrow, next week, 6pm)
- Note who is involved
- Create from messages like "remind me to X" or "I'll do Y tomorrow"

Activity Type:
- "active": Doing something specific (chatting, reading, writing)
- "passive": Browsing (chat list, scrolling, navigating)

Topics:
- Specific topics only (not "Messaging")
- 0-2 topics max
- Empty if just browsing

Return valid JSON only, no markdown.

JSON:"""


def extract_with_context(
    segment: Any,  # LiveSegment object
    db_path: str,
    openai_client: OpenAI,
    context_window: int = 3,
    model: str = "gpt-5-mini"
) -> Dict[str, Any]:
    """
    Extract all structured data from a segment with context awareness.
    
    Args:
        segment: Current segment being processed
        db_path: Database path for context lookup
        genai_client: Gemini client
        context_window: Number of previous observations to include
        model: Gemini model name
        
    Returns:
        Complete extraction results with session/entity/evidence/topic decisions
    """
    # Get previous observations for context
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    cur = conn.cursor()
    
    cur.execute(
        """
        SELECT observation_id, t_start, mini_summary, app_context
        FROM observations
        ORDER BY t_start DESC
        LIMIT ?
        """,
        (context_window,)
    )
    
    previous_obs = [dict(row) for row in cur.fetchall()]
    previous_obs.reverse()  # Chronological order
    
    # Get existing entities
    cur.execute("SELECT DISTINCT title, type FROM nodes WHERE type = 'entity'")
    existing_entities = [{'name': row[0], 'type': row[1]} for row in cur.fetchall()]
    
    conn.close()
    
    # Format previous context
    if previous_obs:
        context_str = "\n".join([
            f"- {obs['t_start']:.1f}s: {obs['mini_summary']} (app: {obs['app_context']})"
            for obs in previous_obs
        ])
    else:
        context_str = "(No previous observations)"
    
    # Format existing entities
    if existing_entities:
        entities_str = ", ".join([f"{e['name']} ({e['type']})" for e in existing_entities[:20]])
    else:
        entities_str = "(No entities yet)"
    
    # Build prompt
    duration = segment.end_time - segment.start_time
    prompt = CONTEXTUAL_EXTRACTION_PROMPT.format(
        start_time=segment.start_time,
        end_time=segment.end_time,
        duration=duration,
        ocr_text=segment.ocr[:2000],  # More OCR for better understanding
        context_count=len(previous_obs),
        previous_context=context_str,
        existing_entities=entities_str
    )
    
    # Call OpenAI with retry
    for attempt in range(2):
        try:
            response = openai_client.chat.completions.create(
                model=model,
                messages=[
                    {"role": "user", "content": prompt}
                ],
                response_format={"type": "json_object"}
            )
            
            result = json.loads(response.choices[0].message.content)
            
            # Validate structure - now returns multiple observations
            observations = result.get('observations', [])
            session_continuity = result.get('session_continuity', {})
            
            validated = {
                'observations': observations,
                'session_continuity': session_continuity
            }
            
            logger.debug(f"Extracted {len(observations)} observations from segment")
            
            # Print detailed extraction for debugging
            print(f"\n{'='*80}")
            print(f"GEMINI EXTRACTION RESPONSE:")
            print(f"{'='*80}")
            print(json.dumps(validated, indent=2))
            print(f"{'='*80}\n")
            
            return validated
            
        except json.JSONDecodeError as e:
            logger.warning(f"JSON parse error (attempt {attempt + 1}): {e}")
            if attempt == 1:
                return _empty_extraction()
        except Exception as e:
            logger.error(f"Extraction failed (attempt {attempt + 1}): {e}")
            if attempt == 1:
                return _empty_extraction()
        
        time.sleep(1)
    
    return _empty_extraction()


def _empty_extraction() -> Dict[str, Any]:
    """Return empty extraction result."""
    return {
        'activity': {},
        'session_action': 'new',
        'session_info': {},
        'entities': [],
        'evidence': [],
        'commitments': [],
        'topics': [],
        'activity_type': 'passive'
    }

"""
Async enrichment for observations.

Runs in background to add entities, evidence, sessions to observations
that were quickly written during real-time processing.
"""

import logging
import sqlite3
from typing import List, Dict, Any, Optional

from core import database
from .utils import embeddings as openai_embeddings

logger = logging.getLogger(__name__)


def enrich_unprocessed_observations(
    db_path: str,
    openai_client: OpenAI,
    batch_size: int = 10,
    embedding_model: str = "text-embedding-3-small"
) -> Dict[str, Any]:
    """
    Enrich observations that don't have graph data yet.
    
    Finds observations with processed=False, then:
    1. Retrieves relevant memory context (vector search)
    2. Calls Gemini with FULL context
    3. Creates entities, evidence, sessions
    
    Args:
        db_path: Database path
        genai_client: Gemini client
        batch_size: Max observations to process at once
        embedding_model: Embedding model
        
    Returns:
        Statistics about enrichment
    """
    # Get unprocessed observations
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    cur = conn.cursor()
    
    cur.execute("""
        SELECT * FROM observations 
        WHERE metadata_json IS NULL 
           OR metadata_json LIKE '%"processed": false%'
           OR metadata_json NOT LIKE '%processed%'
        ORDER BY t_start
        LIMIT ?
    """, (batch_size,))
    
    unprocessed = [dict(row) for row in cur.fetchall()]
    conn.close()
    
    if not unprocessed:
        logger.info("No unprocessed observations to enrich")
        return {'enriched': 0}
    
    logger.info(f"Enriching {len(unprocessed)} observations...")
    
    stats = {
        'enriched': 0,
        'entities': 0,
        'evidence': 0,
        'sessions': 0,
        'edges': 0
    }
    
    # For each observation, do full contextual extraction
    for obs in unprocessed:
        try:
            # Get relevant memory context (vector search on similar observations)
            relevant_context = _get_relevant_memory_context(db_path, obs, embedding_model)
            
            # Create a "fake" segment for extraction
            from .utils import LiveSegment
            segment = LiveSegment(
                start_time=obs['t_start'],
                end_time=obs['t_end'],
                ocr=obs['ocr_text'] or '',
                frame_count=1
            )
            
            # Full contextual extraction with memory
            extraction = extract_with_context(
                segment, db_path, openai_client, context_window=5
            )
            
            # Get first observation (should match)
            obs_data = extraction.get('observations', [{}])[0]
            
            # Process entities, evidence, etc. (import functions from processor)
            from . import processor
            
            entity_nodes = processor._process_entities(db_path, obs_data.get('entities', []), obs['observation_id'], embedding_model)
            stats['entities'] += len(entity_nodes)
            
            evidence_ids = processor._process_evidence(db_path, obs_data.get('evidence', []), obs['observation_id'])
            stats['evidence'] += len(evidence_ids)
            
            commitment_nodes = processor._process_commitments(db_path, obs_data.get('commitments', []), obs['observation_id'], entity_nodes, embedding_model)
            
            topic_nodes = processor._process_topics(db_path, obs_data.get('topics', []), obs['observation_id'], embedding_model)
            
            # Session management
            session_result = processor._manage_session(
                db_path, obs_data, obs['observation_id'], entity_nodes, topic_nodes
            )
            
            if session_result['created_new']:
                stats['sessions'] = stats.get('sessions', 0) + 1
            stats['edges'] = stats.get('edges', 0) + session_result['edges_created']
            
            # Mark as processed
            conn = sqlite3.connect(db_path)
            cur = conn.cursor()
            cur.execute(
                "UPDATE observations SET metadata_json = ? WHERE observation_id = ?",
                ('{"processed": true}', obs['observation_id'])
            )
            conn.commit()
            conn.close()
            
            stats['enriched'] += 1
            
        except Exception as e:
            logger.error(f"Failed to enrich observation {obs['observation_id']}: {e}")
    
    logger.info(f"Enrichment complete: {stats}")
    return stats


def _get_relevant_memory_context(
    db_path: str,
    observation: Dict[str, Any],
    embedding_model: str,
    top_k: int = 5
) -> str:
    """
    Get relevant past memory for context.
    
    Uses vector search to find similar past observations,
    then includes their entities and relationships.
    """
    # TODO: Implement vector search for similar observations
    # For now, just get recent entities
    
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    cur = conn.cursor()
    
    # Get recent entities
    cur.execute("""
        SELECT DISTINCT n.title, n.type, n.data_json
        FROM nodes n
        WHERE n.type IN ('entity', 'topic')
        ORDER BY n.created_at DESC
        LIMIT ?
    """, (20,))
    
    entities = [dict(row) for row in cur.fetchall()]
    conn.close()
    
    if entities:
        context = "Recent entities: " + ", ".join([f"{e['title']} ({e['type']})" for e in entities[:10]])
    else:
        context = "No entities yet"
    
    return context

