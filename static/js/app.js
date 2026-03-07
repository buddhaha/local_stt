// API Configuration
const API_BASE = window.location.origin;
const WS_BASE = `ws://${window.location.host}`;

// Global state
let currentAudioBlob = null;
let websocket = null;
let isGenerating = false;

// Helper function to create WAV file from PCM data
function createWavBlob(pcmData, sampleRate, numChannels = 1, bitsPerSample = 16) {
    const bytesPerSample = bitsPerSample / 8;
    const blockAlign = numChannels * bytesPerSample;
    const byteRate = sampleRate * blockAlign;
    const dataSize = pcmData.length;
    const fileSize = 36 + dataSize;
    
    // Create WAV header
    const header = new ArrayBuffer(44);
    const view = new DataView(header);
    
    // "RIFF" chunk descriptor
    view.setUint32(0, 0x52494646, false); // "RIFF"
    view.setUint32(4, fileSize, true);     // File size - 8
    view.setUint32(8, 0x57415645, false);  // "WAVE"
    
    // "fmt " sub-chunk
    view.setUint32(12, 0x666d7420, false); // "fmt "
    view.setUint32(16, 16, true);          // Subchunk1Size (16 for PCM)
    view.setUint16(20, 1, true);           // AudioFormat (1 for PCM)
    view.setUint16(22, numChannels, true); // NumChannels
    view.setUint32(24, sampleRate, true);  // SampleRate
    view.setUint32(28, byteRate, true);    // ByteRate
    view.setUint16(32, blockAlign, true);  // BlockAlign
    view.setUint16(34, bitsPerSample, true); // BitsPerSample
    
    // "data" sub-chunk
    view.setUint32(36, 0x64617461, false); // "data"
    view.setUint32(40, dataSize, true);    // Subchunk2Size
    
    // Combine header and PCM data
    const wavData = new Uint8Array(44 + dataSize);
    wavData.set(new Uint8Array(header), 0);
    wavData.set(pcmData, 44);
    
    return new Blob([wavData], { type: 'audio/wav' });
}

// Initialize app
document.addEventListener('DOMContentLoaded', () => {
    initializeTabs();
    initializeTTS();
    initializeSTT();
    initializeLiveTranscription();
    initializeVoiceCloning();
    initializeChat();
    checkServiceStatus();
    loadVoices();
});

// Tab Management
function initializeTabs() {
    const tabButtons = document.querySelectorAll('.tab-button');
    const tabContents = document.querySelectorAll('.tab-content');

    tabButtons.forEach(button => {
        button.addEventListener('click', () => {
            const tabName = button.dataset.tab;
            
            // Update active states
            tabButtons.forEach(btn => btn.classList.remove('active'));
            tabContents.forEach(content => content.classList.remove('active'));
            
            button.classList.add('active');
            document.getElementById(`${tabName}-tab`).classList.add('active');
        });
    });
}

// Service Status Check
async function checkServiceStatus() {
    const statusDot = document.getElementById('statusDot');
    const statusText = document.getElementById('statusText');

    try {
        const response = await fetch(`${API_BASE}/status`);
        const data = await response.json();

        if (data.status === 'ready') {
            statusDot.classList.add('connected');
            statusText.textContent = 'Connected';
        } else {
            statusDot.classList.add('error');
            statusText.textContent = 'Service Not Ready';
        }
    } catch (error) {
        statusDot.classList.add('error');
        statusText.textContent = 'Connection Error';
        console.error('Status check failed:', error);
    }
}

// ============================================
// TEXT-TO-SPEECH (TTS) FUNCTIONALITY
// ============================================

function initializeTTS() {
    const ttsText = document.getElementById('ttsText');
    const charCount = document.getElementById('charCount');
    const generateBtn = document.getElementById('generateBtn');
    const stopBtn = document.getElementById('stopBtn');
    const downloadBtn = document.getElementById('downloadBtn');

    // Character counter
    ttsText.addEventListener('input', () => {
        const count = ttsText.value.length;
        charCount.textContent = count;
        
        if (count > 5000) {
            charCount.style.color = 'var(--error-color)';
        } else {
            charCount.style.color = 'var(--text-secondary)';
        }
    });

    // Generate speech
    generateBtn.addEventListener('click', generateSpeech);
    
    // Stop generation
    stopBtn.addEventListener('click', stopGeneration);
    
    // Download audio
    downloadBtn.addEventListener('click', downloadAudio);
}

