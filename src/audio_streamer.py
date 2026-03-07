"""
Audio streaming manager for TTS service.
Handles audio chunking and streaming logic.
"""
import asyncio
import numpy as np
from typing import AsyncGenerator, Optional, List
from collections import deque
import time

from src.config import config
from src.utils.logger import get_logger
from src.utils.audio_utils import chunk_audio, encode_audio_base64
from src.tts_engine import engine

logger = get_logger(__name__)


class AudioStreamer:
    """
    Manages audio streaming with buffering and chunking.
    """
    
    def __init__(
        self,
        chunk_size: Optional[int] = None,
        buffer_size: Optional[int] = None
    ):
        """
        Initialize audio streamer.
        
        Args:
            chunk_size: Size of audio chunks in samples
            buffer_size: Number of chunks to buffer
        """
        self.chunk_size = chunk_size or config.chunk_size_samples
        self.buffer_size = buffer_size or config.buffer_size
        self.sample_rate = config.sample_rate
        
        self.buffer: deque = deque(maxlen=self.buffer_size)
        self.is_streaming = False
        
        logger.debug(
            f"AudioStreamer initialized: chunk_size={self.chunk_size}, "
            f"buffer_size={self.buffer_size}"
        )
    
    async def stream_audio(
        self,
        audio: np.ndarray,
        chunk_index_start: int = 0
    ) -> AsyncGenerator[dict, None]:
        """
        Stream audio as chunks.
        
        Args:
            audio: Audio data as numpy array
            chunk_index_start: Starting chunk index
        
        Yields:
            Dictionary with audio chunk data
        """
        try:
            self.is_streaming = True
            
            # Split audio into chunks
            chunks = chunk_audio(audio, self.chunk_size)
            
            logger.debug(f"Streaming {len(chunks)} audio chunks")
            
            for idx, chunk in enumerate(chunks):
                # Encode chunk to base64
                chunk_b64 = encode_audio_base64(chunk, self.sample_rate)
                
                # Create chunk message
                chunk_data = {
                    "type": "audio",
                    "data": chunk_b64,
                    "sample_rate": self.sample_rate,
                    "chunk_index": chunk_index_start + idx,
                    "timestamp": time.time()
                }
                
                yield chunk_data
                
                # Small delay to simulate real-time streaming
                await asyncio.sleep(0.001)
            
            self.is_streaming = False
            
        except Exception as e:
            logger.error(f"Error streaming audio: {e}", exc_info=True)
            self.is_streaming = False
            raise
    
    async def stream_text_to_audio(
        self,
        text: str,
        voice_id: str = "default",
        language: str = "en",
        mode: str = "sentence"
    ) -> AsyncGenerator[dict, None]:
        """
        Synthesize text and stream audio chunks.
        
        Args:
            text: Text to synthesize
            voice_id: Voice identifier
            language: Language code
            mode: Streaming mode (sentence or word)
        
        Yields:
            Dictionary with audio chunk data or status updates
        """
        try:
            # Send processing status
            yield {
                "type": "status",
                "status": "processing",
                "message": f"Generating audio for text (mode: {mode})",
                "progress": 0.0
            }
            
            if mode == "sentence":
                # Process entire text at once
                async for chunk in self._stream_sentence_mode(text, voice_id, language):
                    yield chunk
            
            elif mode == "word":
                # Process word by word
                async for chunk in self._stream_word_mode(text, voice_id, language):
                    yield chunk
            
            else:
                raise ValueError(f"Invalid streaming mode: {mode}")
            
            # Send completion status
            yield {
                "type": "status",
                "status": "completed",
                "message": "Audio generation completed",
                "progress": 1.0
            }
            
        except Exception as e:
            logger.error(f"Error in text-to-audio streaming: {e}", exc_info=True)
            yield {
                "type": "error",
                "code": "SYNTHESIS_ERROR",
                "message": str(e)
            }
    
    async def _stream_sentence_mode(
        self,
        text: str,
        voice_id: str,
        language: str
    ) -> AsyncGenerator[dict, None]:
        """
        Stream audio in sentence mode (process entire text at once).
        
        Args:
            text: Text to synthesize
            voice_id: Voice identifier
            language: Language code
        
        Yields:
            Audio chunk dictionaries
        """
        try:
            # Synthesize entire text
            audio = await asyncio.to_thread(
                engine.synthesize_text,
                text=text,
                voice_id=voice_id,
                language=language
            )
            
            # Stream audio chunks
            async for chunk in self.stream_audio(audio):
                yield chunk
                
        except Exception as e:
            logger.error(f"Error in sentence mode streaming: {e}", exc_info=True)
            raise
    
    async def _stream_word_mode(
        self,
        text: str,
        voice_id: str,
        language: str
    ) -> AsyncGenerator[dict, None]:
        """
        Stream audio in word mode (process word by word).
        
        Args:
            text: Text to synthesize
            voice_id: Voice identifier
            language: Language code
        
        Yields:
            Audio chunk dictionaries
        """
        try:
            # Split text into words
            words = text.split()
            total_words = len(words)
            
            chunk_index = 0
            
            for idx, word in enumerate(words):
                # Synthesize word
                audio = await asyncio.to_thread(
                    engine.synthesize_text,
                    text=word,
                    voice_id=voice_id,
                    language=language
                )
                
                # Stream word audio chunks
                async for chunk in self.stream_audio(audio, chunk_index):
                    yield chunk
                    chunk_index += 1
                
                # Send progress update
                progress = (idx + 1) / total_words
                yield {
                    "type": "status",
                    "status": "streaming",
                    "message": f"Processing word {idx + 1}/{total_words}",
                    "progress": progress
                }
                
        except Exception as e:
            logger.error(f"Error in word mode streaming: {e}", exc_info=True)
            raise
    
    def clear_buffer(self) -> None:
        """Clear the audio buffer."""
        self.buffer.clear()
        logger.debug("Audio buffer cleared")
    
    def get_buffer_status(self) -> dict:
        """
        Get current buffer status.
        
        Returns:
            Dictionary with buffer information
        """
        return {
            "buffer_size": len(self.buffer),
            "buffer_capacity": self.buffer_size,
            "is_streaming": self.is_streaming,
            "chunk_size": self.chunk_size,
            "sample_rate": self.sample_rate
        }


