// Chat Client for LLM-based Chat with Voice/Text Modes

class ChatClient {
    constructor() {
        this.ws = null;
        this.sessionId = null;
        this.mode = 'text'; // 'text' or 'voice'
        this.isConnected = false;
        this.isRecording = false;
        this.mediaRecorder = null;
        this.audioChunks = [];
        this.audioContext = null;
        this.audioPlayer = null;
        this.settings = {
            voiceId: 'default',
            language: 'en',
            systemPrompt: 'You are a helpful AI assistant. Be concise and friendly.',
            autoPlayVoice: true
        };
        
        this.init();
    }
    
    init() {
        // Load settings from localStorage
        this.loadSettings();
        
        // Initialize UI elements
        this.initializeElements();
        
        // Set up event listeners
        this.setupEventListeners();
        
        // Connect to WebSocket
        this.connect();
        
        // Load available voices
        this.loadVoices();
    }
    
    initializeElements() {
        // Status
        this.statusDot = document.getElementById('statusDot');
        this.statusText = document.getElementById('statusText');
        
        // Mode toggle
        this.textModeBtn = document.getElementById('textModeBtn');
        this.voiceModeBtn = document.getElementById('voiceModeBtn');
        
        // Messages
        this.messagesContainer = document.getElementById('messagesContainer');
        
        // Text input
        this.textInputArea = document.getElementById('textInputArea');
        this.messageInput = document.getElementById('messageInput');
        this.sendBtn = document.getElementById('sendBtn');
        this.charCount = document.getElementById('charCount');
        
        // Voice input
        this.voiceInputArea = document.getElementById('voiceInputArea');
        this.recordBtn = document.getElementById('recordBtn');
        this.voiceVisualizer = document.getElementById('voiceVisualizer');
        this.voiceTranscript = document.getElementById('voiceTranscript');
        
        // Controls
        this.clearHistoryBtn = document.getElementById('clearHistoryBtn');
        this.exportHistoryBtn = document.getElementById('exportHistoryBtn');
        
        // Settings
        this.settingsBtn = document.getElementById('settingsBtn');
        this.settingsModal = document.getElementById('settingsModal');
        this.closeSettingsBtn = document.getElementById('closeSettingsBtn');
        this.saveSettingsBtn = document.getElementById('saveSettingsBtn');
        this.voiceSelect = document.getElementById('voiceSelect');
        this.languageSelect = document.getElementById('languageSelect');
        this.systemPromptInput = document.getElementById('systemPrompt');
        this.autoPlayVoiceCheckbox = document.getElementById('autoPlayVoice');
        
        // Loading
        this.loadingOverlay = document.getElementById('loadingOverlay');
        this.loadingText = document.getElementById('loadingText');
        
        // Audio player
        this.audioPlayer = document.getElementById('audioPlayer');
    }
    
    setupEventListeners() {
        // Mode toggle
        this.textModeBtn.addEventListener('click', () => this.switchMode('text'));
        this.voiceModeBtn.addEventListener('click', () => this.switchMode('voice'));
        
        // Text input
        this.messageInput.addEventListener('input', () => this.updateCharCount());
        this.messageInput.addEventListener('keydown', (e) => {
            if (e.key === 'Enter' && !e.shiftKey) {
                e.preventDefault();
                this.sendTextMessage();
            }
        });
        this.sendBtn.addEventListener('click', () => this.sendTextMessage());
        
        // Voice input
        this.recordBtn.addEventListener('click', () => this.toggleRecording());
        
        // Controls
        this.clearHistoryBtn.addEventListener('click', () => this.clearHistory());
        this.exportHistoryBtn.addEventListener('click', () => this.exportHistory());
        
        // Settings
        this.settingsBtn.addEventListener('click', () => this.openSettings());
        this.closeSettingsBtn.addEventListener('click', () => this.closeSettings());
        this.saveSettingsBtn.addEventListener('click', () => this.saveSettings());
        
        // Close modal on outside click
        this.settingsModal.addEventListener('click', (e) => {
            if (e.target === this.settingsModal) {
                this.closeSettings();
            }
        });
    }
    