async function generateSpeech() {
    const text = document.getElementById('ttsText').value.trim();
    const voiceId = document.getElementById('voiceSelect').value;
    const language = document.getElementById('languageSelect').value;
    const generateBtn = document.getElementById('generateBtn');
    const stopBtn = document.getElementById('stopBtn');
    const statusDiv = document.getElementById('ttsStatus');

    if (!text) {
        showStatus(statusDiv, 'Please enter some text', 'error');
        return;
    }

    if (text.length > 5000) {
        showStatus(statusDiv, 'Text exceeds 5000 character limit', 'error');
        return;
    }

    try {
        isGenerating = true;
        generateBtn.disabled = true;
        stopBtn.disabled = false;
        showStatus(statusDiv, 'Generating speech...', 'loading');

        // Connect to WebSocket
        websocket = new WebSocket(`${WS_BASE}/ws/tts`);
        const audioChunks = [];
        let sampleRate = 24000; // Default sample rate

        websocket.onopen = () => {
            console.log('WebSocket connected');
            
            // Send text with configuration embedded
            websocket.send(JSON.stringify({
                type: 'text',
                content: text,  // Backend expects 'content', not 'text'
                voice_id: voiceId,
                language: language,
                mode: 'sentence'  // Backend expects 'mode', not 'streaming_mode'
            }));
        };

        websocket.onmessage = (event) => {
            // Parse JSON message
            const message = JSON.parse(event.data);
            
            if (message.type === 'audio') {
                // Audio chunk received (base64 encoded)
                // Store sample rate from first chunk
                if (message.sample_rate) {
                    sampleRate = message.sample_rate;
                }
                
                // Decode base64 to binary
                const binaryString = atob(message.data);
                const bytes = new Uint8Array(binaryString.length);
                for (let i = 0; i < binaryString.length; i++) {
                    bytes[i] = binaryString.charCodeAt(i);
                }
                audioChunks.push(bytes);
                showStatus(statusDiv, `Receiving audio... (${audioChunks.length} chunks)`, 'loading');
                
            } else if (message.type === 'status') {
                console.log('Status:', message.message);
                
                // Check if generation is completed
                if (message.status === 'completed') {
                    // Generation complete
                    if (audioChunks.length > 0) {
                        // Combine all audio chunks
                        const totalLength = audioChunks.reduce((sum, chunk) => sum + chunk.length, 0);
                        const combinedAudio = new Uint8Array(totalLength);
                        let offset = 0;
                        for (const chunk of audioChunks) {
                            combinedAudio.set(chunk, offset);
                            offset += chunk.length;
                        }
                        
                        // Create proper WAV file with headers
                        const audioBlob = createWavBlob(combinedAudio, sampleRate);
                        playAudio(audioBlob);
                        showStatus(statusDiv, 'Speech generated successfully!', 'success');
                    } else {
                        showStatus(statusDiv, 'No audio received', 'error');
                    }
                    websocket.close();
                }
            } else if (message.type === 'complete') {
                // Also handle 'complete' type for compatibility
                if (audioChunks.length > 0) {
                    const totalLength = audioChunks.reduce((sum, chunk) => sum + chunk.length, 0);
                    const combinedAudio = new Uint8Array(totalLength);
                    let offset = 0;
                    for (const chunk of audioChunks) {
                        combinedAudio.set(chunk, offset);
                        offset += chunk.length;
                    }
                    
                    // Create proper WAV file with headers
                    const audioBlob = createWavBlob(combinedAudio, sampleRate);
                    playAudio(audioBlob);
                    showStatus(statusDiv, 'Speech generated successfully!', 'success');
                } else {
                    showStatus(statusDiv, 'No audio received', 'error');
                }
                websocket.close();
            } else if (message.type === 'error') {
                showStatus(statusDiv, `Error: ${message.message}`, 'error');
                websocket.close();
            }
        };

        websocket.onerror = (error) => {
            console.error('WebSocket error:', error);
            showStatus(statusDiv, 'Connection error occurred', 'error');
        };

        websocket.onclose = () => {
            console.log('WebSocket closed');
            isGenerating = false;
            generateBtn.disabled = false;
            stopBtn.disabled = true;
        };

    } catch (error) {
        console.error('Error generating speech:', error);
        showStatus(statusDiv, `Error: ${error.message}`, 'error');
        isGenerating = false;
        generateBtn.disabled = false;
        stopBtn.disabled = true;
    }
}

function stopGeneration() {
    if (websocket) {
        websocket.close();
    }
    isGenerating = false;
    document.getElementById('generateBtn').disabled = false;
    document.getElementById('stopBtn').disabled = true;
    showStatus(document.getElementById('ttsStatus'), 'Generation stopped', 'info');
}

function playAudio(audioBlob) {
    currentAudioBlob = audioBlob;
    const audioPlayer = document.getElementById('audioPlayer');
    const audioElement = document.getElementById('audioElement');
    
    const audioUrl = URL.createObjectURL(audioBlob);
    audioElement.src = audioUrl;
    audioPlayer.style.display = 'block';
    audioElement.play();
}

function downloadAudio() {
    if (!currentAudioBlob) return;
    
    const url = URL.createObjectURL(currentAudioBlob);
    const a = document.createElement('a');
    a.href = url;
    a.download = `tts_audio_${Date.now()}.wav`;
    document.body.appendChild(a);
    a.click();
    document.body.removeChild(a);
    URL.revokeObjectURL(url);
}

// ============================================
// SPEECH-TO-TEXT (STT) FUNCTIONALITY
// ============================================

