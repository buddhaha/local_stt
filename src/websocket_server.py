"""
WebSocket server for TTS streaming service.
Handles bidirectional streaming communication.
"""
import asyncio
import json
import base64
from typing import Dict, Set, Optional
from datetime import datetime
import time
from collections import deque
import numpy as np

from fastapi import WebSocket, WebSocketDisconnect
from starlette.websockets import WebSocketState

from src.config import config
from src.utils.logger import get_logger
from src.audio_streamer import AudioStreamer
from src.voice_manager import voice_manager
from src.stt_engine import stt_engine

logger = get_logger(__name__)


class ConnectionManager:
    """
    Manages WebSocket connections.
    """
    
    def __init__(self):
        """Initialize connection manager."""
        self.active_connections: Dict[str, WebSocket] = {}
        self.connection_metadata: Dict[str, Dict] = {}
        self.max_connections = config.max_connections
        
        logger.info(f"ConnectionManager initialized: max_connections={self.max_connections}")
    
    async def connect(self, websocket: WebSocket, client_id: str) -> bool:
        """
        Accept a new WebSocket connection.
        
        Args:
            websocket: WebSocket instance
            client_id: Unique client identifier
        
        Returns:
            True if connected, False if rejected
        """
        if len(self.active_connections) >= self.max_connections:
            logger.warning(f"Connection rejected: max connections reached ({self.max_connections})")
            return False
        
        await websocket.accept()
        self.active_connections[client_id] = websocket
        self.connection_metadata[client_id] = {
            "connected_at": time.time(),
            "messages_sent": 0,
            "messages_received": 0,
            "last_activity": time.time()
        }
        
        logger.info(f"Client connected: {client_id} (total: {len(self.active_connections)})")
        return True
    
    def disconnect(self, client_id: str) -> None:
        """
        Remove a WebSocket connection.
        
        Args:
            client_id: Client identifier
        """
        if client_id in self.active_connections:
            del self.active_connections[client_id]
            del self.connection_metadata[client_id]
            logger.info(f"Client disconnected: {client_id} (remaining: {len(self.active_connections)})")
    
    async def send_message(self, client_id: str, message: dict) -> bool:
        """
        Send a message to a specific client.
        
        Args:
            client_id: Client identifier
            message: Message dictionary
        
        Returns:
            True if sent successfully, False otherwise
        """
        if client_id not in self.active_connections:
            return False
        
        websocket = self.active_connections[client_id]
        
        try:
            if websocket.client_state == WebSocketState.CONNECTED:
                await websocket.send_json(message)
                
                # Update metadata
                if client_id in self.connection_metadata:
                    self.connection_metadata[client_id]["messages_sent"] += 1
                    self.connection_metadata[client_id]["last_activity"] = time.time()
                
                return True
            else:
                logger.warning(f"WebSocket not connected for client: {client_id}")
                return False
                
        except Exception as e:
            logger.error(f"Error sending message to {client_id}: {e}")
            return False
    
    async def broadcast(self, message: dict, exclude: Optional[Set[str]] = None) -> int:
        """
        Broadcast a message to all connected clients.
        
        Args:
            message: Message dictionary
            exclude: Set of client IDs to exclude
        
        Returns:
            Number of clients that received the message
        """
        exclude = exclude or set()
        sent_count = 0
        
        for client_id in list(self.active_connections.keys()):
            if client_id not in exclude:
                if await self.send_message(client_id, message):
                    sent_count += 1
        
        return sent_count
    
    def get_connection_info(self, client_id: str) -> Optional[Dict]:
        """
        Get connection metadata.
        
        Args:
            client_id: Client identifier
        
        Returns:
            Connection metadata dictionary or None
        """
        return self.connection_metadata.get(client_id)
    
    def get_status(self) -> Dict:
        """
        Get connection manager status.
        
        Returns:
            Status dictionary
        """
        return {
            "active_connections": len(self.active_connections),
            "max_connections": self.max_connections,
            "connections": [
                {
                    "client_id": client_id,
                    **metadata
                }
                for client_id, metadata in self.connection_metadata.items()
            ]
        }