    connect() {
        const protocol = window.location.protocol === 'https:' ? 'wss:' : 'ws:';
        const wsUrl = `${protocol}//${window.location.host}/ws/chat`;
        
        this.updateStatus('connecting', 'Connecting...');
        
        try {
            this.ws = new WebSocket(wsUrl);
            
            this.ws.onopen = () => this.handleOpen();
            this.ws.onmessage = (event) => this.handleMessage(event);
            this.ws.onerror = (error) => this.handleError(error);
            this.ws.onclose = () => this.handleClose();
            
        } catch (error) {
            console.error('WebSocket connection error:', error);
            this.updateStatus('error', 'Connection failed');
        }
    }
    
    handleOpen() {
        console.log('WebSocket connected');
        this.isConnected = true;
        this.updateStatus('connected', 'Connected');
        
        // Initialize session
        this.initializeSession();
    }
    
    initializeSession() {
        const initMessage = {
            type: 'init',
            session_id: this.sessionId,
            config: {
                voice_mode: this.mode === 'voice',
                voice_id: this.settings.voiceId,
                language: this.settings.language,
                system_prompt: this.settings.systemPrompt
            }
        };
        
        this.send(initMessage);
    }
    
    handleMessage(event) {
        try {
            const data = JSON.parse(event.data);
            console.log('Received:', data.type, data);
            
            switch (data.type) {
                case 'session_init':
                    this.handleSessionInit(data);
                    break;
                case 'message_received':
                    // Message acknowledged
                    break;
                case 'transcription':
                    this.handleTranscription(data);
                    break;
                case 'llm_chunk':
                    this.handleLLMChunk(data);
                    break;
                case 'llm_complete':
                    this.handleLLMComplete(data);
                    break;
                case 'audio_chunk':
                    this.handleAudioChunk(data);
                    break;
                case 'audio_complete':
                    this.handleAudioComplete(data);
                    break;
                case 'status':
                    this.handleStatusUpdate(data);
                    break;
                case 'mode_switched':
                    this.handleModeSwitched(data);
                    break;
                case 'history_cleared':
                    this.handleHistoryCleared(data);
                    break;
                case 'history_export':
                    this.handleHistoryExport(data);
                    break;
                case 'error':
                    this.handleErrorMessage(data);
                    break;
                default:
                    console.warn('Unknown message type:', data.type);
            }
        } catch (error) {
            console.error('Error handling message:', error);
        }
    }
    
    handleSessionInit(data) {
        this.sessionId = data.session_id;
        console.log('Session initialized:', this.sessionId);
        
        // Load history if available
        if (data.history && data.history.length > 0) {
            this.clearMessages();
            data.history.forEach(msg => {
                this.addMessage(msg.role, msg.content, msg.mode);
            });
        }
    }
    
    handleTranscription(data) {
        this.voiceTranscript.textContent = data.text;
        this.voiceTranscript.classList.add('active');
        
        if (data.is_final) {
            // Add user message
            this.addMessage('user', data.text, 'voice');
            this.voiceTranscript.classList.remove('active');
        }
    }
    
    handleLLMChunk(data) {
        if (data.chunk_index === 0) {
            // Start new assistant message
            this.startAssistantMessage();
        }
        
        // Append chunk to current message
        this.appendToAssistantMessage(data.content);
    }
    
    handleLLMComplete(data) {
        this.completeAssistantMessage();
        this.hideLoading();
    }
    
    handleAudioChunk(data) {
        // Decode base64 audio data
        const audioData = atob(data.data);
        const audioArray = new Uint8Array(audioData.length);
        for (let i = 0; i < audioData.length; i++) {
            audioArray[i] = audioData.charCodeAt(i);
        }
        
        // Store for playback
        if (!this.audioChunks) {
            this.audioChunks = [];
        }
        this.audioChunks.push(audioArray);
    }
    
    handleAudioComplete(data) {
        if (this.settings.autoPlayVoice && this.audioChunks.length > 0) {
            this.playAudioChunks();
        }
        this.audioChunks = [];
    }
    
    handleStatusUpdate(data) {
        this.showLoading(data.message || data.status);
        
        if (data.status === 'recording') {
            this.voiceVisualizer.classList.add('active');
        } else if (data.status === 'complete') {
            this.hideLoading();
            this.voiceVisualizer.classList.remove('active');
        }
    }
    
    handleModeSwitched(data) {
        console.log('Mode switched to:', data.mode);
    }
    