class StreamingQueue:
    """
    Queue for managing multiple streaming requests.
    """
    
    def __init__(self, max_size: Optional[int] = None):
        """
        Initialize streaming queue.
        
        Args:
            max_size: Maximum queue size
        """
        self.max_size = max_size or config.max_queue_size
        self.queue: asyncio.Queue = asyncio.Queue(maxsize=self.max_size)
        self.active_streams: int = 0
        
        logger.debug(f"StreamingQueue initialized: max_size={self.max_size}")
    
    async def add_request(self, request: dict) -> None:
        """
        Add a streaming request to the queue.
        
        Args:
            request: Request dictionary
        """
        try:
            await self.queue.put(request)
            logger.debug(f"Request added to queue: {request.get('type')}")
        except asyncio.QueueFull:
            logger.warning("Queue is full, request rejected")
            raise RuntimeError("Streaming queue is full")
    
    async def get_request(self) -> dict:
        """
        Get next request from queue.
        
        Returns:
            Request dictionary
        """
        request = await self.queue.get()
        self.active_streams += 1
        return request
    
    def complete_request(self) -> None:
        """Mark a request as completed."""
        self.queue.task_done()
        self.active_streams = max(0, self.active_streams - 1)
    
    def get_status(self) -> dict:
        """
        Get queue status.
        
        Returns:
            Dictionary with queue information
        """
        return {
            "queue_size": self.queue.qsize(),
            "max_size": self.max_size,
            "active_streams": self.active_streams
        }
    
    async def clear(self) -> None:
        """Clear all pending requests."""
        while not self.queue.empty():
            try:
                self.queue.get_nowait()
                self.queue.task_done()
            except asyncio.QueueEmpty:
                break
        
        logger.info("Streaming queue cleared")


# Global instances
default_streamer = AudioStreamer()
streaming_queue = StreamingQueue()

