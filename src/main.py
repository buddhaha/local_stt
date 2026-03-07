"""
Main FastAPI application for TTS streaming service.
"""
import asyncio
import uuid
from contextlib import asynccontextmanager
from typing import Optional

from fastapi import FastAPI, WebSocket, WebSocketDisconnect, UploadFile, File, Form, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, FileResponse
from fastapi.staticfiles import StaticFiles
import uvicorn

from src.config import config
from src.utils.logger import get_logger, setup_logger
from src.tts_engine import engine
from src.stt_engine import stt_engine
from src.voice_manager import voice_manager
from src.websocket_server import connection_manager, WebSocketHandler, STTWebSocketHandler, ChatWebSocketHandler

# Setup logger
logger = setup_logger(level=config.log_level)
logger = get_logger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """
    Application lifespan manager.
    Handles startup and shutdown events.
    """
    # Startup
    logger.info("Starting TTS streaming service...")
    logger.info(f"Configuration: {config.model_name}, Device: {config.device}")
    
    # Ensure directories exist
    config.ensure_directories()
    
    # Load TTS model
    try:
        logger.info("Loading TTS model...")
        await asyncio.to_thread(engine.load_model)
        logger.info("TTS model loaded successfully")
    except Exception as e:
        logger.error(f"Failed to load TTS model: {e}", exc_info=True)
        raise
    
    # Load STT model
    try:
        logger.info("Loading STT model...")
        await asyncio.to_thread(stt_engine.load_model)
        logger.info("STT model loaded successfully")
    except Exception as e:
        logger.error(f"Failed to load STT model: {e}", exc_info=True)
        # Don't raise - STT is optional
    
    yield
    
    # Shutdown
    logger.info("Shutting down TTS streaming service...")
    engine.unload_model()
    logger.info("Service stopped")


# Create FastAPI app
app = FastAPI(
    title="TTS & STT Streaming Service",
    description="Low-latency streaming Text-to-Speech and Speech-to-Text service with voice cloning",
    version="2.0.0",
    lifespan=lifespan
)

# Add CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=config.cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Mount static files
app.mount("/static", StaticFiles(directory="static"), name="static")


# Health check endpoint
@app.get("/health")
async def health_check():
    """
    Health check endpoint.
    
    Returns:
        Health status
    """
    return {
        "status": "healthy",
        "timestamp": asyncio.get_event_loop().time()
    }