    handleHistoryCleared(data) {
        this.clearMessages();
        this.showNotification(`Cleared ${data.messages_cleared} messages`);
    }
    
    handleHistoryExport(data) {
        const blob = new Blob([data.data], { type: 'application/json' });
        const url = URL.createObjectURL(blob);
        const a = document.createElement('a');
        a.href = url;
        a.download = `chat-history-${this.sessionId}.json`;
        a.click();
        URL.revokeObjectURL(url);
    }
    
    handleErrorMessage(data) {
        console.error('Error from server:', data.code, data.message);
        this.showNotification(`Error: ${data.message}`, 'error');
        this.hideLoading();
    }
    
    handleError(error) {
        console.error('WebSocket error:', error);
        this.updateStatus('error', 'Connection error');
    }
    
    handleClose() {
        console.log('WebSocket closed');
        this.isConnected = false;
        this.updateStatus('disconnected', 'Disconnected');
        
        // Attempt to reconnect after 3 seconds
        setTimeout(() => {
            if (!this.isConnected) {
                this.connect();
            }
        }, 3000);
    }
    
    send(message) {
        if (this.ws && this.ws.readyState === WebSocket.OPEN) {
            this.ws.send(JSON.stringify(message));
        } else {
            console.error('WebSocket not connected');
            this.showNotification('Not connected to server', 'error');
        }
    }
    
    switchMode(mode) {
        if (this.mode === mode) return;
        
        this.mode = mode;
        
        // Update UI
        if (mode === 'text') {
            this.textModeBtn.classList.add('active');
            this.voiceModeBtn.classList.remove('active');
            this.textInputArea.classList.add('active');
            this.voiceInputArea.classList.remove('active');
        } else {
            this.textModeBtn.classList.remove('active');
            this.voiceModeBtn.classList.add('active');
            this.textInputArea.classList.remove('active');
            this.voiceInputArea.classList.add('active');
        }
        
        // Notify server
        this.send({
            type: 'mode_switch',
            mode: mode
        });
    }
    
    sendTextMessage() {
        const content = this.messageInput.value.trim();
        if (!content) return;
        
        // Add user message to UI
        this.addMessage('user', content, 'text');
        
        // Send to server
        this.send({
            type: 'message',
            content: content,
            mode: 'text'
        });
        
        // Clear input
        this.messageInput.value = '';
        this.updateCharCount();
        
        // Show loading
        this.showLoading('Generating response...');
    }
    
    async toggleRecording() {
        if (this.isRecording) {
            this.stopRecording();
        } else {
            await this.startRecording();
        }
    }
    
    async startRecording() {
        try {
            const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
            
            this.mediaRecorder = new MediaRecorder(stream);
            this.audioChunks = [];
            
            this.mediaRecorder.ondataavailable = (event) => {
                if (event.data.size > 0) {
                    this.audioChunks.push(event.data);
                }
            };
            
            this.mediaRecorder.onstop = () => {
                this.sendVoiceMessage();
            };
            
            this.mediaRecorder.start(100); // Collect data every 100ms
            this.isRecording = true;
            
            // Update UI
            this.recordBtn.classList.add('recording');
            this.recordBtn.querySelector('.record-status').textContent = 'Recording... (click to stop)';
            this.voiceVisualizer.classList.add('active');
            
        } catch (error) {
            console.error('Error starting recording:', error);
            this.showNotification('Microphone access denied', 'error');
        }
    }
    
    stopRecording() {
        if (this.mediaRecorder && this.isRecording) {
            this.mediaRecorder.stop();
            this.mediaRecorder.stream.getTracks().forEach(track => track.stop());
            this.isRecording = false;
            
            // Update UI
            this.recordBtn.classList.remove('recording');
            this.recordBtn.querySelector('.record-status').textContent = 'Click to speak';
            this.voiceVisualizer.classList.remove('active');
        }
    }
    