function initializeSTT() {
    const audioFile = document.getElementById('audioFile');
    const audioFileBtn = document.getElementById('audioFileBtn');
    const audioFileName = document.getElementById('audioFileName');
    const transcribeBtn = document.getElementById('transcribeBtn');
    const detectLangBtn = document.getElementById('detectLangBtn');
    const copyTranscriptBtn = document.getElementById('copyTranscriptBtn');

    // File selection
    audioFileBtn.addEventListener('click', () => audioFile.click());
    
    audioFile.addEventListener('change', (e) => {
        if (e.target.files.length > 0) {
            const file = e.target.files[0];
            audioFileName.textContent = file.name;
            transcribeBtn.disabled = false;
            detectLangBtn.disabled = false;
        } else {
            audioFileName.textContent = 'No file selected';
            transcribeBtn.disabled = true;
            detectLangBtn.disabled = true;
        }
    });

    // Transcribe
    transcribeBtn.addEventListener('click', transcribeAudio);
    
    // Detect language
    detectLangBtn.addEventListener('click', detectLanguage);
    
    // Copy transcript
    copyTranscriptBtn.addEventListener('click', copyTranscript);
}

async function transcribeAudio() {
    const audioFile = document.getElementById('audioFile').files[0];
    const language = document.getElementById('sttLanguageSelect').value;
    const task = document.getElementById('taskSelect').value;
    const statusDiv = document.getElementById('sttStatus');
    const transcribeBtn = document.getElementById('transcribeBtn');

    if (!audioFile) {
        showStatus(statusDiv, 'Please select an audio file', 'error');
        return;
    }

    try {
        transcribeBtn.disabled = true;
        showStatus(statusDiv, 'Transcribing audio... This may take a moment.', 'loading');

        const formData = new FormData();
        formData.append('audio_file', audioFile);
        if (language) formData.append('language', language);
        formData.append('task', task);

        const response = await fetch(`${API_BASE}/api/stt/transcribe`, {
            method: 'POST',
            body: formData
        });

        if (!response.ok) {
            const error = await response.json();
            throw new Error(error.detail || 'Transcription failed');
        }

        const result = await response.json();
        displayTranscription(result);
        showStatus(statusDiv, 'Transcription complete!', 'success');

    } catch (error) {
        console.error('Transcription error:', error);
        showStatus(statusDiv, `Error: ${error.message}`, 'error');
    } finally {
        transcribeBtn.disabled = false;
    }
}

async function detectLanguage() {
    const audioFile = document.getElementById('audioFile').files[0];
    const statusDiv = document.getElementById('sttStatus');
    const detectLangBtn = document.getElementById('detectLangBtn');

    if (!audioFile) {
        showStatus(statusDiv, 'Please select an audio file', 'error');
        return;
    }

    try {
        detectLangBtn.disabled = true;
        showStatus(statusDiv, 'Detecting language...', 'loading');

        const formData = new FormData();
        formData.append('audio_file', audioFile);

        const response = await fetch(`${API_BASE}/api/stt/detect-language`, {
            method: 'POST',
            body: formData
        });

        if (!response.ok) {
            const error = await response.json();
            throw new Error(error.detail || 'Language detection failed');
        }

        const result = await response.json();
        showStatus(
            statusDiv,
            `Detected language: ${result.language_name} (${result.language}) with ${(result.probability * 100).toFixed(1)}% confidence`,
            'success'
        );

        // Auto-select detected language
        document.getElementById('sttLanguageSelect').value = result.language;

    } catch (error) {
        console.error('Language detection error:', error);
        showStatus(statusDiv, `Error: ${error.message}`, 'error');
    } finally {
        detectLangBtn.disabled = false;
    }
}

function displayTranscription(result) {
    const resultBox = document.getElementById('transcriptionResult');
    const transcriptionText = document.getElementById('transcriptionText');
    const detectedLanguage = document.getElementById('detectedLanguage');
    const audioDuration = document.getElementById('audioDuration');

    transcriptionText.value = result.text;
    detectedLanguage.textContent = result.language.toUpperCase();
    audioDuration.textContent = `${result.duration.toFixed(1)}s`;
    
    resultBox.style.display = 'block';
    resultBox.scrollIntoView({ behavior: 'smooth', block: 'nearest' });
}

function copyTranscript() {
    const transcriptionText = document.getElementById('transcriptionText');
    transcriptionText.select();
    document.execCommand('copy');
    
    const copyBtn = document.getElementById('copyTranscriptBtn');
    const originalText = copyBtn.textContent;
    copyBtn.textContent = '✓ Copied!';
    setTimeout(() => {
        copyBtn.textContent = originalText;
    }, 2000);
}

// ============================================
// VOICE CLONING FUNCTIONALITY
// ============================================

function initializeVoiceCloning() {
    const voiceAudioFile = document.getElementById('voiceAudioFile');
    const voiceAudioFileBtn = document.getElementById('voiceAudioFileBtn');
    const voiceAudioFileName = document.getElementById('voiceAudioFileName');
    const uploadVoiceBtn = document.getElementById('uploadVoiceBtn');
    const voiceId = document.getElementById('voiceId');

    // File selection
    voiceAudioFileBtn.addEventListener('click', () => voiceAudioFile.click());
    
    voiceAudioFile.addEventListener('change', (e) => {
        if (e.target.files.length > 0) {
            const file = e.target.files[0];
            voiceAudioFileName.textContent = file.name;
            updateUploadButtonState();
        } else {
            voiceAudioFileName.textContent = 'No file selected';
            uploadVoiceBtn.disabled = true;
        }
    });

    // Voice ID validation
    voiceId.addEventListener('input', updateUploadButtonState);

    // Upload voice
    uploadVoiceBtn.addEventListener('click', uploadVoice);
}