class WebSocketHandler:
    """
    Handles WebSocket messages and streaming.
    """
    
    def __init__(self, websocket: WebSocket, client_id: str):
        """
        Initialize WebSocket handler.
        
        Args:
            websocket: WebSocket instance
            client_id: Client identifier
        """
        self.websocket = websocket
        self.client_id = client_id
        self.streamer = AudioStreamer()
        self.is_streaming = False
        self.should_stop = False
        
        logger.debug(f"WebSocketHandler created for client: {client_id}")
    
    async def handle_connection(self) -> None:
        """Handle WebSocket connection lifecycle."""
        try:
            # Send connection confirmation
            await self.send_message({
                "type": "status",
                "status": "connected",
                "message": "WebSocket connection established",
                "client_id": self.client_id
            })
            
            # Message handling loop
            while not self.should_stop:
                try:
                    # Receive message
                    data = await self.websocket.receive_text()
                    message = json.loads(data)
                    
                    # Handle message
                    await self.handle_message(message)
                    
                except WebSocketDisconnect:
                    logger.info(f"Client disconnected: {self.client_id}")
                    break
                    
                except json.JSONDecodeError as e:
                    logger.error(f"Invalid JSON from {self.client_id}: {e}")
                    await self.send_error("INVALID_JSON", "Invalid JSON format")
                    
                except Exception as e:
                    logger.error(f"Error handling message from {self.client_id}: {e}", exc_info=True)
                    await self.send_error("INTERNAL_ERROR", str(e))
        
        except Exception as e:
            logger.error(f"Connection error for {self.client_id}: {e}", exc_info=True)
        
        finally:
            self.is_streaming = False
    
    async def handle_message(self, message: dict) -> None:
        """
        Handle incoming WebSocket message.
        
        Args:
            message: Message dictionary
        """
        msg_type = message.get("type")
        
        if msg_type == "text":
            await self.handle_text_message(message)
        
        elif msg_type == "voice_clone":
            await self.handle_voice_clone(message)
        
        elif msg_type == "control":
            await self.handle_control_message(message)
        
        else:
            await self.send_error("INVALID_TYPE", f"Unknown message type: {msg_type}")
    
    async def handle_text_message(self, message: dict) -> None:
        """
        Handle text synthesis request.
        
        Args:
            message: Message dictionary
        """
        try:
            # Extract parameters
            text = message.get("content", "").strip()
            mode = message.get("mode", "sentence")
            voice_id = message.get("voice_id", "default")
            language = message.get("language", "en")
            
            # Validate
            if not text:
                await self.send_error("INVALID_TEXT", "Text content is empty")
                return
            
            if len(text) > config.max_text_length:
                await self.send_error(
                    "TEXT_TOO_LONG",
                    f"Text exceeds maximum length of {config.max_text_length}"
                )
                return
            
            if mode not in ["sentence", "word"]:
                await self.send_error("INVALID_MODE", f"Invalid mode: {mode}")
                return
            
            # Check if voice exists
            if voice_id != "default" and not voice_manager.get_voice(voice_id):
                await self.send_error("INVALID_VOICE", f"Voice not found: {voice_id}")
                return
            
            logger.info(f"Processing text for {self.client_id}: mode={mode}, voice={voice_id}")
            
            # Stream audio
            self.is_streaming = True
            async for chunk in self.streamer.stream_text_to_audio(text, voice_id, language, mode):
                if self.should_stop:
                    break
                await self.send_message(chunk)
            
            self.is_streaming = False
            
        except Exception as e:
            logger.error(f"Error handling text message: {e}", exc_info=True)
            await self.send_error("SYNTHESIS_ERROR", str(e))
            self.is_streaming = False
    
    async def handle_voice_clone(self, message: dict) -> None:
        """
        Handle voice cloning request.
        
        Args:
            message: Message dictionary
        """
        try:
            voice_id = message.get("voice_id")
            audio_data = message.get("audio_data")
            format = message.get("format", "wav")
            
            if not voice_id or not audio_data:
                await self.send_error("INVALID_VOICE_CLONE", "Missing voice_id or audio_data")
                return
            
            logger.info(f"Processing voice clone request: {voice_id}")
            
            # Decode audio data
            audio_bytes = base64.b64decode(audio_data)
            
            # Add voice
            voice_info = voice_manager.add_voice_from_bytes(
                voice_id=voice_id,
                audio_bytes=audio_bytes,
                format=format
            )
            
            # Send success response
            await self.send_message({
                "type": "voice_clone_response",
                "voice_id": voice_id,
                "status": "success",
                "message": "Voice cloned successfully",
                "duration": voice_info.get("duration")
            })
            
        except Exception as e:
            logger.error(f"Error handling voice clone: {e}", exc_info=True)
            await self.send_message({
                "type": "voice_clone_response",
                "voice_id": message.get("voice_id"),
                "status": "failed",
                "message": str(e)
            })
    
    async def handle_control_message(self, message: dict) -> None:
        """
        Handle control message.
        
        Args:
            message: Message dictionary
        """
        action = message.get("action")
        
        if action == "pause":
            self.is_streaming = False
            await self.send_message({
                "type": "status",
                "status": "paused",
                "message": "Streaming paused"
            })
        
        elif action == "resume":
            await self.send_message({
                "type": "status",
                "status": "resumed",
                "message": "Streaming resumed"
            })
        
        elif action == "clear":
            self.streamer.clear_buffer()
            await self.send_message({
                "type": "status",
                "status": "cleared",
                "message": "Buffer cleared"
            })
        
        elif action == "stop":
            self.should_stop = True
            await self.send_message({
                "type": "status",
                "status": "stopped",
                "message": "Connection will be closed"
            })
        
        else:
            await self.send_error("INVALID_ACTION", f"Unknown action: {action}")
    
    async def send_message(self, message: dict) -> None:
        """
        Send message to client.
        
        Args:
            message: Message dictionary
        """
        try:
            await self.websocket.send_json(message)
        except Exception as e:
            logger.error(f"Error sending message: {e}")
    
    async def send_error(self, code: str, message: str) -> None:
        """
        Send error message to client.
        
        Args:
            code: Error code
            message: Error message
        """
        await self.send_message({
            "type": "error",
            "code": code,
            "message": message,
            "timestamp": time.time()
        })