    async sendVoiceMessage() {
        if (this.audioChunks.length === 0) return;
        
        // Convert audio chunks to blob
        const audioBlob = new Blob(this.audioChunks, { type: 'audio/webm' });
        
        // Convert to PCM and send
        const arrayBuffer = await audioBlob.arrayBuffer();
        const audioData = new Uint8Array(arrayBuffer);
        const base64Audio = btoa(String.fromCharCode(...audioData));
        
        // Send voice end signal
        this.send({
            type: 'voice_chunk',
            data: base64Audio,
            sample_rate: 16000
        });
        
        this.send({
            type: 'voice_end'
        });
        
        this.audioChunks = [];
        this.showLoading('Transcribing...');
    }
    
    playAudioChunks() {
        // Combine all audio chunks
        const totalLength = this.audioChunks.reduce((sum, chunk) => sum + chunk.length, 0);
        const combined = new Uint8Array(totalLength);
        let offset = 0;
        
        for (const chunk of this.audioChunks) {
            combined.set(chunk, offset);
            offset += chunk.length;
        }
        
        // Create WAV blob
        const wavBlob = this.createWavBlob(combined, 24000);
        const url = URL.createObjectURL(wavBlob);
        
        this.audioPlayer.src = url;
        this.audioPlayer.play();
        
        this.audioPlayer.onended = () => {
            URL.revokeObjectURL(url);
        };
    }
    
    createWavBlob(pcmData, sampleRate) {
        const numChannels = 1;
        const bitsPerSample = 16;
        const bytesPerSample = bitsPerSample / 8;
        const blockAlign = numChannels * bytesPerSample;
        const byteRate = sampleRate * blockAlign;
        const dataSize = pcmData.length;
        const fileSize = 36 + dataSize;
        
        const header = new ArrayBuffer(44);
        const view = new DataView(header);
        
        // "RIFF" chunk descriptor
        view.setUint32(0, 0x52494646, false); // "RIFF"
        view.setUint32(4, fileSize, true);
        view.setUint32(8, 0x57415645, false); // "WAVE"
        
        // "fmt " sub-chunk
        view.setUint32(12, 0x666d7420, false); // "fmt "
        view.setUint32(16, 16, true);
        view.setUint16(20, 1, true); // PCM
        view.setUint16(22, numChannels, true);
        view.setUint32(24, sampleRate, true);
        view.setUint32(28, byteRate, true);
        view.setUint16(32, blockAlign, true);
        view.setUint16(34, bitsPerSample, true);
        
        // "data" sub-chunk
        view.setUint32(36, 0x64617461, false); // "data"
        view.setUint32(40, dataSize, true);
        
        const wavData = new Uint8Array(44 + dataSize);
        wavData.set(new Uint8Array(header), 0);
        wavData.set(pcmData, 44);
        
        return new Blob([wavData], { type: 'audio/wav' });
    }
    
    addMessage(role, content, mode = 'text') {
        // Remove welcome message if present
        const welcomeMsg = this.messagesContainer.querySelector('.welcome-message');
        if (welcomeMsg) {
            welcomeMsg.remove();
        }
        
        const messageDiv = document.createElement('div');
        messageDiv.className = `message ${role}`;
        
        const avatar = document.createElement('div');
        avatar.className = 'message-avatar';
        avatar.textContent = role === 'user' ? '👤' : '🤖';
        
        const contentDiv = document.createElement('div');
        contentDiv.className = 'message-content';
        
        const bubble = document.createElement('div');
        bubble.className = 'message-bubble';
        bubble.textContent = content;
        
        const meta = document.createElement('div');
        meta.className = 'message-meta';
        
        const time = document.createElement('span');
        time.className = 'message-time';
        time.textContent = new Date().toLocaleTimeString();
        
        const modeSpan = document.createElement('span');
        modeSpan.className = 'message-mode';
        modeSpan.textContent = mode === 'voice' ? '🎤 Voice' : '💬 Text';
        
        meta.appendChild(time);
        meta.appendChild(modeSpan);
        
        contentDiv.appendChild(bubble);
        contentDiv.appendChild(meta);
        
        messageDiv.appendChild(avatar);
        messageDiv.appendChild(contentDiv);
        
        this.messagesContainer.appendChild(messageDiv);
        this.scrollToBottom();
    }
    
    startAssistantMessage() {
        this.currentAssistantMessage = this.addTypingIndicator();
    }
    
    appendToAssistantMessage(text) {
        if (this.currentAssistantMessage) {
            const bubble = this.currentAssistantMessage.querySelector('.message-bubble');
            if (bubble) {
                bubble.textContent += text;
                this.scrollToBottom();
            }
        }
    }
    
