"""Read-only Python client for the LoopDose AI capability pricing index."""

from .client import LoopDose, LoopDoseError, DEFAULT_BASE_URL

__all__ = ["LoopDose", "LoopDoseError", "DEFAULT_BASE_URL"]
__version__ = "0.1.0"
