"""
Chat Session Manager for maintaining conversation history and context.
"""
import json
import time
import uuid
from typing import List, Dict, Any, Optional
from collections import deque

from src.config import config
from src.utils.logger import get_logger

logger = get_logger(__name__)


class ChatSession:
    """
    Manages chat history and context for a single conversation session.
    """
    
    def __init__(
        self,
        session_id: Optional[str] = None,
        max_messages: Optional[int] = None,
        voice_mode: bool = False,
        voice_id: str = "default",
        language: str = "en"
    ):
        """
        Initialize chat session.
        
        Args:
            session_id: Unique session identifier (generated if None)
            max_messages: Maximum messages to keep in history
            voice_mode: Whether voice mode is enabled
            voice_id: Voice ID for TTS
            language: Language code
        """
        self.session_id = session_id or str(uuid.uuid4())
        self.max_messages = max_messages or config.chat_max_history
        self.created_at = time.time()
        self.last_activity = time.time()
        
        # Chat history (using deque for efficient FIFO)
        self.messages: deque = deque(maxlen=self.max_messages)
        
        # Session metadata
        self.metadata = {
            "voice_mode": voice_mode,
            "voice_id": voice_id,
            "language": language,
            "message_count": 0,
            "total_tokens": 0  # Approximate token count
        }
        
        logger.info(f"Chat session created: {self.session_id}")
    
    def add_message(
        self,
        role: str,
        content: str,
        mode: str = "text",
        metadata: Optional[Dict] = None
    ) -> Dict[str, Any]:
        """
        Add a message to the chat history.
        
        Args:
            role: Message role ('user' or 'assistant')
            content: Message content
            mode: Input mode ('text' or 'voice')
            metadata: Additional metadata
        
        Returns:
            Message dictionary
        """
        if role not in ["user", "assistant", "system"]:
            raise ValueError(f"Invalid role: {role}")
        
        message = {
            "role": role,
            "content": content,
            "timestamp": time.time(),
            "mode": mode,
            "metadata": metadata or {}
        }
        
        self.messages.append(message)
        self.metadata["message_count"] += 1
        self.last_activity = time.time()
        
        # Estimate tokens (rough approximation: 1 token ≈ 4 chars)
        self.metadata["total_tokens"] += len(content) // 4
        
        logger.debug(
            f"Message added to session {self.session_id}: "
            f"{role} ({len(content)} chars, mode: {mode})"
        )
        
        return message
    
    def get_history(
        self,
        limit: Optional[int] = None,
        include_system: bool = False
    ) -> List[Dict[str, Any]]:
        """
        Get chat history.
        
        Args:
            limit: Maximum number of messages to return (most recent)
            include_system: Whether to include system messages
        
        Returns:
            List of message dictionaries
        """
        messages = list(self.messages)
        
        # Filter out system messages if requested
        if not include_system:
            messages = [m for m in messages if m["role"] != "system"]
        
        # Apply limit
        if limit and limit < len(messages):
            messages = messages[-limit:]
        
        return messages
    
    def get_context_for_llm(
        self,
        max_context_messages: Optional[int] = None
    ) -> List[Dict[str, str]]:
        """
        Get chat history formatted for LLM API.
        
        Args:
            max_context_messages: Maximum messages to include in context
        
        Returns:
            List of message dicts with 'role' and 'content' keys
        """
        # Get recent messages
        limit = max_context_messages or self.max_messages
        messages = self.get_history(limit=limit, include_system=True)
        
        # Format for LLM API (only role and content)
        llm_messages = [
            {
                "role": msg["role"],
                "content": msg["content"]
            }
            for msg in messages
        ]
        
        logger.debug(
            f"Context for LLM: {len(llm_messages)} messages, "
            f"~{sum(len(m['content']) for m in llm_messages)} chars"
        )
        
        return llm_messages
    
    def add_system_message(self, content: str) -> Dict[str, Any]:
        """
        Add a system message (for instructions/context).
        
        Args:
            content: System message content
        
        Returns:
            Message dictionary
        """
        return self.add_message("system", content, mode="system")
    
    def clear_history(self, keep_system: bool = True) -> int:
        """
        Clear chat history.
        
        Args:
            keep_system: Whether to keep system messages
        
        Returns:
            Number of messages cleared
        """
        if keep_system:
            # Keep only system messages
            system_messages = [m for m in self.messages if m["role"] == "system"]
            count = len(self.messages) - len(system_messages)
            self.messages.clear()
            self.messages.extend(system_messages)
        else:
            count = len(self.messages)
            self.messages.clear()
        
        self.metadata["message_count"] = len(self.messages)
        self.metadata["total_tokens"] = 0
        
        logger.info(f"Cleared {count} messages from session {self.session_id}")
        return count
    
    def update_metadata(self, **kwargs) -> None:
        """
        Update session metadata.
        
        Args:
            **kwargs: Metadata key-value pairs
        """
        self.metadata.update(kwargs)
        self.last_activity = time.time()
    
    def export_history(self, format: str = "json") -> str:
        """
        Export chat history.
        
        Args:
            format: Export format ('json' or 'text')
        
        Returns:
            Exported history as string
        """
        if format == "json":
            export_data = {
                "session_id": self.session_id,
                "created_at": self.created_at,
                "metadata": self.metadata,
                "messages": list(self.messages)
            }
            return json.dumps(export_data, indent=2)
        
        elif format == "text":
            lines = [
                f"Chat Session: {self.session_id}",
                f"Created: {time.strftime('%Y-%m-%d %H:%M:%S', time.localtime(self.created_at))}",
                f"Messages: {len(self.messages)}",
                "-" * 50,
                ""
            ]
            
            for msg in self.messages:
                timestamp = time.strftime(
                    '%H:%M:%S',
                    time.localtime(msg["timestamp"])
                )
                role = msg["role"].capitalize()
                content = msg["content"]
                lines.append(f"[{timestamp}] {role}: {content}")
                lines.append("")
            
            return "\n".join(lines)
        
        else:
            raise ValueError(f"Unsupported export format: {format}")
    
    def get_session_info(self) -> Dict[str, Any]:
        """
        Get session information.
        
        Returns:
            Session info dictionary
        """
        return {
            "session_id": self.session_id,
            "created_at": self.created_at,
            "last_activity": self.last_activity,
            "message_count": len(self.messages),
            "max_messages": self.max_messages,
            "metadata": self.metadata
        }
    
    def is_expired(self, timeout_seconds: int = 3600) -> bool:
        """
        Check if session has expired due to inactivity.
        
        Args:
            timeout_seconds: Inactivity timeout in seconds
        
        Returns:
            True if expired, False otherwise
        """
        return (time.time() - self.last_activity) > timeout_seconds