function updateUploadButtonState() {
    const voiceId = document.getElementById('voiceId').value.trim();
    const voiceAudioFile = document.getElementById('voiceAudioFile').files[0];
    const uploadVoiceBtn = document.getElementById('uploadVoiceBtn');
    
    uploadVoiceBtn.disabled = !(voiceId && voiceAudioFile);
}

async function uploadVoice() {
    const voiceId = document.getElementById('voiceId').value.trim();
    const voiceDescription = document.getElementById('voiceDescription').value.trim();
    const voiceAudioFile = document.getElementById('voiceAudioFile').files[0];
    const statusDiv = document.getElementById('voiceStatus');
    const uploadVoiceBtn = document.getElementById('uploadVoiceBtn');

    if (!voiceId || !voiceAudioFile) {
        showStatus(statusDiv, 'Please provide voice name and audio file', 'error');
        return;
    }

    // Validate voice ID format
    if (!/^[a-zA-Z0-9_-]+$/.test(voiceId)) {
        showStatus(statusDiv, 'Voice name can only contain letters, numbers, hyphens, and underscores', 'error');
        return;
    }

    try {
        uploadVoiceBtn.disabled = true;
        showStatus(statusDiv, 'Uploading voice sample...', 'loading');

        const formData = new FormData();
        formData.append('voice_id', voiceId);
        formData.append('audio_file', voiceAudioFile);
        if (voiceDescription) {
            formData.append('description', voiceDescription);
        }

        const response = await fetch(`${API_BASE}/api/voices`, {
            method: 'POST',
            body: formData
        });

        if (!response.ok) {
            const error = await response.json();
            throw new Error(error.detail || 'Voice upload failed');
        }

        const result = await response.json();
        showStatus(statusDiv, `Voice "${voiceId}" uploaded successfully!`, 'success');

        // Clear form
        document.getElementById('voiceId').value = '';
        document.getElementById('voiceDescription').value = '';
        document.getElementById('voiceAudioFile').value = '';
        document.getElementById('voiceAudioFileName').textContent = 'No file selected';
        
        // Reload voices
        await loadVoices();

    } catch (error) {
        console.error('Voice upload error:', error);
        showStatus(statusDiv, `Error: ${error.message}`, 'error');
    } finally {
        uploadVoiceBtn.disabled = false;
    }
}

async function loadVoices() {
    const voiceListContainer = document.getElementById('voiceListContainer');
    const voiceSelect = document.getElementById('voiceSelect');

    try {
        const response = await fetch(`${API_BASE}/api/voices`);
        if (!response.ok) throw new Error('Failed to load voices');

        const data = await response.json();
        const voices = data.voices || [];

        // Update voice list display
        if (voices.length === 0) {
            voiceListContainer.innerHTML = '<p class="loading">No custom voices yet. Upload one above!</p>';
        } else {
            voiceListContainer.innerHTML = voices.map(voice => `
                <div class="voice-item">
                    <div class="voice-info">
                        <h4>${voice.voice_id}</h4>
                        <p>${voice.description || 'No description'}</p>
                        <p style="font-size: 0.8rem; color: var(--text-secondary);">
                            Duration: ${voice.duration?.toFixed(1) || 'N/A'}s | 
                            Sample Rate: ${voice.sample_rate || 'N/A'} Hz
                        </p>
                    </div>
                    <div class="voice-actions">
                        <button class="btn btn-danger" onclick="deleteVoice('${voice.voice_id}')">
                            🗑️ Delete
                        </button>
                    </div>
                </div>
            `).join('');
        }

        // Update voice selector in TTS tab
        voiceSelect.innerHTML = '<option value="default">Default Voice</option>';
        voices.forEach(voice => {
            const option = document.createElement('option');
            option.value = voice.voice_id;
            option.textContent = voice.voice_id;
            voiceSelect.appendChild(option);
        });

    } catch (error) {
        console.error('Error loading voices:', error);
        voiceListContainer.innerHTML = '<p class="loading" style="color: var(--error-color);">Failed to load voices</p>';
    }
}

async function deleteVoice(voiceId) {
    if (!confirm(`Are you sure you want to delete voice "${voiceId}"?`)) {
        return;
    }

    try {
        const response = await fetch(`${API_BASE}/api/voices/${voiceId}`, {
            method: 'DELETE'
        });

        if (!response.ok) {
            const error = await response.json();
            throw new Error(error.detail || 'Failed to delete voice');
        }

        // Reload voices
        await loadVoices();
        
        showStatus(
            document.getElementById('voiceStatus'),
            `Voice "${voiceId}" deleted successfully`,
            'success'
        );

    } catch (error) {
        console.error('Error deleting voice:', error);
        showStatus(
            document.getElementById('voiceStatus'),
            `Error: ${error.message}`,
            'error'
        );
    }
}

// ============================================
// UTILITY FUNCTIONS
// ============================================

function showStatus(element, message, type) {
    element.textContent = message;
    element.className = `status-message show ${type}`;
    
    // Auto-hide success messages after 5 seconds
    if (type === 'success') {
        setTimeout(() => {
            element.classList.remove('show');
        }, 5000);
    }
}

// Refresh service status every 30 seconds
setInterval(checkServiceStatus, 30000);