# Status endpoint
@app.get("/status")
async def get_status():
    """
    Get detailed service status.
    
    Returns:
        Service status including model and GPU information
    """
    try:
        tts_model_info = engine.get_model_info()
        stt_model_info = stt_engine.get_model_info()
        connection_status = connection_manager.get_status()
        voice_storage = voice_manager.get_storage_info()
        
        return {
            "status": "ready" if tts_model_info["loaded"] else "not_ready",
            "tts_model": tts_model_info,
            "stt_model": stt_model_info,
            "connections": connection_status,
            "voices": voice_storage
        }
    except Exception as e:
        logger.error(f"Error getting status: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=str(e))


# Voice management endpoints
@app.post("/api/voices")
async def upload_voice(
    voice_id: str = Form(...),
    audio_file: UploadFile = File(...),
    description: Optional[str] = Form(None)
):
    """
    Upload a voice sample for cloning.
    
    Args:
        voice_id: Unique identifier for the voice
        audio_file: Audio file (WAV, MP3, FLAC)
        description: Optional description
    
    Returns:
        Voice information
    """
    try:
        # Validate voice_id
        if voice_id == "default":
            raise HTTPException(status_code=400, detail="Cannot use 'default' as voice ID")
        
        # Read audio file
        audio_bytes = await audio_file.read()
        
        # Determine format from filename
        format = audio_file.filename.split('.')[-1].lower() if audio_file.filename else "wav"
        if format not in ["wav", "mp3", "flac"]:
            format = "wav"
        
        # Add voice
        voice_info = voice_manager.add_voice_from_bytes(
            voice_id=voice_id,
            audio_bytes=audio_bytes,
            description=description,
            format=format
        )
        
        logger.info(f"Voice uploaded: {voice_id}")
        
        return JSONResponse(
            status_code=201,
            content={
                "voice_id": voice_info["voice_id"],
                "status": "processed",
                "duration": voice_info["duration"],
                "sample_rate": voice_info["sample_rate"],
                "message": "Voice sample uploaded and processed successfully"
            }
        )
        
    except ValueError as e:
        logger.warning(f"Invalid voice upload: {e}")
        raise HTTPException(status_code=400, detail=str(e))
    
    except Exception as e:
        logger.error(f"Error uploading voice: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/api/voices")
async def list_voices():
    """
    List all available voices.
    
    Returns:
        List of voices
    """
    try:
        voices = voice_manager.list_voices()
        return {
            "voices": voices,
            "total": len(voices)
        }
    except Exception as e:
        logger.error(f"Error listing voices: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=str(e))


@app.delete("/api/voices/{voice_id}")
async def delete_voice(voice_id: str):
    """
    Delete a custom voice.
    
    Args:
        voice_id: Voice identifier
    
    Returns:
        Deletion status
    """
    try:
        if voice_id == "default":
            raise HTTPException(status_code=403, detail="Cannot delete built-in voices")
        
        if not voice_manager.get_voice(voice_id):
            raise HTTPException(status_code=404, detail=f"Voice not found: {voice_id}")
        
        voice_manager.remove_voice(voice_id)
        
        return {
            "voice_id": voice_id,
            "status": "deleted",
            "message": "Voice deleted successfully"
        }
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error deleting voice: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=str(e))


# Speech-to-Text endpoints
@app.post("/api/stt/transcribe")
async def transcribe_audio(
    audio_file: UploadFile = File(...),
    language: Optional[str] = Form(None),
    task: str = Form("transcribe")
):
    """
    Transcribe audio file to text.
    
    Args:
        audio_file: Audio file (WAV, MP3, FLAC, etc.)
        language: Language code (e.g., 'en', 'es', 'fr'). Auto-detect if None
        task: 'transcribe' or 'translate' (translate to English)
    
    Returns:
        Transcription result with text and segments
    """
    try:
        if not stt_engine.is_loaded():
            raise HTTPException(status_code=503, detail="STT model not loaded")
        
        # Save uploaded file temporarily
        import tempfile
        import os
        
        with tempfile.NamedTemporaryFile(delete=False, suffix=f".{audio_file.filename.split('.')[-1]}") as tmp_file:
            content = await audio_file.read()
            tmp_file.write(content)
            tmp_path = tmp_file.name
        
        try:
            # Transcribe
            result = await asyncio.to_thread(
                stt_engine.transcribe,
                tmp_path,
                language=language,
                task=task
            )
            
            logger.info(f"Transcription complete: {len(result['text'])} chars")
            
            return {
                "text": result["text"],
                "segments": result["segments"],
                "language": result["language"],
                "duration": result["duration"],
                "task": task
            }
            
        finally:
            # Clean up temp file
            if os.path.exists(tmp_path):
                os.unlink(tmp_path)
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error transcribing audio: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/api/stt/detect-language")
async def detect_language(audio_file: UploadFile = File(...)):
    """
    Detect language of audio file.
    
    Args:
        audio_file: Audio file
    
    Returns:
        Detected language information
    """
    try:
        if not stt_engine.is_loaded():
            raise HTTPException(status_code=503, detail="STT model not loaded")
        
        # Save uploaded file temporarily
        import tempfile
        import os
        
        with tempfile.NamedTemporaryFile(delete=False, suffix=f".{audio_file.filename.split('.')[-1]}") as tmp_file:
            content = await audio_file.read()
            tmp_file.write(content)
            tmp_path = tmp_file.name
        
        try:
            # Detect language
            result = await asyncio.to_thread(
                stt_engine.detect_language,
                tmp_path
            )
            
            logger.info(f"Language detected: {result['language_name']}")
            
            return result
            
        finally:
            # Clean up temp file
            if os.path.exists(tmp_path):
                os.unlink(tmp_path)
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error detecting language: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=str(e))


# WebSocket endpoint
@app.websocket("/ws/tts")
async def websocket_endpoint(websocket: WebSocket):
    """
    WebSocket endpoint for bidirectional streaming.
    
    Args:
        websocket: WebSocket connection
    """
    # Generate client ID
    client_id = str(uuid.uuid4())
    
    # Try to connect
    connected = await connection_manager.connect(websocket, client_id)
    
    if not connected:
        await websocket.close(code=1008, reason="Max connections reached")
        return
    
    # Create handler
    handler = WebSocketHandler(websocket, client_id)
    
    try:
        # Handle connection
        await handler.handle_connection()
        
    except WebSocketDisconnect:
        logger.info(f"WebSocket disconnected: {client_id}")
    
    except Exception as e:
        logger.error(f"WebSocket error for {client_id}: {e}", exc_info=True)
    
    finally:
        # Cleanup
        connection_manager.disconnect(client_id)

