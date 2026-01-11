"""
OCR extraction and formatting utilities.

Responsibilities: know how to turn image frames into text, 
and how to represent per-frame OCR.
"""

import logging
from concurrent.futures import ProcessPoolExecutor
from typing import List, Tuple, Any
from dataclasses import dataclass

from .video import Frame, iter_video_frames

logger = logging.getLogger(__name__)


@dataclass
class FrameOCR:
    """OCR text extracted from a single video frame."""
    time_sec: float
    ocr: str


def _ocr_single_frame(args: Tuple[float, Any]) -> FrameOCR:
    """
    Worker function to run OCR on a single frame.
    
    Args:
        args: Tuple of (time_sec, image array).
    """
    time_sec, image = args
    import pytesseract
    import cv2

    gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
    text = pytesseract.image_to_string(gray)
    text = text.strip()
    return FrameOCR(time_sec=time_sec, ocr=text)


def extract_ocr_from_video(video_path: str, num_workers: int = 1) -> List[FrameOCR]:
    """
    Extract OCR text from each frame of the video.
    
    Args:
        video_path: Path to video file
        num_workers: Number of parallel worker processes to use for OCR.
                     If 1, runs in the current process.
        
    Returns:
        List of FrameOCR objects with timestamps and extracted text
    """
    logger.info(f"Extracting OCR from {video_path} (workers={num_workers})")

    # Single-process path for simplicity and lower overhead.
    if num_workers <= 1:
        import pytesseract
        import cv2

        frame_log: List[FrameOCR] = []
        frame_idx = 0

        for frame in iter_video_frames(video_path):
            gray = cv2.cvtColor(frame.image, cv2.COLOR_BGR2GRAY)
            text = pytesseract.image_to_string(gray)
            text = text.strip()

            frame_log.append(FrameOCR(time_sec=frame.time_sec, ocr=text))
            frame_idx += 1

            if frame_idx % 10 == 0:
                logger.info(f"Processed {frame_idx} frames")

        logger.info(f"OCR extraction complete: {len(frame_log)} frames processed")
        return frame_log

    # Multi-process path using a process pool.
    def _frame_generator():
        for frame in iter_video_frames(video_path):
            yield (frame.time_sec, frame.image)

    with ProcessPoolExecutor(max_workers=num_workers) as executor:
        frame_log = list(executor.map(_ocr_single_frame, _frame_generator(), chunksize=1))

    logger.info(f"OCR extraction complete: {len(frame_log)} frames processed (workers={num_workers})")
    return frame_log


def format_frame_log_for_prompt(frame_log: List[FrameOCR]) -> str:
    """
    Convert the OCR timeline to a text block for LLM prompts.
    
    Args:
        frame_log: List of FrameOCR objects
        
    Returns:
        Formatted text string like "t=1.23: [OCR] ..."
    """
    lines = []
    for f in frame_log:
        if not f.ocr:
            continue
        lines.append(f"t={f.time_sec:.2f}: [OCR] {f.ocr}")
    return "\n".join(lines)