// ============================================
// Live Transcription Tab
// ============================================

// Live transcription state
let liveWebSocket = null;
let mediaStream = null;
let audioContext = null;
let audioWorkletNode = null;
let scriptProcessor = null;
let analyser = null;
let isRecording = false;
let transcriptText = '';

function initializeLiveTranscription() {
    const startBtn = document.getElementById('startRecordingBtn');
    const stopBtn = document.getElementById('stopRecordingBtn');
    const clearBtn = document.getElementById('clearTranscriptBtn');
    const copyBtn = document.getElementById('copyTranscriptBtn');

    startBtn.addEventListener('click', startLiveTranscription);
    stopBtn.addEventListener('click', stopLiveTranscription);
    clearBtn.addEventListener('click', clearTranscript);
    copyBtn.addEventListener('click', copyTranscript);
}

async function startLiveTranscription() {
    const startBtn = document.getElementById('startRecordingBtn');
    const stopBtn = document.getElementById('stopRecordingBtn');
    const statusDiv = document.getElementById('liveStatus');
    const languageSelect = document.getElementById('liveLanguageSelect');
    const visualization = document.getElementById('audioVisualization');

    try {
        startBtn.disabled = true;
        showStatus(statusDiv, 'Requesting microphone access...', 'loading');

        // Check if getUserMedia is supported
        if (!navigator.mediaDevices || !navigator.mediaDevices.getUserMedia) {
            throw new Error('Your browser does not support microphone access. Please use Chrome, Firefox, Safari, or Edge.');
        }

        // Request microphone access
        mediaStream = await navigator.mediaDevices.getUserMedia({
            audio: {
                channelCount: 1,
                sampleRate: 16000,
                echoCancellation: true,
                noiseSuppression: true,
                autoGainControl: true
            }
        });

        showStatus(statusDiv, 'Connecting to transcription service...', 'loading');

        // Create WebSocket connection
        liveWebSocket = new WebSocket(`${WS_BASE}/ws/stt`);

        liveWebSocket.onopen = () => {
            console.log('Live STT WebSocket connected');
            
            // Send configuration
            const language = languageSelect.value || null;
            liveWebSocket.send(JSON.stringify({
                type: 'config',
                language: language,
                sample_rate: 16000
            }));

            // Start audio processing
            setupAudioProcessing();
            
            isRecording = true;
            stopBtn.disabled = false;
            visualization.style.display = 'block';
            showStatus(statusDiv, 'Recording... Speak into your microphone', 'success');
        };

        liveWebSocket.onmessage = (event) => {
            const message = JSON.parse(event.data);
            handleLiveTranscriptMessage(message);
        };

        liveWebSocket.onerror = (error) => {
            console.error('WebSocket error:', error);
            showStatus(statusDiv, 'Connection error occurred', 'error');
            stopLiveTranscription();
        };

        liveWebSocket.onclose = () => {
            console.log('Live STT WebSocket closed');
            if (isRecording) {
                stopLiveTranscription();
            }
        };

    } catch (error) {
        console.error('Error starting live transcription:', error);
        let errorMessage = 'Failed to start recording';
        
        if (error.name === 'NotAllowedError') {
            errorMessage = 'Microphone access denied. Please allow microphone access and try again.';
        } else if (error.name === 'NotFoundError') {
            errorMessage = 'No microphone found. Please connect a microphone and try again.';
        }
        
        showStatus(statusDiv, errorMessage, 'error');
        startBtn.disabled = false;
        stopLiveTranscription();
    }
}

function setupAudioProcessing() {
    // Create audio context
    audioContext = new (window.AudioContext || window.webkitAudioContext)({ sampleRate: 16000 });
    const source = audioContext.createMediaStreamSource(mediaStream);

    // Create analyser for visualization
    analyser = audioContext.createAnalyser();
    analyser.fftSize = 2048;
    source.connect(analyser);

    // Start visualization
    visualizeAudio();

    // Create script processor for audio data
    const bufferSize = 4096;
    scriptProcessor = audioContext.createScriptProcessor(bufferSize, 1, 1);

    scriptProcessor.onaudioprocess = (event) => {
        if (!isRecording || !liveWebSocket || liveWebSocket.readyState !== WebSocket.OPEN) {
            return;
        }

        const inputData = event.inputBuffer.getChannelData(0);
        
        // Convert Float32Array to Int16Array (PCM 16-bit)
        const pcmData = new Int16Array(inputData.length);
        for (let i = 0; i < inputData.length; i++) {
            const s = Math.max(-1, Math.min(1, inputData[i]));
            pcmData[i] = s < 0 ? s * 0x8000 : s * 0x7FFF;
        }

        // Convert to base64
        const bytes = new Uint8Array(pcmData.buffer);
        const base64 = btoa(String.fromCharCode.apply(null, bytes));

        // Send to server
        liveWebSocket.send(JSON.stringify({
            type: 'audio',
            data: base64,
            sample_rate: 16000
        }));
    };

    source.connect(scriptProcessor);
    scriptProcessor.connect(audioContext.destination);
}