class ChatSessionManager:
    """
    Manages multiple chat sessions.
    """
    
    def __init__(self, session_timeout: int = 3600):
        """
        Initialize session manager.
        
        Args:
            session_timeout: Session timeout in seconds (default 1 hour)
        """
        self.sessions: Dict[str, ChatSession] = {}
        self.session_timeout = session_timeout
        
        logger.info("Chat session manager initialized")
    
    def create_session(
        self,
        session_id: Optional[str] = None,
        **kwargs
    ) -> ChatSession:
        """
        Create a new chat session.
        
        Args:
            session_id: Optional session ID
            **kwargs: Additional session parameters
        
        Returns:
            ChatSession instance
        """
        session = ChatSession(session_id=session_id, **kwargs)
        self.sessions[session.session_id] = session
        
        logger.info(f"Session created: {session.session_id}")
        return session
    
    def get_session(self, session_id: str) -> Optional[ChatSession]:
        """
        Get a session by ID.
        
        Args:
            session_id: Session identifier
        
        Returns:
            ChatSession instance or None if not found
        """
        return self.sessions.get(session_id)
    
    def remove_session(self, session_id: str) -> bool:
        """
        Remove a session.
        
        Args:
            session_id: Session identifier
        
        Returns:
            True if removed, False if not found
        """
        if session_id in self.sessions:
            del self.sessions[session_id]
            logger.info(f"Session removed: {session_id}")
            return True
        return False
    
    def cleanup_expired_sessions(self) -> int:
        """
        Remove expired sessions.
        
        Returns:
            Number of sessions removed
        """
        expired = [
            sid for sid, session in self.sessions.items()
            if session.is_expired(self.session_timeout)
        ]
        
        for sid in expired:
            del self.sessions[sid]
        
        if expired:
            logger.info(f"Cleaned up {len(expired)} expired sessions")
        
        return len(expired)
    
    def get_active_sessions(self) -> List[str]:
        """
        Get list of active session IDs.
        
        Returns:
            List of session IDs
        """
        return list(self.sessions.keys())
    
    def get_stats(self) -> Dict[str, Any]:
        """
        Get session manager statistics.
        
        Returns:
            Statistics dictionary
        """
        return {
            "active_sessions": len(self.sessions),
            "total_messages": sum(
                len(s.messages) for s in self.sessions.values()
            ),
            "session_ids": list(self.sessions.keys())
        }


# Global session manager instance
session_manager = ChatSessionManager()
