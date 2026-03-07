"""
Configuration management for TTS streaming service.
"""
import os
from pathlib import Path
from typing import Optional
from pydantic_settings import BaseSettings
from pydantic import Field


class Config(BaseSettings):
    """Application configuration with environment variable support."""
    
    # Model settings
    model_name: str = Field(
        default="tts_models/multilingual/multi-dataset/xtts_v2",
        description="Coqui TTS model name"
    )
    model_cache_dir: Path = Field(
        default=Path("./models"),
        description="Directory to cache downloaded models"
    )
    
    # Whisper STT settings
    whisper_model: str = Field(
        default="medium",  # Fastest model for lowest latency on GPU
        description="Whisper model size (tiny, base, small, medium, large)"
    )
    whisper_language: Optional[str] = Field(
        default=None,
        description="Default language for transcription (auto-detect if None)"
    )
    
    # LLM settings
    llm_base_url: str = Field(
        default="http://dgx-spark:8000",
        description="LLM inference endpoint (OpenAI-compatible API)"
    )
    llm_api_key: Optional[str] = Field(
        default=None,
        description="API key for LLM authentication (optional)"
    )
    llm_model: str = Field(
        default="meta-llama/Llama-3-8b-chat",
        description="LLM model name"
    )
    llm_max_tokens: int = Field(
        default=2048,
        description="Maximum tokens in LLM response"
    )
    llm_temperature: float = Field(
        default=0.7,
        description="LLM sampling temperature (0.0 to 2.0)"
    )
    llm_timeout: float = Field(
        default=60.0,
        description="LLM request timeout in seconds"
    )
    
    # Chat settings
    chat_max_history: int = Field(
        default=50,
        description="Maximum messages in chat history per session"
    )
    chat_session_timeout: int = Field(
        default=3600,
        description="Chat session timeout in seconds (1 hour)"
    )
    chat_system_prompt: str = Field(
        default="You are a helpful AI assistant. Be concise and friendly.",
        description="Default system prompt for chat"
    )
    
    # Audio settings
    sample_rate: int = Field(
        default=24000,
        description="Audio sample rate in Hz"
    )
    chunk_size_ms: int = Field(
        default=40,
        description="Audio chunk size in milliseconds"
    )
    audio_format: str = Field(
        default="pcm16",
        description="Audio format (pcm16, pcm32, float32)"
    )
    channels: int = Field(
        default=1,
        description="Number of audio channels (1=mono, 2=stereo)"
    )
    
    # GPU settings
    use_gpu: bool = Field(
        default=True,
        description="Use GPU for inference if available"
    )
    gpu_device: str = Field(
        default="cuda:0",
        description="GPU device identifier"
    )
    use_fp16: bool = Field(
        default=True,
        description="Use mixed precision (FP16) for faster inference"
    )
    
    # Streaming settings
    max_queue_size: int = Field(
        default=100,
        description="Maximum size of text processing queue"
    )
    buffer_size: int = Field(
        default=5,
        description="Number of chunks to buffer before streaming"
    )
    streaming_mode: str = Field(
        default="sentence",
        description="Default streaming mode (sentence or word)"
    )
    
    # Voice cloning settings
    voice_cache_dir: Path = Field(
        default=Path("./voices"),
        description="Directory to store voice embeddings"
    )
    max_voice_samples: int = Field(
        default=10,
        description="Maximum number of custom voice samples to keep"
    )
    voice_sample_duration_max: int = Field(
        default=30,
        description="Maximum duration of voice sample in seconds"
    )
    
    # Server settings
    host: str = Field(
        default="0.0.0.0",
        description="Server host"
    )
    port: int = Field(
        default=8000,
        description="Server port"
    )
    log_level: str = Field(
        default="INFO",
        description="Logging level (DEBUG, INFO, WARNING, ERROR, CRITICAL)"
    )
    
    # Resource limits
    max_connections: int = Field(
        default=10,
        description="Maximum concurrent WebSocket connections"
    )
    max_text_length: int = Field(
        default=5000,
        description="Maximum text length per message"
    )
    rate_limit_per_minute: int = Field(
        default=100,
        description="Maximum messages per minute per connection"
    )
    
    # Security settings
    cors_origins: list[str] = Field(
        default=["*"],
        description="Allowed CORS origins"
    )
    api_key: Optional[str] = Field(
        default=None,
        description="API key for authentication (optional)"
    )
    
    class Config:
        env_file = ".env"
        env_file_encoding = "utf-8"
        case_sensitive = False
    
    @property
    def chunk_size_samples(self) -> int:
        """Calculate chunk size in samples based on sample rate and duration."""
        return int(self.sample_rate * self.chunk_size_ms / 1000)
    
    @property
    def device(self) -> str:
        """Get the device to use for inference."""
        if self.use_gpu:
            return self.gpu_device
        return "cpu"
    
    def ensure_directories(self) -> None:
        """Create necessary directories if they don't exist."""
        self.model_cache_dir.mkdir(parents=True, exist_ok=True)
        self.voice_cache_dir.mkdir(parents=True, exist_ok=True)
        
        # Create logs directory
        logs_dir = Path("logs")
        logs_dir.mkdir(exist_ok=True)


# Global config instance
settings = Config()

# Backward compatibility
config = settings