function visualizeAudio() {
    if (!isRecording || !analyser) return;

    const canvas = document.getElementById('audioCanvas');
    const canvasContext = canvas.getContext('2d');
    const bufferLength = analyser.frequencyBinCount;
    const dataArray = new Uint8Array(bufferLength);

    function draw() {
        if (!isRecording) return;

        requestAnimationFrame(draw);

        analyser.getByteTimeDomainData(dataArray);

        canvasContext.fillStyle = 'rgb(255, 255, 255)';
        canvasContext.fillRect(0, 0, canvas.width, canvas.height);

        canvasContext.lineWidth = 2;
        canvasContext.strokeStyle = 'rgb(79, 70, 229)';
        canvasContext.beginPath();

        const sliceWidth = canvas.width / bufferLength;
        let x = 0;

        for (let i = 0; i < bufferLength; i++) {
            const v = dataArray[i] / 128.0;
            const y = v * canvas.height / 2;

            if (i === 0) {
                canvasContext.moveTo(x, y);
            } else {
                canvasContext.lineTo(x, y);
            }

            x += sliceWidth;
        }

        canvasContext.lineTo(canvas.width, canvas.height / 2);
        canvasContext.stroke();
    }

    draw();
}

function handleLiveTranscriptMessage(message) {
    const statusDiv = document.getElementById('liveStatus');
    const transcriptBox = document.getElementById('liveTranscript');
    const clearBtn = document.getElementById('clearTranscriptBtn');
    const copyBtn = document.getElementById('copyTranscriptBtn');

    if (message.type === 'transcript') {
        // Add new transcript text
        if (message.text && message.text.trim()) {
            transcriptText += message.text + ' ';
            
            // Update display
            transcriptBox.innerHTML = transcriptText.trim();
            
            // Enable action buttons
            clearBtn.disabled = false;
            copyBtn.disabled = false;
            
            // Auto-scroll to bottom
            transcriptBox.scrollTop = transcriptBox.scrollHeight;
        }
    } else if (message.type === 'status') {
        console.log('STT Status:', message.message);
        if (message.status === 'processing') {
            showStatus(statusDiv, 'Processing audio...', 'loading');
        } else if (message.status === 'configured') {
            showStatus(statusDiv, 'Recording... Speak into your microphone', 'success');
        }
    } else if (message.type === 'error') {
        console.error('STT Error:', message.message);
        showStatus(statusDiv, `Error: ${message.message}`, 'error');
    }
}

function stopLiveTranscription() {
    const startBtn = document.getElementById('startRecordingBtn');
    const stopBtn = document.getElementById('stopRecordingBtn');
    const statusDiv = document.getElementById('liveStatus');
    const visualization = document.getElementById('audioVisualization');

    isRecording = false;

    // Stop WebSocket
    if (liveWebSocket) {
        if (liveWebSocket.readyState === WebSocket.OPEN) {
            liveWebSocket.send(JSON.stringify({ type: 'stop' }));
        }
        liveWebSocket.close();
        liveWebSocket = null;
    }

    // Stop audio processing
    if (scriptProcessor) {
        scriptProcessor.disconnect();
        scriptProcessor = null;
    }

    if (analyser) {
        analyser.disconnect();
        analyser = null;
    }

    if (audioContext) {
        audioContext.close();
        audioContext = null;
    }

    // Stop media stream
    if (mediaStream) {
        mediaStream.getTracks().forEach(track => track.stop());
        mediaStream = null;
    }

    // Update UI
    startBtn.disabled = false;
    stopBtn.disabled = true;
    visualization.style.display = 'none';
    showStatus(statusDiv, 'Recording stopped', 'success');
}

function clearTranscript() {
    transcriptText = '';
    const transcriptBox = document.getElementById('liveTranscript');
    const clearBtn = document.getElementById('clearTranscriptBtn');
    const copyBtn = document.getElementById('copyTranscriptBtn');
    
    transcriptBox.innerHTML = '<p class="placeholder">Your transcribed text will appear here...</p>';
    clearBtn.disabled = true;
    copyBtn.disabled = true;
}

function copyTranscript() {
    const statusDiv = document.getElementById('liveStatus');
    
    if (!transcriptText.trim()) {
        showStatus(statusDiv, 'No text to copy', 'error');
        return;
    }

    navigator.clipboard.writeText(transcriptText.trim())
        .then(() => {
            showStatus(statusDiv, 'Transcript copied to clipboard!', 'success');
        })
        .catch(err => {
            console.error('Failed to copy:', err);
            showStatus(statusDiv, 'Failed to copy to clipboard', 'error');
        });
}

// ============================================
// AI Chat Functionality
// ============================================

let chatWs = null;
let chatSessionId = null;
let chatMode = 'text';
let chatIsRecording = false;
let chatMediaRecorder = null;
let chatAudioChunks = [];
let currentAssistantMessage = null;

