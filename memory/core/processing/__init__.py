"""
3-Tier Memory Processing System.

Tier 1: Real-time (tier1_realtime.py)
  - Fast writes with activity summaries
  - ~2-3s latency per 10s segment
  - Suitable for live streaming

Tier 2: Enrichment (tier2_enrichment.py)
  - Async background processing
  - Entities, evidence, sessions, edges
  - Full memory context

Tier 3: Consolidation (tier3_consolidation.py)
  - Periodic cleanup & optimization
  - Entity deduplication
  - Session merging
  - Pattern detection
"""

# Utils
from .utils import (
    downsample_video,
    slice_video,
    iter_video_frames,
    extract_ocr_from_video,
    FrameOCR,
    embed_texts,
    DEFAULT_EMBEDDING_MODEL,
    create_fixed_segments,
    LiveSegment,
)

# Tiers
from . import tier1_realtime
from . import tier2_enrichment
from . import tier3_consolidation

# Processor (legacy, used by tier2)
from . import processor

__all__ = [
    # Utils
    'downsample_video',
    'slice_video',
    'extract_ocr_from_video',
    'create_fixed_segments',
    'LiveSegment',
    'embed_texts',
    # Tiers
    'tier1_realtime',
    'tier2_enrichment',
    'tier3_consolidation',
]
