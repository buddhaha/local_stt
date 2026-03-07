"""
LLM Client for OpenAI-compatible API integration.
Supports streaming and non-streaming chat completions.
"""
import asyncio
import json
from typing import Optional, List, Dict, Any, AsyncGenerator
import httpx

from src.config import config
from src.utils.logger import get_logger

logger = get_logger(__name__)


class LLMClient:
    """
    Client for OpenAI-compatible LLM API with streaming support.
    Compatible with vLLM, Text Generation Inference, and OpenAI API.
    """
    
    def __init__(
        self,
        base_url: Optional[str] = None,
        api_key: Optional[str] = None,
        model: Optional[str] = None,
        timeout: float = 60.0
    ):
        """
        Initialize LLM client.
        
        Args:
            base_url: Base URL for LLM API (e.g., http://dgx-spark:8000)
            api_key: API key for authentication (optional)
            model: Model name to use
            timeout: Request timeout in seconds
        """
        self.base_url = (base_url or config.llm_base_url).rstrip('/')
        self.api_key = api_key or config.llm_api_key
        self.model = model or config.llm_model
        self.timeout = timeout
        
        # Create HTTP client
        headers = {
            "Content-Type": "application/json"
        }
        if self.api_key:
            headers["Authorization"] = f"Bearer {self.api_key}"
        
        self.client = httpx.AsyncClient(
            base_url=self.base_url,
            headers=headers,
            timeout=timeout
        )
        
        logger.info(f"LLM Client initialized: {self.base_url}, model: {self.model}")
    
    async def chat_completion(
        self,
        messages: List[Dict[str, str]],
        temperature: Optional[float] = None,
        max_tokens: Optional[int] = None,
        **kwargs
    ) -> str:
        """
        Get a non-streaming chat completion.
        
        Args:
            messages: List of message dicts with 'role' and 'content'
            temperature: Sampling temperature (0.0 to 2.0)
            max_tokens: Maximum tokens in response
            **kwargs: Additional parameters for the API
        
        Returns:
            Complete response text
        """
        try:
            logger.debug(f"Requesting chat completion: {len(messages)} messages")
            
            payload = {
                "model": self.model,
                "messages": messages,
                "temperature": temperature or config.llm_temperature,
                "max_tokens": max_tokens or config.llm_max_tokens,
                "stream": False,
                **kwargs
            }
            
            response = await self.client.post(
                "/v1/chat/completions",
                json=payload
            )
            response.raise_for_status()
            
            data = response.json()
            content = data["choices"][0]["message"]["content"]
            
            logger.info(f"Chat completion received: {len(content)} chars")
            return content
            
        except httpx.HTTPStatusError as e:
            logger.error(f"HTTP error from LLM API: {e.response.status_code} - {e.response.text}")
            raise
        except Exception as e:
            logger.error(f"Error in chat completion: {e}", exc_info=True)
            raise
    
    async def chat_completion_stream(
        self,
        messages: List[Dict[str, str]],
        temperature: Optional[float] = None,
        max_tokens: Optional[int] = None,
        **kwargs
    ) -> AsyncGenerator[str, None]:
        """
        Get a streaming chat completion.
        
        Args:
            messages: List of message dicts with 'role' and 'content'
            temperature: Sampling temperature (0.0 to 2.0)
            max_tokens: Maximum tokens in response
            **kwargs: Additional parameters for the API
        
        Yields:
            Text chunks as they arrive
        """
        try:
            logger.debug(f"Requesting streaming chat completion: {len(messages)} messages")
            
            payload = {
                "model": self.model,
                "messages": messages,
                "temperature": temperature or config.llm_temperature,
                "max_tokens": max_tokens or config.llm_max_tokens,
                "stream": True,
                **kwargs
            }
            
            async with self.client.stream(
                "POST",
                "/v1/chat/completions",
                json=payload
            ) as response:
                response.raise_for_status()
                
                async for line in response.aiter_lines():
                    # Skip empty lines
                    if not line.strip():
                        continue
                    
                    # Remove "data: " prefix
                    if line.startswith("data: "):
                        line = line[6:]
                    
                    # Check for end of stream
                    if line.strip() == "[DONE]":
                        break
                    
                    try:
                        # Parse JSON chunk
                        chunk = json.loads(line)
                        
                        # Extract content delta
                        if "choices" in chunk and len(chunk["choices"]) > 0:
                            delta = chunk["choices"][0].get("delta", {})
                            content = delta.get("content")
                            
                            if content:
                                yield content
                    
                    except json.JSONDecodeError:
                        logger.warning(f"Failed to parse streaming chunk: {line}")
                        continue
            
            logger.debug("Streaming chat completion finished")
            
        except httpx.HTTPStatusError as e:
            logger.error(f"HTTP error from LLM API: {e.response.status_code}")
            raise
        except Exception as e:
            logger.error(f"Error in streaming chat completion: {e}", exc_info=True)
            raise
    
    async def health_check(self) -> bool:
        """
        Check if LLM API is accessible.
        
        Returns:
            True if API is healthy, False otherwise
        """
        try:
            response = await self.client.get("/health")
            return response.status_code == 200
        except Exception as e:
            logger.warning(f"LLM health check failed: {e}")
            return False
    
    async def get_models(self) -> List[str]:
        """
        Get list of available models.
        
        Returns:
            List of model names
        """
        try:
            response = await self.client.get("/v1/models")
            response.raise_for_status()
            
            data = response.json()
            models = [model["id"] for model in data.get("data", [])]
            
            logger.info(f"Available models: {models}")
            return models
            
        except Exception as e:
            logger.error(f"Error fetching models: {e}")
            return []
    
    async def close(self):
        """Close the HTTP client."""
        await self.client.aclose()
        logger.debug("LLM client closed")


# Global LLM client instance
llm_client = LLMClient()
