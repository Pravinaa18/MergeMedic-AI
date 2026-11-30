"""
MergeMedic AI - Ollama AI Provider

Provider for Ollama-compatible local LLMs.
Runs locally without paid API keys.
"""

import aiohttp
import json
import asyncio
from typing import Any, Dict, Optional

from .base import AIProvider


class OllamaProvider(AIProvider):
    """Provider for Ollama-compatible local LLMs."""
    
    def __init__(self, base_url: str = "http://localhost:11434", model: str = "qwen2.5-coder:3b"):
        self.base_url = base_url
        self.model = model
        self._session: Optional[aiohttp.ClientSession] = None
    
    @property
    def model_name(self) -> str:
        return self.model
    
    async def _get_session(self) -> aiohttp.ClientSession:
        if self._session is None or self._session.closed:
            self._session = aiohttp.ClientSession()
        return self._session
    
    async def generate(self, prompt: str, system_message: str = "", **kwargs) -> str:
        """Generate a response from Ollama model."""
        session = await self._get_session()
        
        messages = []
        if system_message:
            messages.append({"role": "system", "content": system_message})
        messages.append({"role": "user", "content": prompt})
        
        payload = {
            "model": self.model,
            "messages": messages,
            "stream": False,
        }
        
        try:
            async with session.post(
                f"{self.base_url}/api/chat",
                json=payload,
                timeout=60,
            ) as response:
                if response.status == 200:
                    data = await response.json()
                    if "message" in data and "content" in data["message"]:
                        return data["message"]["content"]
                    return str(data)
                else:
                    return self._fallback_response("Ollama request failed")
        except asyncio.TimeoutError:
            return self._fallback_response("Ollama request timed out")
        except Exception as e:
            return self._fallback_response(f"Ollama connection error: {str(e)}")
    
    async def generate_structured(self, prompt: str, schema: Dict[str, Any], **kwargs) -> Dict[str, Any]:
        """Generate a structured response from Ollama."""
        raw = await self.generate(prompt, **kwargs)
        try:
            # Try to parse as JSON
            # The output may be wrapped in markdown code blocks
            cleaned = raw.strip()
            if cleaned.startswith("```"):
                # Find the first non-fence line
                lines = cleaned.split("\n")
                in_fence = False
                cleaned_lines = []
                for line in lines:
                    if line.startswith("```"):
                        in_fence = not in_fence
                        continue
                    if not in_fence:
                        cleaned_lines.append(line)
                cleaned = "\n".join(cleaned_lines).strip()
            
            parsed = json.loads(cleaned)
            return parsed
        except (json.JSONDecodeError, Exception):
            # Fallback to mock-style response
            from ...providers.mock_provider import MockProvider
            mock = MockProvider()
            return mock.generate_structured(prompt, schema)
    
    def _fallback_response(self, error_msg: str) -> str:
        """Fallback when Ollama is unavailable."""
        return json.dumps({
            "type": "OllamaUnavailable",
            "message": "LLM not available",
            "details": error_msg,
            "confidence": 0.0
        })