    completeAssistantMessage() {
        if (this.currentAssistantMessage) {
            this.currentAssistantMessage.classList.remove('typing');
            this.currentAssistantMessage = null;
        }
    }
    
    addTypingIndicator() {
        const messageDiv = document.createElement('div');
        messageDiv.className = 'message assistant typing';
        
        const avatar = document.createElement('div');
        avatar.className = 'message-avatar';
        avatar.textContent = '🤖';
        
        const contentDiv = document.createElement('div');
        contentDiv.className = 'message-content';
        
        const bubble = document.createElement('div');
        bubble.className = 'message-bubble';
        bubble.textContent = '';
        
        contentDiv.appendChild(bubble);
        messageDiv.appendChild(avatar);
        messageDiv.appendChild(contentDiv);
        
        this.messagesContainer.appendChild(messageDiv);
        this.scrollToBottom();
        
        return messageDiv;
    }
    
    clearMessages() {
        this.messagesContainer.innerHTML = '';
    }
    
    clearHistory() {
        if (confirm('Are you sure you want to clear the chat history?')) {
            this.send({ type: 'clear_history' });
        }
    }
    
    exportHistory() {
        this.send({
            type: 'export_history',
            format: 'json'
        });
    }
    
    updateCharCount() {
        const count = this.messageInput.value.length;
        this.charCount.textContent = `${count} / 5000`;
        
        if (count > 4500) {
            this.charCount.style.color = 'var(--danger-color)';
        } else {
            this.charCount.style.color = 'var(--text-secondary)';
        }
    }
    
    scrollToBottom() {
        this.messagesContainer.scrollTop = this.messagesContainer.scrollHeight;
    }
    
    updateStatus(status, text) {
        this.statusText.textContent = text;
        this.statusDot.className = 'status-dot';
        
        if (status === 'connected') {
            this.statusDot.classList.add('connected');
        } else if (status === 'error' || status === 'disconnected') {
            this.statusDot.classList.add('error');
        }
    }
    
    showLoading(text = 'Processing...') {
        this.loadingText.textContent = text;
        this.loadingOverlay.classList.add('active');
    }
    
    hideLoading() {
        this.loadingOverlay.classList.remove('active');
    }
    
    showNotification(message, type = 'info') {
        // Simple notification (could be enhanced with a toast library)
        alert(message);
    }
    
    async loadVoices() {
        try {
            const response = await fetch('/api/voices');
            const data = await response.json();
            
            this.voiceSelect.innerHTML = '';
            data.voices.forEach(voice => {
                const option = document.createElement('option');
                option.value = voice.voice_id;
                option.textContent = voice.description || voice.voice_id;
                this.voiceSelect.appendChild(option);
            });
            
            this.voiceSelect.value = this.settings.voiceId;
            
        } catch (error) {
            console.error('Error loading voices:', error);
        }
    }
    
    openSettings() {
        // Populate settings
        this.voiceSelect.value = this.settings.voiceId;
        this.languageSelect.value = this.settings.language;
        this.systemPromptInput.value = this.settings.systemPrompt;
        this.autoPlayVoiceCheckbox.checked = this.settings.autoPlayVoice;
        
        this.settingsModal.classList.add('active');
    }
    
    closeSettings() {
        this.settingsModal.classList.remove('active');
    }
    
    saveSettings() {
        this.settings.voiceId = this.voiceSelect.value;
        this.settings.language = this.languageSelect.value;
        this.settings.systemPrompt = this.systemPromptInput.value;
        this.settings.autoPlayVoice = this.autoPlayVoiceCheckbox.checked;
        
        // Save to localStorage
        localStorage.setItem('chatSettings', JSON.stringify(this.settings));
        
        this.closeSettings();
        this.showNotification('Settings saved!');
    }
    
    loadSettings() {
        const saved = localStorage.getItem('chatSettings');
        if (saved) {
            try {
                this.settings = { ...this.settings, ...JSON.parse(saved) };
            } catch (error) {
                console.error('Error loading settings:', error);
            }
        }
    }
}

// Initialize chat client when DOM is ready
document.addEventListener('DOMContentLoaded', () => {
    window.chatClient = new ChatClient();
});

// Made with Bob
