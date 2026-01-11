"""
Fixed-duration segmentation for live video streaming.

Instead of using Gemini to segment the video, creates fixed 20-second segments.
This is ideal for live streaming scenarios where video comes from the phone in real-time.
"""

import logging
from typing import List
from dataclasses import dataclass

from .ocr import FrameOCR

logger = logging.getLogger(__name__)


@dataclass
class LiveSegment:
    """A fixed-duration segment with OCR."""
    start_time: float
    end_time: float
    ocr: str
    frame_count: int


def create_fixed_segments(
    frame_log: List[FrameOCR],
    segment_duration: float = 20.0
) -> List[LiveSegment]:
    """
    Create fixed-duration segments from OCR timeline.
    
    Args:
        frame_log: List of FrameOCR objects
        segment_duration: Duration of each segment in seconds (default 20s)
        
    Returns:
        List of LiveSegment objects
    """
    if not frame_log:
        return []
    
    total_duration = frame_log[-1].time_sec
    segments = []
    
    current_start = 0.0
    
    while current_start < total_duration:
        current_end = min(current_start + segment_duration, total_duration)
        
        # Collect OCR for this segment
        segment_frames = [
            f for f in frame_log 
            if current_start <= f.time_sec < current_end
        ]
        
        if segment_frames:
            # Deduplicate OCR text
            unique_ocr = []
            seen = set()
            
            for frame in segment_frames:
                if frame.ocr and frame.ocr.strip():
                    # Simple deduplication
                    ocr_normalized = frame.ocr.strip().lower()
                    if ocr_normalized not in seen:
                        unique_ocr.append(frame.ocr.strip())
                        seen.add(ocr_normalized)
            
            ocr_text = '\n'.join(unique_ocr)
            
            segment = LiveSegment(
                start_time=current_start,
                end_time=current_end,
                ocr=ocr_text,
                frame_count=len(segment_frames)
            )
            
            segments.append(segment)
            logger.debug(f"Created segment {current_start:.1f}s-{current_end:.1f}s with {len(segment_frames)} frames")
        
        current_start = current_end
    
    logger.info(f"Created {len(segments)} fixed segments ({segment_duration}s each)")
    return segments