function initializeChat() {
    const chatTextModeBtn = document.getElementById('chatTextModeBtn');
    const chatVoiceModeBtn = document.getElementById('chatVoiceModeBtn');
    const chatMessageInput = document.getElementById('chatMessageInput');
    const chatSendBtn = document.getElementById('chatSendBtn');
    const chatClearBtn = document.getElementById('chatClearBtn');
    const chatRecordBtn = document.getElementById('chatRecordBtn');
    const chatVoiceClearBtn = document.getElementById('chatVoiceClearBtn');
    
    if (!chatTextModeBtn) return; // Chat tab not loaded yet
    
    // Mode toggle
    chatTextModeBtn.addEventListener('click', () => switchChatMode('text'));
    chatVoiceModeBtn.addEventListener('click', () => switchChatMode('voice'));
    
    // Text input
    chatMessageInput.addEventListener('input', updateChatCharCount);
    chatMessageInput.addEventListener('keydown', (e) => {
        if (e.key === 'Enter' && !e.shiftKey) {
            e.preventDefault();
            sendChatMessage();
        }
    });
    chatSendBtn.addEventListener('click', sendChatMessage);
    chatClearBtn.addEventListener('click', clearChatHistory);
    
    // Voice input
    chatRecordBtn.addEventListener('click', toggleChatRecording);
    chatVoiceClearBtn.addEventListener('click', clearChatHistory);
    
    // Connect to chat WebSocket
    connectChatWebSocket();
}

function connectChatWebSocket() {
    const wsUrl = `${WS_BASE}/ws/chat`;
    
    try {
        chatWs = new WebSocket(wsUrl);
        
        chatWs.onopen = () => {
            console.log('Chat WebSocket connected');
            initializeChatSession();
        };
        
        chatWs.onmessage = (event) => handleChatMessage(event);
        chatWs.onerror = (error) => console.error('Chat WebSocket error:', error);
        chatWs.onclose = () => {
            console.log('Chat WebSocket closed');
            setTimeout(connectChatWebSocket, 3000); // Reconnect after 3s
        };
    } catch (error) {
        console.error('Failed to connect chat WebSocket:', error);
    }
}

function initializeChatSession() {
    const chatVoiceSelect = document.getElementById('chatVoiceSelect');
    const chatLanguageSelect = document.getElementById('chatLanguageSelect');
    const chatAutoPlay = document.getElementById('chatAutoPlay');
    
    const initMessage = {
        type: 'init',
        session_id: chatSessionId,
        config: {
            voice_mode: chatMode === 'voice',
            voice_id: chatVoiceSelect?.value || 'default',
            language: chatLanguageSelect?.value || 'en',
            system_prompt: 'You are a helpful AI assistant. Be concise and friendly.'
        }
    };
    
    sendChatWsMessage(initMessage);
}

function handleChatMessage(event) {
    try {
        const data = JSON.parse(event.data);
        console.log('Chat message:', data.type);
        
        switch (data.type) {
            case 'session_init':
                chatSessionId = data.session_id;
                break;
            case 'transcription':
                handleChatTranscription(data);
                break;
            case 'llm_chunk':
                handleChatLLMChunk(data);
                break;
            case 'llm_complete':
                handleChatLLMComplete(data);
                break;
            case 'status':
                updateChatStatus(data.message || data.status);
                break;
            case 'error':
                showChatError(data.message);
                break;
        }
    } catch (error) {
        console.error('Error handling chat message:', error);
    }
}

function handleChatTranscription(data) {
    const transcript = document.getElementById('chatVoiceTranscript');
    if (transcript) {
        transcript.textContent = data.text;
        transcript.classList.add('active');
        
        if (data.is_final) {
            addChatMessage('user', data.text, 'voice');
            transcript.classList.remove('active');
        }
    }
}

function handleChatLLMChunk(data) {
    if (data.chunk_index === 0) {
        currentAssistantMessage = addChatTypingIndicator();
    }
    
    if (currentAssistantMessage) {
        const bubble = currentAssistantMessage.querySelector('.chat-bubble');
        if (bubble) {
            if (data.chunk_index === 0) {
                bubble.textContent = data.content;
            } else {
                bubble.textContent += data.content;
            }
            scrollChatToBottom();
        }
    }
}

function handleChatLLMComplete(data) {
    if (currentAssistantMessage) {
        currentAssistantMessage.classList.remove('typing');
        currentAssistantMessage = null;
    }
    updateChatStatus('');
}

function switchChatMode(mode) {
    chatMode = mode;
    
    const textModeBtn = document.getElementById('chatTextModeBtn');
    const voiceModeBtn = document.getElementById('chatVoiceModeBtn');
    const textInput = document.getElementById('chatTextInput');
    const voiceInput = document.getElementById('chatVoiceInput');
    
    if (mode === 'text') {
        textModeBtn.classList.add('active');
        voiceModeBtn.classList.remove('active');
        textInput.classList.add('active');
        voiceInput.classList.remove('active');
    } else {
        textModeBtn.classList.remove('active');
        voiceModeBtn.classList.add('active');
        textInput.classList.remove('active');
        voiceInput.classList.add('active');
    }
    
    sendChatWsMessage({
        type: 'mode_switch',
        mode: mode
    });
}

function sendChatMessage() {
    const input = document.getElementById('chatMessageInput');
    const content = input.value.trim();
    
    if (!content) return;
    
    addChatMessage('user', content, 'text');
    
    sendChatWsMessage({
        type: 'message',
        content: content,
        mode: 'text'
    });
    
    input.value = '';
    updateChatCharCount();
    updateChatStatus('Generating response...');
}

async function toggleChatRecording() {
    if (chatIsRecording) {
        stopChatRecording();
    } else {
        await startChatRecording();
    }
}

