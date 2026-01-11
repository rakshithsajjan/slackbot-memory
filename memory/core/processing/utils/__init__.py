"""
Processing utilities.
"""

from .video import downsample_video, slice_video, iter_video_frames
from .ocr import extract_ocr_from_video, FrameOCR
from .embeddings import embed_texts, DEFAULT_EMBEDDING_MODEL
from .segmenter import create_fixed_segments, LiveSegment

__all__ = [
    'downsample_video',
    'slice_video',
    'iter_video_frames',
    'extract_ocr_from_video',
    'FrameOCR',
    'embed_texts',
    'DEFAULT_EMBEDDING_MODEL',
    'create_fixed_segments',
    'LiveSegment',
]