# WebSocket endpoint for STT (Speech-to-Text)
@app.websocket("/ws/stt")
async def websocket_stt_endpoint(websocket: WebSocket):
    """
    WebSocket endpoint for real-time speech-to-text streaming.
    
    Args:
        websocket: WebSocket connection
    """
    # Generate client ID
    client_id = str(uuid.uuid4())
    
    # Try to connect
    connected = await connection_manager.connect(websocket, client_id)
    
    if not connected:
        await websocket.close(code=1008, reason="Max connections reached")
        return
    
    # Create STT handler
    handler = STTWebSocketHandler(websocket, client_id)
    
    try:
        # Handle connection
        await handler.handle_connection()
        
    except WebSocketDisconnect:
        logger.info(f"STT WebSocket disconnected: {client_id}")
    
    except Exception as e:
        logger.error(f"STT WebSocket error for {client_id}: {e}", exc_info=True)
    
    finally:
        # Cleanup
        connection_manager.disconnect(client_id)


# WebSocket endpoint for Chat (LLM-based chat with voice/text modes)
@app.websocket("/ws/chat")
async def websocket_chat_endpoint(websocket: WebSocket):
    """
    WebSocket endpoint for LLM-based chat with voice/text modes.
    
    Args:
        websocket: WebSocket connection
    """
    # Generate client ID
    client_id = str(uuid.uuid4())
    
    # Try to connect
    connected = await connection_manager.connect(websocket, client_id)
    
    if not connected:
        await websocket.close(code=1008, reason="Max connections reached")
        return
    
    # Create Chat handler
    handler = ChatWebSocketHandler(websocket, client_id)
    
    try:
        # Handle connection
        await handler.handle_connection()
        
    except WebSocketDisconnect:
        logger.info(f"Chat WebSocket disconnected: {client_id}")
    
    except Exception as e:
        logger.error(f"Chat WebSocket error for {client_id}: {e}", exc_info=True)
    
    finally:
        # Cleanup
        connection_manager.disconnect(client_id)



# Metrics endpoint (optional)
@app.get("/metrics")
async def get_metrics():
    """
    Get service metrics.
    
    Returns:
        Service metrics
    """
    try:
        model_info = engine.get_model_info()
        connection_status = connection_manager.get_status()
        
        return {
            "model": {
                "loaded": model_info["loaded"],
                "device": model_info["device"],
                "gpu_memory_allocated": model_info.get("gpu_memory_allocated", "N/A")
            },
            "connections": {
                "active": connection_status["active_connections"],
                "max": connection_status["max_connections"]
            },
            "voices": {
                "custom_voices": len(voice_manager.voices)
            }
        }
    except Exception as e:
        logger.error(f"Error getting metrics: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=str(e))


# Root endpoint - serve frontend
@app.get("/")
async def root():
    """
    Serve the web frontend.
    """
    return FileResponse("static/index.html")


# Chat endpoint - serve chat interface
@app.get("/chat")
async def chat():
    """
    Serve the chat interface.
    """
    return FileResponse("static/chat.html")


# API info endpoint
@app.get("/api")
async def api_info():
    """
    API information endpoint.
    
    Returns:
        API information
    """
    return {
        "service": "TTS & STT Streaming Service",
        "version": "2.0.0",
        "status": "running",
        "endpoints": {
            "health": "/health",
            "status": "/status",
            "websocket_tts": "/ws/tts",
            "websocket_stt": "/ws/stt",
            "websocket_chat": "/ws/chat",
            "voices": "/api/voices",
            "stt_transcribe": "/api/stt/transcribe",
            "stt_detect_language": "/api/stt/detect-language",
            "metrics": "/metrics"
        },
        "documentation": "/docs",
        "frontend": "/",
        "chat_interface": "/chat"
    }


def main():
    """Run the application."""
    logger.info(f"Starting server on {config.host}:{config.port}")
    
    uvicorn.run(
        "src.main:app",
        host=config.host,
        port=config.port,
        log_level=config.log_level.lower(),
        reload=False
    )


if __name__ == "__main__":
    main()

