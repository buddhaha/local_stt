#!/usr/bin/env python3
"""
Script to pre-download TTS models.
Run this during Docker build or before starting the service.
"""
import sys
import os
from pathlib import Path

# Add parent directory to path
sys.path.insert(0, str(Path(__file__).parent.parent))

from TTS.api import TTS
from src.config import config
from src.utils.logger import get_logger

logger = get_logger(__name__)


def download_models():
    """Download and cache TTS models."""
    try:
        logger.info(f"Downloading model: {config.model_name}")
        logger.info(f"Cache directory: {config.model_cache_dir}")
        
        # Ensure cache directory exists
        config.model_cache_dir.mkdir(parents=True, exist_ok=True)
        
        # Download model
        tts = TTS(
            model_name=config.model_name,
            progress_bar=True,
            gpu=False  # Don't need GPU for downloading
        )
        
        logger.info("Model downloaded successfully")
        logger.info(f"Model files cached in: {config.model_cache_dir}")
        
        return True
        
    except Exception as e:
        logger.error(f"Failed to download model: {e}", exc_info=True)
        return False


if __name__ == "__main__":
    success = download_models()
    sys.exit(0 if success else 1)

