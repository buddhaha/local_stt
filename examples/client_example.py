#!/usr/bin/env python3
"""
Example Python client for TTS streaming service.
Demonstrates how to use the WebSocket API.
"""
import asyncio
import json
import base64
import sys
from pathlib import Path

try:
    import websockets
    import numpy as np
    import sounddevice as sd
except ImportError:
    print("Please install required packages:")
    print("pip install websockets numpy sounddevice")
    sys.exit(1)


class TTSClient:
    """Simple TTS streaming client."""
    
    def __init__(self, url: str = "ws://localhost:8000/ws/tts"):
        """
        Initialize TTS client.
        
        Args:
            url: WebSocket URL
        """
        self.url = url
        self.sample_rate = 24000
        self.audio_buffer = []
    
    async def connect(self):
        """Connect to TTS service."""
        print(f"Connecting to {self.url}...")
        self.websocket = await websockets.connect(self.url)
        print("Connected!")
    
    async def disconnect(self):
        """Disconnect from TTS service."""
        if hasattr(self, 'websocket'):
            await self.websocket.close()
            print("Disconnected")
    
    async def synthesize_text(
        self,
        text: str,
        voice_id: str = "default",
        mode: str = "sentence",
        play_audio: bool = True
    ):
        """
        Synthesize text to speech.
        
        Args:
            text: Text to synthesize
            voice_id: Voice identifier
            mode: Streaming mode (sentence or word)
            play_audio: Whether to play audio
        """
        # Send text message
        message = {
            "type": "text",
            "content": text,
            "mode": mode,
            "voice_id": voice_id,
            "language": "en"
        }
        
        print(f"Sending text: {text[:50]}...")
        await self.websocket.send(json.dumps(message))
        
        # Receive and process audio chunks
        self.audio_buffer = []
        chunk_count = 0
        
        while True:
            try:
                response = await self.websocket.recv()
                data = json.loads(response)
                
                if data["type"] == "audio":
                    # Decode audio chunk
                    audio_b64 = data["data"]
                    audio_bytes = base64.b64decode(audio_b64)
                    audio_array = np.frombuffer(audio_bytes, dtype=np.int16).astype(np.float32) / 32767.0
                    
                    self.audio_buffer.append(audio_array)
                    chunk_count += 1
                    
                    print(f"Received chunk {chunk_count} ({len(audio_array)} samples)")
                
                elif data["type"] == "status":
                    status = data["status"]
                    message = data.get("message", "")
                    print(f"Status: {status} - {message}")
                    
                    if status == "completed":
                        break
                
                elif data["type"] == "error":
                    print(f"Error: {data['code']} - {data['message']}")
                    break
                    
            except websockets.exceptions.ConnectionClosed:
                print("Connection closed")
                break
        
        # Play audio if requested
        if play_audio and self.audio_buffer:
            print(f"Playing audio ({len(self.audio_buffer)} chunks)...")
            audio = np.concatenate(self.audio_buffer)
            sd.play(audio, self.sample_rate)
            sd.wait()
            print("Playback complete")
        
        return self.audio_buffer
    
    async def clone_voice(
        self,
        voice_id: str,
        audio_file: Path
    ):
        """
        Clone a voice from audio file.
        
        Args:
            voice_id: Identifier for the new voice
            audio_file: Path to reference audio file
        """
        print(f"Cloning voice: {voice_id} from {audio_file}")
        
        # Read audio file
        with open(audio_file, 'rb') as f:
            audio_bytes = f.read()
        
        # Encode to base64
        audio_b64 = base64.b64encode(audio_bytes).decode('utf-8')
        
        # Send voice clone message
        message = {
            "type": "voice_clone",
            "voice_id": voice_id,
            "audio_data": audio_b64,
            "format": audio_file.suffix[1:]  # Remove the dot
        }
        
        await self.websocket.send(json.dumps(message))
        
        # Wait for response
        response = await self.websocket.recv()
        data = json.loads(response)
        
        if data["type"] == "voice_clone_response":
            if data["status"] == "success":
                print(f"Voice cloned successfully: {voice_id}")
                return True
            else:
                print(f"Voice cloning failed: {data['message']}")
                return False
        
        return False


async def main():
    """Main example function."""
    client = TTSClient()
    
    try:
        # Connect to service
        await client.connect()
        
        # Example 1: Simple text-to-speech
        print("\n=== Example 1: Simple TTS ===")
        await client.synthesize_text(
            "Hello! This is a test of the text to speech streaming service.",
            mode="sentence"
        )
        
        # Example 2: Word-by-word streaming
        print("\n=== Example 2: Word-by-word streaming ===")
        await client.synthesize_text(
            "This text will be processed word by word.",
            mode="word"
        )
        
        # Example 3: Voice cloning (if you have a reference audio file)
        # Uncomment and provide a valid audio file path
        # print("\n=== Example 3: Voice cloning ===")
        # reference_audio = Path("path/to/reference_audio.wav")
        # if reference_audio.exists():
        #     success = await client.clone_voice("my_voice", reference_audio)
        #     if success:
        #         await client.synthesize_text(
        #             "This is using my cloned voice!",
        #             voice_id="my_voice"
        #         )
        
    except Exception as e:
        print(f"Error: {e}")
        import traceback
        traceback.print_exc()
    
    finally:
        await client.disconnect()


if __name__ == "__main__":
    print("TTS Streaming Client Example")
    print("=" * 50)
    asyncio.run(main())