class STTWebSocketHandler:
    """
    Handles WebSocket messages for real-time Speech-to-Text streaming.
    """
    
    def __init__(self, websocket: WebSocket, client_id: str):
        """
        Initialize STT WebSocket handler.
        
        Args:
            websocket: WebSocket instance
            client_id: Client identifier
        """
        self.websocket = websocket
        self.client_id = client_id
        self.audio_buffer = deque(maxlen=100)  # Buffer for audio chunks
        self.is_processing = False
        self.should_stop = False
        self.language = None
        self.sample_rate = 16000  # Default sample rate for Whisper
        self.buffer_duration = 1.0  # Buffer 1 second before transcribing (reduced for lower latency)
        
        logger.debug(f"STTWebSocketHandler created for client: {client_id}")
    
    async def handle_connection(self) -> None:
        """Handle WebSocket connection lifecycle for STT."""
        try:
            # Send connection confirmation
            await self.send_message({
                "type": "status",
                "status": "connected",
                "message": "STT WebSocket connection established",
                "client_id": self.client_id
            })
            
            # Message handling loop
            while not self.should_stop:
                try:
                    # Receive message
                    data = await self.websocket.receive_text()
                    message = json.loads(data)
                    
                    # Handle message
                    await self.handle_message(message)
                    
                except WebSocketDisconnect:
                    logger.info(f"STT client disconnected: {self.client_id}")
                    break
                    
                except json.JSONDecodeError as e:
                    logger.error(f"Invalid JSON from {self.client_id}: {e}")
                    await self.send_error("INVALID_JSON", "Invalid JSON format")
                    
                except Exception as e:
                    logger.error(f"Error handling STT message from {self.client_id}: {e}", exc_info=True)
                    await self.send_error("INTERNAL_ERROR", str(e))
        
        except Exception as e:
            logger.error(f"STT connection error for {self.client_id}: {e}", exc_info=True)
        
        finally:
            self.is_processing = False
            self.audio_buffer.clear()
    
    async def handle_message(self, message: dict) -> None:
        """
        Handle incoming WebSocket message for STT.
        
        Args:
            message: Message dictionary
        """
        msg_type = message.get("type")
        
        if msg_type == "config":
            await self.handle_config(message)
        
        elif msg_type == "audio":
            await self.handle_audio_chunk(message)
        
        elif msg_type == "stop":
            await self.handle_stop()
        
        else:
            await self.send_error("INVALID_TYPE", f"Unknown message type: {msg_type}")
    
    async def handle_config(self, message: dict) -> None:
        """
        Handle configuration message.
        
        Args:
            message: Message dictionary
        """
        self.language = message.get("language")
        self.sample_rate = message.get("sample_rate", 16000)
        
        logger.info(f"STT config for {self.client_id}: language={self.language}, sample_rate={self.sample_rate}")
        
        await self.send_message({
            "type": "status",
            "status": "configured",
            "message": "Configuration received",
            "language": self.language,
            "sample_rate": self.sample_rate
        })
    
    async def handle_audio_chunk(self, message: dict) -> None:
        """
        Handle incoming audio chunk.
        
        Args:
            message: Message dictionary with audio data
        """
        try:
            # Get audio data (base64 encoded PCM)
            audio_data_b64 = message.get("data")
            if not audio_data_b64:
                await self.send_error("INVALID_AUDIO", "Missing audio data")
                return
            
            # Decode base64 to bytes
            audio_bytes = base64.b64decode(audio_data_b64)
            
            # Add to buffer
            self.audio_buffer.append(audio_bytes)
            
            # Calculate buffered duration
            total_bytes = sum(len(chunk) for chunk in self.audio_buffer)
            bytes_per_second = self.sample_rate * 2  # 16-bit = 2 bytes per sample
            buffered_duration = total_bytes / bytes_per_second
            
            # If we have enough audio, transcribe it
            if buffered_duration >= self.buffer_duration and not self.is_processing:
                await self.transcribe_buffer()
                
        except Exception as e:
            logger.error(f"Error handling audio chunk: {e}", exc_info=True)
            await self.send_error("AUDIO_ERROR", str(e))
    
    async def transcribe_buffer(self) -> None:
        """Transcribe accumulated audio buffer."""
        if not self.audio_buffer or self.is_processing:
            return
        
        self.is_processing = True
        
        try:
            # Combine all buffered audio chunks
            combined_audio = b''.join(self.audio_buffer)
            
            # Clear buffer after combining
            self.audio_buffer.clear()
            
            # Send processing status
            await self.send_message({
                "type": "status",
                "status": "processing",
                "message": "Transcribing audio..."
            })
            
            # Transcribe using STT engine
            result = await stt_engine.transcribe_stream(
                audio_chunk=combined_audio,
                language=self.language,
                sample_rate=self.sample_rate
            )
            
            # Send transcript to client
            await self.send_message({
                "type": "transcript",
                "text": result['text'],
                "language": result['language'],
                "is_final": result['is_final'],
                "timestamp": time.time()
            })
            
            logger.debug(f"Transcribed for {self.client_id}: '{result['text'][:50]}...'")
            
        except Exception as e:
            logger.error(f"Transcription error: {e}", exc_info=True)
            await self.send_error("TRANSCRIPTION_ERROR", str(e))
        
        finally:
            self.is_processing = False
    
    async def handle_stop(self) -> None:
        """Handle stop message - transcribe remaining buffer and close."""
        try:
            # Transcribe any remaining audio
            if self.audio_buffer:
                await self.transcribe_buffer()
            
            # Send stopped status before setting should_stop
            await self.send_message({
                "type": "status",
                "status": "stopped",
                "message": "Transcription stopped"
            })
            
        except Exception as e:
            logger.error(f"Error in handle_stop: {e}")
        
        finally:
            # Always set should_stop to exit the loop
            self.should_stop = True
    
    async def send_message(self, message: dict) -> None:
        """
        Send message to client.
        
        Args:
            message: Message dictionary
        """
        try:
            # Check if WebSocket is still connected
            if self.websocket.client_state == WebSocketState.CONNECTED:
                await self.websocket.send_json(message)
            else:
                logger.warning(f"Cannot send message - WebSocket not connected (state: {self.websocket.client_state})")
        except Exception as e:
            logger.error(f"Error sending STT message: {e}")
    
    async def send_error(self, code: str, message: str) -> None:
        """
        Send error message to client.
        
        Args:
            code: Error code
            message: Error message
        """
        try:
            await self.send_message({
                "type": "error",
                "code": code,
                "message": message,
                "timestamp": time.time()
            })
        except Exception as e:
            logger.error(f"Failed to send error message: {e}")

