"""Resume Atlas: compare static captures from two Nextflow runs."""
from .capture import CaptureError
from .engine import compare, share_report

__version__ = "1.0.0"
__all__ = ["CaptureError", "compare", "share_report", "__version__"]
