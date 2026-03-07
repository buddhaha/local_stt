#!/usr/bin/env python3
"""
Simple test script for TTS streaming service.
Tests basic functionality without audio playback.
"""
import asyncio
import json
import sys

try:
    import websockets
except ImportError:
    print("Please install websockets: pip install websockets")
    sys.exit(1)


async def test_connection():
    """Test WebSocket connection."""
    print("Testing connection...")
    uri = "ws://localhost:8000/ws/tts"
    
    try:
        async with websockets.connect(uri) as ws:
            # Wait for connection confirmation
            response = await asyncio.wait_for(ws.recv(), timeout=5.0)
            data = json.loads(response)
            
            if data.get("type") == "status" and data.get("status") == "connected":
                print("✓ Connection successful")
                return True
            else:
                print("✗ Unexpected response:", data)
                return False
                
    except asyncio.TimeoutError:
        print("✗ Connection timeout")
        return False
    except Exception as e:
        print(f"✗ Connection failed: {e}")
        return False


async def test_text_synthesis():
    """Test text synthesis."""
    print("\nTesting text synthesis...")
    uri = "ws://localhost:8000/ws/tts"
    
    try:
        async with websockets.connect(uri) as ws:
            # Skip connection message
            await ws.recv()
            
            # Send text
            message = {
                "type": "text",
                "content": "Hello, this is a test.",
                "mode": "sentence",
                "voice_id": "default"
            }
            await ws.send(json.dumps(message))
            
            # Receive responses
            audio_chunks = 0
            completed = False
            
            while True:
                try:
                    response = await asyncio.wait_for(ws.recv(), timeout=30.0)
                    data = json.loads(response)
                    
                    if data["type"] == "audio":
                        audio_chunks += 1
                    elif data["type"] == "status":
                        if data["status"] == "completed":
                            completed = True
                            break
                    elif data["type"] == "error":
                        print(f"✗ Error: {data['message']}")
                        return False
                        
                except asyncio.TimeoutError:
                    print("✗ Response timeout")
                    return False
            
            if completed and audio_chunks > 0:
                print(f"✓ Text synthesis successful ({audio_chunks} chunks)")
                return True
            else:
                print(f"✗ Synthesis incomplete (chunks: {audio_chunks}, completed: {completed})")
                return False
                
    except Exception as e:
        print(f"✗ Synthesis failed: {e}")
        return False


async def test_word_mode():
    """Test word-by-word streaming."""
    print("\nTesting word-by-word mode...")
    uri = "ws://localhost:8000/ws/tts"
    
    try:
        async with websockets.connect(uri) as ws:
            # Skip connection message
            await ws.recv()
            
            # Send text
            message = {
                "type": "text",
                "content": "One two three four five",
                "mode": "word",
                "voice_id": "default"
            }
            await ws.send(json.dumps(message))
            
            # Receive responses
            audio_chunks = 0
            completed = False
            
            while True:
                try:
                    response = await asyncio.wait_for(ws.recv(), timeout=30.0)
                    data = json.loads(response)
                    
                    if data["type"] == "audio":
                        audio_chunks += 1
                    elif data["type"] == "status":
                        if data["status"] == "completed":
                            completed = True
                            break
                        
                except asyncio.TimeoutError:
                    print("✗ Response timeout")
                    return False
            
            if completed and audio_chunks > 0:
                print(f"✓ Word mode successful ({audio_chunks} chunks)")
                return True
            else:
                print(f"✗ Word mode incomplete")
                return False
                
    except Exception as e:
        print(f"✗ Word mode failed: {e}")
        return False


async def test_invalid_message():
    """Test error handling with invalid message."""
    print("\nTesting error handling...")
    uri = "ws://localhost:8000/ws/tts"
    
    try:
        async with websockets.connect(uri) as ws:
            # Skip connection message
            await ws.recv()
            
            # Send invalid message
            message = {
                "type": "invalid_type",
                "content": "test"
            }
            await ws.send(json.dumps(message))
            
            # Should receive error
            response = await asyncio.wait_for(ws.recv(), timeout=5.0)
            data = json.loads(response)
            
            if data.get("type") == "error":
                print(f"✓ Error handling works (code: {data.get('code')})")
                return True
            else:
                print("✗ Expected error response")
                return False
                
    except Exception as e:
        print(f"✗ Error handling test failed: {e}")
        return False


async def main():
    """Run all tests."""
    print("=" * 60)
    print("TTS Streaming Service - Test Suite")
    print("=" * 60)
    
    tests = [
        ("Connection", test_connection),
        ("Text Synthesis", test_text_synthesis),
        ("Word Mode", test_word_mode),
        ("Error Handling", test_invalid_message),
    ]
    
    results = []
    
    for name, test_func in tests:
        try:
            result = await test_func()
            results.append((name, result))
        except Exception as e:
            print(f"✗ Test '{name}' crashed: {e}")
            results.append((name, False))
        
        # Small delay between tests
        await asyncio.sleep(1)
    
    # Summary
    print("\n" + "=" * 60)
    print("Test Summary")
    print("=" * 60)
    
    passed = sum(1 for _, result in results if result)
    total = len(results)
    
    for name, result in results:
        status = "✓ PASS" if result else "✗ FAIL"
        print(f"{status}: {name}")
    
    print(f"\nTotal: {passed}/{total} tests passed")
    
    if passed == total:
        print("\n🎉 All tests passed!")
        return 0
    else:
        print(f"\n⚠️  {total - passed} test(s) failed")
        return 1


if __name__ == "__main__":
    try:
        exit_code = asyncio.run(main())
        sys.exit(exit_code)
    except KeyboardInterrupt:
        print("\n\nTests interrupted by user")
        sys.exit(1)
    except Exception as e:
        print(f"\n\nFatal error: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)