class ChatWebSocketHandler:
    """
    Handles WebSocket messages for LLM-based chat with voice/text modes.
    """
    
    def __init__(self, websocket: WebSocket, client_id: str):
        """
        Initialize Chat WebSocket handler.
        
        Args:
            websocket: WebSocket instance
            client_id: Client identifier
        """
        self.websocket = websocket
        self.client_id = client_id
        self.session = None
        self.mode = "text"  # "text" or "voice"
        self.should_stop = False
        
        # Voice mode components
        self.audio_buffer = deque(maxlen=100)
        self.is_recording = False
        self.sample_rate = 16000
        
        logger.debug(f"ChatWebSocketHandler created for client: {client_id}")
    
    async def handle_connection(self) -> None:
        """Handle WebSocket connection lifecycle for chat."""
        try:
            # Import here to avoid circular dependency
            from src.chat_session import session_manager
            from src.llm_client import llm_client
            
            # Send connection confirmation
            await self.send_message({
                "type": "status",
                "status": "connected",
                "message": "Chat WebSocket connection established",
                "client_id": self.client_id
            })
            
            # Message handling loop
            while not self.should_stop:
                try:
                    # Receive message
                    data = await self.websocket.receive_text()
                    message = json.loads(data)
                    
                    # Handle message
                    await self.handle_message(message)
                    
                except WebSocketDisconnect:
                    logger.info(f"Chat client disconnected: {self.client_id}")
                    break
                    
                except json.JSONDecodeError as e:
                    logger.error(f"Invalid JSON from {self.client_id}: {e}")
                    await self.send_error("INVALID_JSON", "Invalid JSON format")
                    
                except Exception as e:
                    logger.error(f"Error handling chat message from {self.client_id}: {e}", exc_info=True)
                    await self.send_error("INTERNAL_ERROR", str(e))
        
        except Exception as e:
            logger.error(f"Chat connection error for {self.client_id}: {e}", exc_info=True)
        
        finally:
            # Cleanup
            if self.session:
                from src.chat_session import session_manager
                # Don't remove session - keep it for potential reconnection
                logger.info(f"Chat session {self.session.session_id} preserved")
            self.audio_buffer.clear()
    
    async def handle_message(self, message: dict) -> None:
        """
        Handle incoming WebSocket message for chat.
        
        Args:
            message: Message dictionary
        """
        msg_type = message.get("type")
        
        if msg_type == "init":
            await self.handle_init(message)
        
        elif msg_type == "message":
            await self.handle_text_message(message)
        
        elif msg_type == "voice_chunk":
            await self.handle_voice_chunk(message)
        
        elif msg_type == "voice_end":
            await self.handle_voice_end()
        
        elif msg_type == "mode_switch":
            await self.handle_mode_switch(message)
        
        elif msg_type == "clear_history":
            await self.handle_clear_history()
        
        elif msg_type == "export_history":
            await self.handle_export_history(message)
        
        elif msg_type == "stop":
            self.should_stop = True
            await self.send_message({
                "type": "status",
                "status": "stopped",
                "message": "Chat session ended"
            })
        
        else:
            await self.send_error("INVALID_TYPE", f"Unknown message type: {msg_type}")
    
    async def handle_init(self, message: dict) -> None:
        """
        Initialize chat session.
        
        Args:
            message: Init message with configuration
        """
        try:
            from src.chat_session import session_manager
            
            session_id = message.get("session_id")
            config_data = message.get("config", {})
            
            # Extract system_prompt before creating session (it's not a ChatSession parameter)
            system_prompt = config_data.pop("system_prompt", None) or config.chat_system_prompt
            
            # Get or create session
            if session_id:
                self.session = session_manager.get_session(session_id)
                if not self.session:
                    # Session not found, create new one
                    self.session = session_manager.create_session(
                        session_id=session_id,
                        **config_data
                    )
                    logger.info(f"Restored session: {session_id}")
            else:
                # Create new session
                self.session = session_manager.create_session(**config_data)
            
            # Update mode from config
            self.mode = config_data.get("voice_mode", False) and "voice" or "text"
            
            # Add system message if provided
            if system_prompt and len(self.session.messages) == 0:
                self.session.add_system_message(system_prompt)
            
            # Send session info
            await self.send_message({
                "type": "session_init",
                "session_id": self.session.session_id,
                "status": "ready",
                "mode": self.mode,
                "history": self.session.get_history(limit=10)
            })
            
            logger.info(f"Chat session initialized: {self.session.session_id}, mode: {self.mode}")
            
        except Exception as e:
            logger.error(f"Error initializing session: {e}", exc_info=True)
            await self.send_error("INIT_ERROR", str(e))
    
    async def handle_text_message(self, message: dict) -> None:
        """
        Handle text message from user.
        
        Args:
            message: Message dictionary with content
        """
        try:
            if not self.session:
                await self.send_error("NO_SESSION", "Session not initialized")
                return
            
            content = message.get("content", "").strip()
            if not content:
                await self.send_error("EMPTY_MESSAGE", "Message content is empty")
                return
            
            # Add user message to history
            self.session.add_message("user", content, mode=self.mode)
            
            # Send acknowledgment
            await self.send_message({
                "type": "message_received",
                "content": content
            })
            
            # Process with LLM
            await self.process_with_llm(content)
            
        except Exception as e:
            logger.error(f"Error handling text message: {e}", exc_info=True)
            await self.send_error("MESSAGE_ERROR", str(e))
    
    async def handle_voice_chunk(self, message: dict) -> None:
        """
        Handle voice audio chunk.
        
        Args:
            message: Message with audio data
        """
        try:
            if not self.session:
                await self.send_error("NO_SESSION", "Session not initialized")
                return
            
            # Get audio data
            audio_data_b64 = message.get("data")
            if not audio_data_b64:
                await self.send_error("INVALID_AUDIO", "Missing audio data")
                return
            
            # Decode and buffer
            audio_bytes = base64.b64decode(audio_data_b64)
            self.audio_buffer.append(audio_bytes)
            self.is_recording = True
            
            # Send recording status
            await self.send_message({
                "type": "status",
                "status": "recording",
                "buffer_size": len(self.audio_buffer)
            })
            
        except Exception as e:
            logger.error(f"Error handling voice chunk: {e}", exc_info=True)
            await self.send_error("VOICE_ERROR", str(e))
    
    async def handle_voice_end(self) -> None:
        """Handle end of voice recording - transcribe and process."""
        try:
            if not self.session or not self.audio_buffer:
                return
            
            self.is_recording = False
            
            # Send processing status
            await self.send_message({
                "type": "status",
                "status": "transcribing",
                "message": "Transcribing your voice..."
            })
            
            # Combine audio chunks
            combined_audio = b''.join(self.audio_buffer)
            self.audio_buffer.clear()
            
            # Transcribe using STT engine
            result = await stt_engine.transcribe_stream(
                audio_chunk=combined_audio,
                language=self.session.metadata.get("language"),
                sample_rate=self.sample_rate
            )
            
            transcribed_text = result['text']
            
            # Send transcription
            await self.send_message({
                "type": "transcription",
                "text": transcribed_text,
                "language": result['language'],
                "is_final": True
            })
            
            # Add to history
            self.session.add_message("user", transcribed_text, mode="voice")
            
            # Process with LLM
            await self.process_with_llm(transcribed_text)
            
        except Exception as e:
            logger.error(f"Error processing voice: {e}", exc_info=True)
            await self.send_error("VOICE_PROCESSING_ERROR", str(e))
    
    async def process_with_llm(self, user_message: str) -> None:
        """
        Process user message with LLM and stream response.
        
        Args:
            user_message: User's message text
        """
        try:
            from src.llm_client import llm_client
            from src.tts_engine import engine
            
            # Send processing status
            await self.send_message({
                "type": "status",
                "status": "generating",
                "message": "Generating response..."
            })
            
            # Get context for LLM
            context = self.session.get_context_for_llm()
            
            # Stream LLM response
            full_response = ""
            chunk_index = 0
            
            async for chunk in llm_client.chat_completion_stream(context):
                full_response += chunk
                
                # Send chunk to client
                await self.send_message({
                    "type": "llm_chunk",
                    "content": chunk,
                    "chunk_index": chunk_index,
                    "is_final": False
                })
                
                chunk_index += 1
            
            # Send completion
            await self.send_message({
                "type": "llm_complete",
                "full_response": full_response,
                "chunk_count": chunk_index
            })
            
            # Add assistant response to history
            self.session.add_message("assistant", full_response)
            
            # If voice mode, synthesize response
            if self.mode == "voice":
                await self.synthesize_response(full_response)
            
        except Exception as e:
            logger.error(f"Error processing with LLM: {e}", exc_info=True)
            await self.send_error("LLM_ERROR", str(e))
    
    async def synthesize_response(self, text: str) -> None:
        """
        Synthesize text response to audio (voice mode).
        
        Args:
            text: Text to synthesize
        """
        try:
            from src.tts_engine import engine
            
            # Send synthesizing status
            await self.send_message({
                "type": "status",
                "status": "synthesizing",
                "message": "Synthesizing voice response..."
            })
            
            # Get voice ID from session
            voice_id = self.session.metadata.get("voice_id", "default")
            language = self.session.metadata.get("language", "en")
            
            # Generate audio chunks
            chunk_index = 0
            for audio_chunk in engine.synthesize_streaming(text, voice_id, language):
                # Convert to PCM bytes
                pcm_bytes = (audio_chunk * 32767).astype(np.int16).tobytes()
                
                # Encode to base64
                audio_b64 = base64.b64encode(pcm_bytes).decode('utf-8')
                
                # Send audio chunk
                await self.send_message({
                    "type": "audio_chunk",
                    "data": audio_b64,
                    "sample_rate": config.sample_rate,
                    "chunk_index": chunk_index
                })
                
                chunk_index += 1
            
            # Send audio complete
            await self.send_message({
                "type": "audio_complete",
                "chunk_count": chunk_index
            })
            
        except Exception as e:
            logger.error(f"Error synthesizing response: {e}", exc_info=True)
            await self.send_error("TTS_ERROR", str(e))
    
    async def handle_mode_switch(self, message: dict) -> None:
        """
        Handle mode switch between text and voice.
        
        Args:
            message: Message with new mode
        """
        try:
            new_mode = message.get("mode")
            if new_mode not in ["text", "voice"]:
                await self.send_error("INVALID_MODE", f"Invalid mode: {new_mode}")
                return
            
            self.mode = new_mode
            
            if self.session:
                self.session.update_metadata(voice_mode=(new_mode == "voice"))
            
            await self.send_message({
                "type": "mode_switched",
                "mode": new_mode,
                "message": f"Switched to {new_mode} mode"
            })
            
            logger.info(f"Mode switched to {new_mode} for session {self.session.session_id if self.session else 'none'}")
            
        except Exception as e:
            logger.error(f"Error switching mode: {e}", exc_info=True)
            await self.send_error("MODE_SWITCH_ERROR", str(e))
    
    async def handle_clear_history(self) -> None:
        """Clear chat history."""
        try:
            if not self.session:
                await self.send_error("NO_SESSION", "Session not initialized")
                return
            
            count = self.session.clear_history(keep_system=True)
            
            await self.send_message({
                "type": "history_cleared",
                "messages_cleared": count,
                "message": f"Cleared {count} messages"
            })
            
            logger.info(f"Cleared {count} messages from session {self.session.session_id}")
            
        except Exception as e:
            logger.error(f"Error clearing history: {e}", exc_info=True)
            await self.send_error("CLEAR_ERROR", str(e))
    
    async def handle_export_history(self, message: dict) -> None:
        """
        Export chat history.
        
        Args:
            message: Message with export format
        """
        try:
            if not self.session:
                await self.send_error("NO_SESSION", "Session not initialized")
                return
            
            format = message.get("format", "json")
            exported = self.session.export_history(format=format)
            
            await self.send_message({
                "type": "history_export",
                "format": format,
                "data": exported
            })
            
        except Exception as e:
            logger.error(f"Error exporting history: {e}", exc_info=True)
            await self.send_error("EXPORT_ERROR", str(e))
    
    async def send_message(self, message: dict) -> None:
        """
        Send message to client.
        
        Args:
            message: Message dictionary
        """
        try:
            if self.websocket.client_state == WebSocketState.CONNECTED:
                await self.websocket.send_json(message)
            else:
                logger.warning(f"Cannot send message - WebSocket not connected")
        except Exception as e:
            logger.error(f"Error sending chat message: {e}")
    
    async def send_error(self, code: str, message: str) -> None:
        """
        Send error message to client.
        
        Args:
            code: Error code
            message: Error message
        """
        try:
            await self.send_message({
                "type": "error",
                "code": code,
                "message": message,
                "timestamp": time.time()
            })
        except Exception as e:
            logger.error(f"Failed to send error message: {e}")



# Global connection manager
connection_manager = ConnectionManager()