async function startChatRecording() {
    try {
        const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
        chatMediaRecorder = new MediaRecorder(stream);
        chatAudioChunks = [];
        
        chatMediaRecorder.ondataavailable = (event) => {
            if (event.data.size > 0) {
                chatAudioChunks.push(event.data);
            }
        };
        
        chatMediaRecorder.onstop = () => sendChatVoiceMessage();
        chatMediaRecorder.start(100);
        chatIsRecording = true;
        
        const recordBtn = document.getElementById('chatRecordBtn');
        recordBtn.classList.add('recording');
        recordBtn.querySelector('.record-status').textContent = 'Recording... (click to stop)';
        
    } catch (error) {
        console.error('Error starting recording:', error);
        showChatError('Microphone access denied');
    }
}

function stopChatRecording() {
    if (chatMediaRecorder && chatIsRecording) {
        chatMediaRecorder.stop();
        chatMediaRecorder.stream.getTracks().forEach(track => track.stop());
        chatIsRecording = false;
        
        const recordBtn = document.getElementById('chatRecordBtn');
        recordBtn.classList.remove('recording');
        recordBtn.querySelector('.record-status').textContent = 'Click to speak';
    }
}

async function sendChatVoiceMessage() {
    if (chatAudioChunks.length === 0) return;
    
    const audioBlob = new Blob(chatAudioChunks, { type: 'audio/webm' });
    const arrayBuffer = await audioBlob.arrayBuffer();
    const audioData = new Uint8Array(arrayBuffer);
    const base64Audio = btoa(String.fromCharCode(...audioData));
    
    sendChatWsMessage({
        type: 'voice_chunk',
        data: base64Audio,
        sample_rate: 16000
    });
    
    sendChatWsMessage({ type: 'voice_end' });
    
    chatAudioChunks = [];
    updateChatStatus('Transcribing...');
}

function addChatMessage(role, content, mode = 'text') {
    const messagesContainer = document.getElementById('chatMessages');
    const welcomeMsg = messagesContainer.querySelector('.welcome-message');
    if (welcomeMsg) welcomeMsg.remove();
    
    const messageDiv = document.createElement('div');
    messageDiv.className = `chat-message ${role}`;
    
    const avatar = document.createElement('div');
    avatar.className = 'chat-avatar';
    avatar.textContent = role === 'user' ? '👤' : '🤖';
    
    const bubble = document.createElement('div');
    bubble.className = 'chat-bubble';
    bubble.textContent = content;
    
    const meta = document.createElement('div');
    meta.className = 'chat-meta';
    meta.textContent = new Date().toLocaleTimeString() + (mode === 'voice' ? ' 🎤' : ' 💬');
    
    messageDiv.appendChild(avatar);
    messageDiv.appendChild(bubble);
    bubble.appendChild(meta);
    
    messagesContainer.appendChild(messageDiv);
    scrollChatToBottom();
}

function addChatTypingIndicator() {
    const messagesContainer = document.getElementById('chatMessages');
    
    const messageDiv = document.createElement('div');
    messageDiv.className = 'chat-message assistant typing';
    
    const avatar = document.createElement('div');
    avatar.className = 'chat-avatar';
    avatar.textContent = '🤖';
    
    const bubble = document.createElement('div');
    bubble.className = 'chat-bubble';
    
    const typingDiv = document.createElement('div');
    typingDiv.className = 'typing-indicator';
    typingDiv.innerHTML = '<div class="typing-dot"></div><div class="typing-dot"></div><div class="typing-dot"></div>';
    
    bubble.appendChild(typingDiv);
    messageDiv.appendChild(avatar);
    messageDiv.appendChild(bubble);
    
    messagesContainer.appendChild(messageDiv);
    scrollChatToBottom();
    
    return messageDiv;
}

function clearChatHistory() {
    if (confirm('Clear chat history?')) {
        sendChatWsMessage({ type: 'clear_history' });
        const messagesContainer = document.getElementById('chatMessages');
        messagesContainer.innerHTML = '<div class="welcome-message"><div class="welcome-icon">👋</div><p>Chat history cleared!</p></div>';
    }
}

function updateChatCharCount() {
    const input = document.getElementById('chatMessageInput');
    const counter = document.getElementById('chatCharCount');
    if (input && counter) {
        counter.textContent = input.value.length;
    }
}

function scrollChatToBottom() {
    const container = document.getElementById('chatMessages');
    if (container) {
        container.scrollTop = container.scrollHeight;
    }
}

function updateChatStatus(message) {
    const statusDiv = document.getElementById('chatStatus');
    if (statusDiv) {
        if (message) {
            statusDiv.textContent = message;
            statusDiv.className = 'status-message info';
            statusDiv.style.display = 'block';
        } else {
            statusDiv.style.display = 'none';
        }
    }
}

function showChatError(message) {
    const statusDiv = document.getElementById('chatStatus');
    if (statusDiv) {
        statusDiv.textContent = message;
        statusDiv.className = 'status-message error';
        statusDiv.style.display = 'block';
    }
}

function sendChatWsMessage(message) {
    if (chatWs && chatWs.readyState === WebSocket.OPEN) {
        chatWs.send(JSON.stringify(message));
    }
}



// Made with Bob
