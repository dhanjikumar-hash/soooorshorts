// Viral Clips Studio — Frontend Logic

let currentJobId   = null;
let statusInterval = null;
let startTime      = null;
let timerInterval  = null;
let uploadedPath   = '';

// ── Init ──────────────────────────────────────────────────────
document.addEventListener('DOMContentLoaded', () => {
    const fileInput = document.getElementById('videoFile');
    const fileDrop  = document.getElementById('fileDrop');

    fileDrop.addEventListener('click', () => fileInput.click());
    fileInput.addEventListener('change', handleFileUpload);

    fileDrop.addEventListener('dragover', e => {
        e.preventDefault();
        fileDrop.style.borderColor = 'var(--accent)';
    });
    fileDrop.addEventListener('dragleave', () => {
        fileDrop.style.borderColor = '';
    });
    fileDrop.addEventListener('drop', e => {
        e.preventDefault();
        fileDrop.style.borderColor = '';
        const file = e.dataTransfer.files[0];
        if (file) {
            fileInput.files = e.dataTransfer.files;
            handleFileUpload({ target: fileInput });
        }
    });

    // Color picker hex display
    document.getElementById('textColor').addEventListener('input', (e) => {
        document.getElementById('textColorHex').textContent = e.target.value;
        updatePreview();
    });
    document.getElementById('strokeColor').addEventListener('input', (e) => {
        document.getElementById('strokeColorHex').textContent = e.target.value;
        updatePreview();
    });
    document.getElementById('shadowColor').addEventListener('input', (e) => {
        document.getElementById('shadowColorHex').textContent = e.target.value;
        updatePreview();
    });

    // Initial preview (hidden by default)
    // updatePreview();

    // Restore state from localStorage
    restoreState();

    // System check removed from auto-load - user can click button to check manually
});

// ── State Management ──────────────────────────────────────────
function saveState() {
    const state = {
        currentJobId,
        uploadedPath,
        formData: {
            videoUrl: document.getElementById('videoUrl').value,
            quality: document.getElementById('quality').value,
            numClips: document.getElementById('numClips').value,
            minScore: document.getElementById('minScore').value,
            subtitleStyle: document.getElementById('subtitleStyle').value,
            outputFormat: document.getElementById('outputFormat').value,
            aspectRatio: document.getElementById('aspectRatio').value,
            addSubtitles: document.getElementById('addSubtitles').checked,
            aiProvider: document.getElementById('aiProvider').value,
            language: document.getElementById('language').value,
            subtitleFont: document.getElementById('subtitleFont').value,
            textColor: document.getElementById('textColor').value,
            strokeColor: document.getElementById('strokeColor').value,
            shadowColor: document.getElementById('shadowColor').value,
            fontSize: document.getElementById('fontSize').value,
            strokeWidth: document.getElementById('strokeWidth').value,
            textShadow: document.getElementById('textShadow').value,
            maxWords: document.getElementById('maxWords').value,
            subtitlePosition: document.getElementById('subtitlePosition').value,
        },
        timestamp: Date.now()
    };
    localStorage.setItem('viralClipsState', JSON.stringify(state));
}

function restoreState() {
    try {
        const saved = localStorage.getItem('viralClipsState');
        if (!saved) return;

        const state = JSON.parse(saved);
        
        // Check if state is recent (within 1 hour)
        if (Date.now() - state.timestamp > 3600000) {
            localStorage.removeItem('viralClipsState');
            return;
        }

        // Restore form data
        if (state.formData) {
            document.getElementById('videoUrl').value = state.formData.videoUrl || '';
            document.getElementById('quality').value = state.formData.quality || '720p';
            document.getElementById('numClips').value = state.formData.numClips || 5;
            document.getElementById('minScore').value = state.formData.minScore || 6.0;
            document.getElementById('scoreDisplay').textContent = parseFloat(state.formData.minScore || 6.0).toFixed(1);
            document.getElementById('subtitleStyle').value = state.formData.subtitleStyle || 'Classic';
            document.getElementById('outputFormat').value = state.formData.outputFormat || 'vertical';
            document.getElementById('aspectRatio').value = state.formData.aspectRatio || '9:16';
            document.getElementById('addSubtitles').checked = state.formData.addSubtitles !== false;
            document.getElementById('aiProvider').value = state.formData.aiProvider || 'ollama';
            document.getElementById('language').value = state.formData.language || 'auto';
            document.getElementById('subtitleFont').value = state.formData.subtitleFont || 'Arial Bold';
            document.getElementById('textColor').value = state.formData.textColor || '#ffffff';
            document.getElementById('strokeColor').value = state.formData.strokeColor || '#000000';
            document.getElementById('shadowColor').value = state.formData.shadowColor || '#000000';
            document.getElementById('fontSize').value = state.formData.fontSize || 120;
            document.getElementById('strokeWidth').value = state.formData.strokeWidth || 8;
            document.getElementById('textShadow').value = state.formData.textShadow || 8;
            document.getElementById('maxWords').value = state.formData.maxWords || 2;
            document.getElementById('subtitlePosition').value = state.formData.subtitlePosition || 70;
            document.getElementById('fontSizeDisplay').textContent = state.formData.fontSize || 120;
            document.getElementById('strokeWidthDisplay').textContent = state.formData.strokeWidth || 8;
            document.getElementById('shadowDisplay').textContent = state.formData.textShadow || 8;
            document.getElementById('wordsDisplay').textContent = state.formData.maxWords || 2;
            document.getElementById('positionDisplay').textContent = (state.formData.subtitlePosition || 70) + '%';
            document.getElementById('textColorHex').textContent = state.formData.textColor || '#ffffff';
            document.getElementById('strokeColorHex').textContent = state.formData.strokeColor || '#000000';
            document.getElementById('shadowColorHex').textContent = state.formData.shadowColor || '#000000';
            
            // Update format buttons
            setFormat(state.formData.outputFormat || 'vertical');
        }

        // Restore job if it was processing
        if (state.currentJobId) {
            currentJobId = state.currentJobId;
            uploadedPath = state.uploadedPath || '';
            
            // Check job status
            fetch('/api/status/' + currentJobId)
                .then(res => res.json())
                .then(data => {
                    if (data.status === 'completed') {
                        // Show results
                        showResults(data.result, data.ready_clips, data.video_file);
                    } else if (data.status === 'error') {
                        // Show error
                        showStatus('Previous job failed: ' + data.error, 'error');
                        localStorage.removeItem('viralClipsState');
                    } else {
                        // Resume polling
                        showProgressPanel();
                        setProcessing(true);
                        startPolling();
                        showStatus('Resuming previous job...', 'info');
                    }
                })
                .catch(() => {
                    localStorage.removeItem('viralClipsState');
                });
        }
    } catch (err) {
        console.error('Failed to restore state:', err);
        localStorage.removeItem('viralClipsState');
    }
}

// ── Source Tabs ───────────────────────────────────────────────
function switchSource(type, btn) {
    document.querySelectorAll('.source-tab').forEach(t => t.classList.remove('active'));
    btn.classList.add('active');
    document.getElementById('sourceUrl').classList.toggle('d-none', type !== 'url');
    document.getElementById('sourceFile').classList.toggle('d-none', type !== 'file');
}

// ── Format Toggle ─────────────────────────────────────────────
function setFormat(fmt) {
    document.getElementById('outputFormat').value = fmt;
    const fmtVertical = document.getElementById('fmtVertical');
    const fmtHorizontal = document.getElementById('fmtHorizontal');
    if (fmtVertical) fmtVertical.classList.toggle('active', fmt === 'vertical');
    if (fmtHorizontal) fmtHorizontal.classList.toggle('active', fmt === 'horizontal');
}

function updateFormatFromAspect() {
    const aspectRatio = document.getElementById('aspectRatio').value;
    // Set output format based on aspect ratio
    if (aspectRatio === '16:9') {
        document.getElementById('outputFormat').value = 'horizontal';
    } else {
        document.getElementById('outputFormat').value = 'vertical';
    }
    // Update preview
    updatePreview();
}

// ── Toggle Preview ────────────────────────────────────────────
function togglePreview() {
    const preview = document.getElementById('subtitlePreview');
    const icon = document.getElementById('previewToggleIcon');
    
    if (preview.classList.contains('d-none')) {
        preview.classList.remove('d-none');
        icon.style.transform = 'rotate(180deg)';
        updatePreview();
    } else {
        preview.classList.add('d-none');
        icon.style.transform = 'rotate(0deg)';
    }
}

// ── Apply Theme ───────────────────────────────────────────────
function applyThemeFromDropdown() {
    const theme = document.getElementById('themePreset').value;
    if (!theme) return; // Custom selected
    applyTheme(theme);
}

function applyTheme(theme) {
    const themes = {
        classic: {
            font: 'Arial Bold',
            textColor: '#ffffff',
            strokeColor: '#000000',
            shadowColor: '#000000',
            fontSize: 120,
            strokeWidth: 8,
            textShadow: 12
        },
        yellow: {
            font: 'Impact',
            textColor: '#ffff00',
            strokeColor: '#000000',
            shadowColor: '#000000',
            fontSize: 130,
            strokeWidth: 10,
            textShadow: 18
        },
        neon: {
            font: 'Futura Bold',
            textColor: '#00ffff',
            strokeColor: '#ff00ff',
            shadowColor: '#ff00ff',
            fontSize: 115,
            strokeWidth: 8,
            textShadow: 24
        },
        fire: {
            font: 'Impact',
            textColor: '#ff6600',
            strokeColor: '#ff0000',
            shadowColor: '#ff0000',
            fontSize: 130,
            strokeWidth: 9,
            textShadow: 20
        },
        ocean: {
            font: 'Montserrat Bold',
            textColor: '#00ccff',
            strokeColor: '#0066cc',
            shadowColor: '#0066cc',
            fontSize: 120,
            strokeWidth: 8,
            textShadow: 16
        },
        gold: {
            font: 'Bebas Neue',
            textColor: '#ffd700',
            strokeColor: '#8b4513',
            shadowColor: '#8b4513',
            fontSize: 140,
            strokeWidth: 10,
            textShadow: 22
        }
    };
    
    const t = themes[theme];
    if (!t) return;
    
    document.getElementById('subtitleFont').value = t.font;
    document.getElementById('textColor').value = t.textColor;
    document.getElementById('strokeColor').value = t.strokeColor;
    document.getElementById('shadowColor').value = t.shadowColor;
    document.getElementById('fontSize').value = t.fontSize;
    document.getElementById('strokeWidth').value = t.strokeWidth;
    document.getElementById('textShadow').value = t.textShadow;
    
    document.getElementById('textColorHex').textContent = t.textColor;
    document.getElementById('strokeColorHex').textContent = t.strokeColor;
    document.getElementById('shadowColorHex').textContent = t.shadowColor;
    document.getElementById('fontSizeDisplay').textContent = t.fontSize;
    document.getElementById('strokeWidthDisplay').textContent = t.strokeWidth;
    document.getElementById('shadowDisplay').textContent = t.textShadow;
    
    updatePreview();
}

// ── Subtitle Preview ──────────────────────────────────────────
function updatePreview() {
    const previewText = document.getElementById('previewText');
    const previewContainer = document.getElementById('subtitlePreview');
    const font = document.getElementById('subtitleFont').value;
    const textColor = document.getElementById('textColor').value;
    const strokeColor = document.getElementById('strokeColor').value;
    const shadowColor = document.getElementById('shadowColor').value;
    const fontSize = document.getElementById('fontSize').value;
    const strokeWidth = document.getElementById('strokeWidth').value;
    const textShadow = document.getElementById('textShadow').value;
    const subtitlePosition = document.getElementById('subtitlePosition').value;
    const maxWords = document.getElementById('maxWords').value;
    const aspectRatio = document.getElementById('aspectRatio').value;
    
    // Update aspect ratio
    previewContainer.setAttribute('data-aspect', aspectRatio);
    
    // Update text based on word count
    const sampleTexts = {
        1: 'VIRAL',
        2: 'VIRAL MOMENT',
        3: 'THIS IS VIRAL',
        4: 'THIS IS SO VIRAL',
        5: 'THIS IS SO VERY VIRAL'
    };
    previewText.textContent = sampleTexts[maxWords] || 'VIRAL MOMENT';
    
    // Map font names to web-safe alternatives
    const fontMap = {
        'Arial Bold': 'Arial, sans-serif',
        'Impact': 'Impact, sans-serif',
        'Helvetica Bold': 'Helvetica, Arial, sans-serif',
        'Futura Bold': 'Futura, sans-serif',
        'Montserrat Bold': 'Montserrat, sans-serif',
        'Bebas Neue': 'Bebas Neue, sans-serif',
        'Oswald Bold': 'Oswald, sans-serif',
    };
    
    const fontFamily = fontMap[font] || 'Arial, sans-serif';
    
    // Scale font size based on aspect ratio
    let scaleFactor = 0.17;
    if (aspectRatio === '16:9') scaleFactor = 0.13;
    if (aspectRatio === '1:1') scaleFactor = 0.15;
    if (aspectRatio === '4:5') scaleFactor = 0.16;
    
    const scaledSize = Math.round(fontSize * scaleFactor);
    const scaledStroke = Math.max(1, Math.round(strokeWidth * scaleFactor));
    const scaledShadow = Math.round(textShadow * scaleFactor * 0.5);
    
    // Convert hex to rgba for shadow
    const hexToRgba = (hex, alpha = 0.8) => {
        const r = parseInt(hex.slice(1, 3), 16);
        const g = parseInt(hex.slice(3, 5), 16);
        const b = parseInt(hex.slice(5, 7), 16);
        return `rgba(${r}, ${g}, ${b}, ${alpha})`;
    };
    
    // Update position (convert percentage to actual positioning)
    const position = subtitlePosition / 100;
    previewContainer.style.alignItems = position > 0.5 ? 'flex-end' : position < 0.3 ? 'flex-start' : 'center';
    
    previewText.style.fontFamily = fontFamily;
    previewText.style.fontSize = scaledSize + 'px';
    previewText.style.fontWeight = '900';
    previewText.style.color = textColor;
    previewText.style.webkitTextStroke = scaledStroke + 'px ' + strokeColor;
    previewText.style.textStroke = scaledStroke + 'px ' + strokeColor;
    previewText.style.paintOrder = 'stroke fill';
    
    // Shadow spreads from center with improved multi-layer effect
    if (scaledShadow > 0) {
        // Create multiple shadow layers for realistic spread
        const shadowLayers = [];
        
        // 1. Strong center shadow (no offset)
        shadowLayers.push(`0 0 ${scaledShadow * 0.3}px ${hexToRgba(shadowColor, 0.95)}`);
        
        // 2. Close spread
        shadowLayers.push(`0 ${scaledShadow * 0.3}px ${scaledShadow * 0.8}px ${hexToRgba(shadowColor, 0.8)}`);
        
        // 3. Medium spread
        shadowLayers.push(`0 ${scaledShadow * 0.6}px ${scaledShadow * 1.5}px ${hexToRgba(shadowColor, 0.6)}`);
        
        // 4. Wide spread
        shadowLayers.push(`0 ${scaledShadow}px ${scaledShadow * 2.5}px ${hexToRgba(shadowColor, 0.4)}`);
        
        // 5. Extra wide for large shadows
        if (scaledShadow > 10) {
            shadowLayers.push(`0 ${scaledShadow * 1.5}px ${scaledShadow * 3.5}px ${hexToRgba(shadowColor, 0.25)}`);
        }
        
        previewText.style.textShadow = shadowLayers.join(', ');
    } else {
        previewText.style.textShadow = 'none';
    }
}

// ── Number Input ──────────────────────────────────────────────
function adjustNum(id, delta) {
    const el  = document.getElementById(id);
    const min = parseInt(el.min) || 1;
    const max = parseInt(el.max) || 10;
    el.value  = Math.min(max, Math.max(min, parseInt(el.value) + delta));
}

// ── File Upload ───────────────────────────────────────────────
async function handleFileUpload(e) {
    const file = e.target.files[0];
    if (!file) return;

    if (file.size > 500 * 1024 * 1024) {
        showStatus('File must be under 500MB.', 'error');
        return;
    }

    showStatus('Uploading ' + file.name + '…');

    const fd = new FormData();
    fd.append('file', file);

    try {
        const res  = await fetch('/api/upload', { method: 'POST', body: fd });
        const data = await res.json();
        if (!res.ok) throw new Error(data.error);
        uploadedPath = data.path;
        showStatus('Uploaded: ' + data.filename + ' (' + data.size_mb + ' MB)', 'success');
        const span = document.querySelector('#fileDrop span');
        if (span) span.textContent = data.filename;
    } catch (err) {
        showStatus('Upload failed: ' + err.message, 'error');
    }
}

// ── Submit ────────────────────────────────────────────────────
async function handleSubmit() {
    const url      = document.getElementById('videoUrl').value.trim();
    const filePath = uploadedPath;

    if (!url && !filePath) {
        showStatus('Please provide a YouTube URL or upload a video file.', 'error');
        return;
    }
    if (url && !isYouTubeUrl(url)) {
        showStatus('Please enter a valid YouTube URL.', 'error');
        return;
    }

    const payload = {
        url,
        file_path:           filePath,
        quality:             document.getElementById('quality').value,
        num_clips:           parseInt(document.getElementById('numClips').value),
        min_score:           parseFloat(document.getElementById('minScore').value),
        subtitle_style:      document.getElementById('subtitleStyle').value,
        output_format:       document.getElementById('outputFormat').value,
        aspect_ratio:        document.getElementById('aspectRatio').value,
        add_subtitles:       document.getElementById('addSubtitles').checked,
        ai_provider:         document.getElementById('aiProvider').value,
        language:            document.getElementById('language').value,
        parallel_processing: document.getElementById('parallelProcessing').checked,
        // Custom subtitle settings
        subtitle_font:       document.getElementById('subtitleFont').value,
        text_color:          document.getElementById('textColor').value,
        stroke_color:        document.getElementById('strokeColor').value,
        shadow_color:        document.getElementById('shadowColor').value,
        font_size:           parseInt(document.getElementById('fontSize').value),
        stroke_width:        parseInt(document.getElementById('strokeWidth').value),
        text_shadow:         parseInt(document.getElementById('textShadow').value),
        max_words:           parseInt(document.getElementById('maxWords').value),
        subtitle_position:   parseFloat(document.getElementById('subtitlePosition').value) / 100,
    };

    try {
        setProcessing(true);
        showProgressPanel();

        const res  = await fetch('/api/process', {
            method:  'POST',
            headers: { 'Content-Type': 'application/json' },
            body:    JSON.stringify(payload),
        });
        const data = await res.json();
        if (!res.ok) throw new Error(data.error);

        currentJobId = data.job_id;
        saveState(); // Save state after job starts
        startPolling();
    } catch (err) {
        setProcessing(false);
        hideProgressPanel();
        showStatus('Error: ' + err.message, 'error');
    }
}

// ── Polling ───────────────────────────────────────────────────
function startPolling() {
    if (statusInterval) clearInterval(statusInterval);
    statusInterval = setInterval(poll, 1500);
}

async function poll() {
    if (!currentJobId) return;
    try {
        const res  = await fetch('/api/status/' + currentJobId);
        const data = await res.json();
        if (!res.ok) return;

        updateProgress(data);

        // Show streaming clips as they arrive
        if (data.ready_clips && data.ready_clips.length > 0) {
            console.log('📦 Ready clips received:', data.ready_clips.length, data.ready_clips);
            renderLiveClips(data.ready_clips);
        }

        // Show all analyzed moments
        if (data.all_moments && data.all_moments.length > 0) {
            console.log('📊 All moments received:', data.all_moments.length);
            renderAllMoments(data.all_moments);
        }

        if (data.status === 'completed') {
            stopPolling();
            setProcessing(false);
            hideProgressPanel();
            showResults(data.result, data.ready_clips, data.video_file);
            localStorage.removeItem('viralClipsState'); // Clear state on completion
        } else if (data.status === 'error') {
            stopPolling();
            setProcessing(false);
            hideProgressPanel();
            showStatus('Processing failed: ' + data.error, 'error');
            localStorage.removeItem('viralClipsState'); // Clear state on error
        } else {
            // Save state while processing
            saveState();
        }
    } catch (_) {}
}

function stopPolling() {
    clearInterval(statusInterval);
    statusInterval = null;
    stopTimer();
}

// ── Progress UI ───────────────────────────────────────────────
const PIPE_MAP = {
    downloading:  'downloading',
    transcribing: 'transcribing',
    analyzing:    'analyzing',
    extracting:   'extracting',
    subtitles:    'subtitles',
};

function updateProgress(data) {
    const pct = data.progress || 0;
    document.getElementById('progressFill').style.width = pct + '%';
    document.getElementById('progressPct').textContent  = pct + '%';
    document.getElementById('progressMsg').textContent  = data.message || '';

    const order  = ['downloading','transcribing','analyzing','extracting','subtitles'];
    const cur    = PIPE_MAP[data.status];
    const curIdx = order.indexOf(cur);

    order.forEach((key, idx) => {
        const step   = document.getElementById('pipe-' + key);
        const status = document.getElementById('ps-'   + key);
        if (!step) return;

        step.classList.remove('is-active', 'is-done');
        if (idx < curIdx) {
            step.classList.add('is-done');
            status.textContent = 'Done';
        } else if (idx === curIdx) {
            step.classList.add('is-active');
            status.textContent = 'Running…';
        } else {
            status.textContent = 'Waiting';
        }
    });
}

function showProgressPanel() {
    document.getElementById('infoPanel').classList.add('d-none');
    document.getElementById('resultsPanel').classList.add('d-none');
    document.getElementById('progressPanel').classList.remove('d-none');

    // Remove old live sections
    ['liveClipsSection','allMomentsSection'].forEach(id => {
        const el = document.getElementById(id);
        if (el) el.remove();
    });

    startTimer();
}

function hideProgressPanel() {
    document.getElementById('progressPanel').classList.add('d-none');
}

// ── Timer ─────────────────────────────────────────────────────
function startTimer() {
    startTime = Date.now();
    if (timerInterval) clearInterval(timerInterval);
    timerInterval = setInterval(() => {
        const s   = Math.floor((Date.now() - startTime) / 1000);
        const m   = Math.floor(s / 60);
        const sec = s % 60;
        document.getElementById('elapsedTime').textContent =
            m + ':' + String(sec).padStart(2,'0');
    }, 1000);
}

function stopTimer() {
    clearInterval(timerInterval);
    timerInterval = null;
}

// ── Live Clips (streaming during processing) ──────────────────
function renderLiveClips(clips) {
    console.log('🎬 renderLiveClips called with', clips.length, 'clips');
    
    let section = document.getElementById('liveClipsSection');
    if (!section) {
        console.log('📝 Creating liveClipsSection...');
        section = document.createElement('div');
        section.id = 'liveClipsSection';
        section.className = 'live-section';
        section.innerHTML =
            '<div class="live-section-header">' +
                '<span><i class="fas fa-bolt"></i> Ready Clips (Live)</span>' +
                '<span class="live-badge pulse" id="liveClipCount">0</span>' +
            '</div>' +
            '<div id="liveClips" class="live-clips-grid"></div>';
        
        // Insert after progress card
        const progressCard = document.querySelector('.progress-card');
        if (progressCard) {
            console.log('✅ Inserting after progress card');
            progressCard.parentNode.insertBefore(section, progressCard.nextSibling);
        } else {
            console.log('⚠️ Progress card not found, appending to progressPanel');
            document.getElementById('progressPanel').appendChild(section);
        }
    }

    const container = document.getElementById('liveClips');
    const existing  = container.querySelectorAll('.clip-card').length;
    const newClipsCount = clips.length - existing;
    
    console.log('📊 Existing clips:', existing, 'New clips to add:', newClipsCount);
    
    document.getElementById('liveClipCount').textContent = clips.length;

    // Add new clips with animation
    clips.slice(existing).forEach((clip, idx) => {
        console.log('➕ Adding clip:', clip.filename);
        const card = buildClipCard(clip, true); // true = auto-open player
        card.style.animationDelay = (idx * 0.1) + 's';
        card.classList.add('slide-in');
        container.appendChild(card);
        
        // Auto-play the latest clip
        if (idx === newClipsCount - 1) {
            console.log('▶️ Auto-playing latest clip:', clip.filename);
            setTimeout(() => {
                card.scrollIntoView({ behavior: 'smooth', block: 'center' });
                // Auto-open and play the latest clip
                const pid = 'p_' + clip.filename.replace(/[^a-zA-Z0-9]/g, '_');
                autoPlayClip(clip.filename, pid);
            }, 300);
        }
    });
}

// ── All Moments ───────────────────────────────────────────────
function renderAllMoments(moments) {
    let section = document.getElementById('allMomentsSection');
    if (!section) {
        section = document.createElement('div');
        section.id = 'allMomentsSection';
        section.className = 'live-section';
        section.innerHTML =
            '<div class="live-section-header">' +
                '<span><i class="fas fa-chart-bar"></i> All Analyzed Moments</span>' +
                '<span class="live-badge">' + moments.length + '</span>' +
            '</div>' +
            '<div id="momentsList"></div>';
        document.getElementById('progressPanel').appendChild(section);
    }

    const list = document.getElementById('momentsList');
    list.innerHTML = '';
    moments
        .slice()
        .sort((a, b) => b.score - a.score)
        .forEach((m, i) => {
            const cls = m.score >= 8 ? 'score-high' : m.score >= 6 ? 'score-medium' : 'score-low';
            const row = document.createElement('div');
            row.className = 'moment-row';
            row.innerHTML =
                '<span class="moment-num">' + (i+1) + '</span>' +
                '<div class="moment-bar-wrap"><div class="moment-bar" style="width:' + (m.score*10) + '%"></div></div>' +
                '<span class="clip-score-badge ' + cls + '">' + m.score.toFixed(1) + '</span>' +
                '<span class="moment-time">' + fmtSec(m.start) + '–' + fmtSec(m.end) + '</span>';
            list.appendChild(row);
        });
}

function fmtSec(s) {
    const m   = Math.floor(s / 60);
    const sec = Math.floor(s % 60);
    return m + ':' + String(sec).padStart(2,'0');
}

// ── Build Clip Card ───────────────────────────────────────────
function buildClipCard(clip, autoOpen = false) {
    const m     = clip.moment || {};
    const score = parseFloat(m.score) || 0;
    const cls   = score >= 8 ? 'score-high' : score >= 6 ? 'score-medium' : 'score-low';
    // Safe ID: replace all non-alphanumeric chars
    const pid   = 'p_' + clip.filename.replace(/[^a-zA-Z0-9]/g, '_');

    const card = document.createElement('div');
    card.className = 'clip-card fade-in';

    // If autoOpen, player will be visible by default
    const playerClass = autoOpen ? '' : 'd-none';
    const btnText = autoOpen ? '<i class="fas fa-stop"></i> Stop' : '<i class="fas fa-play"></i> Play';

    card.innerHTML =
        '<div class="clip-top">' +
            '<span class="clip-name">' + clip.filename + '</span>' +
            '<span class="clip-score-badge ' + cls + '">' + score.toFixed(1) + '</span>' +
        '</div>' +
        '<div class="clip-meta">' +
            '<span class="clip-meta-item"><i class="fas fa-clock"></i> ' + (parseFloat(m.duration)||0).toFixed(1) + 's</span>' +
            '<span class="clip-meta-item"><i class="fas fa-file-video"></i> ' + (clip.size_mb||0) + ' MB</span>' +
            (clip.has_subtitles ? '<span class="clip-meta-item"><i class="fas fa-closed-captioning"></i> Subtitles</span>' : '') +
        '</div>' +
        (m.reason ? '<div class="clip-reason">' + m.reason + '</div>' : '') +
        '<div class="clip-player ' + playerClass + '" id="' + pid + '">' +
            '<video controls preload="metadata" ' + (autoOpen ? 'autoplay' : '') + '>' +
                '<source src="/api/stream/' + clip.filename + '" type="video/mp4">' +
            '</video>' +
        '</div>' +
        '<div class="clip-actions">' +
            '<button class="btn-play" id="btn_' + pid + '" onclick="playClip(\'' + clip.filename + '\',\'' + pid + '\')">' +
                btnText +
            '</button>' +
            '<a href="/api/download/' + clip.filename + '" class="btn-download" download>' +
                '<i class="fas fa-download"></i> Download' +
            '</a>' +
        '</div>';

    return card;
}

// ── Play Clip ─────────────────────────────────────────────────
function autoPlayClip(filename, pid) {
    const player = document.getElementById(pid);
    const btn    = document.getElementById('btn_' + pid);
    if (!player) return;

    // Close all other players first
    document.querySelectorAll('.clip-player').forEach(p => {
        if (p.id !== pid) {
            p.classList.add('d-none');
            const v = p.querySelector('video');
            if (v) { v.pause(); v.currentTime = 0; }
        }
    });
    
    // Remove is-playing class from all cards
    document.querySelectorAll('.clip-card').forEach(c => {
        c.classList.remove('is-playing');
    });
    
    document.querySelectorAll('.btn-play').forEach(b => {
        if (b.id !== 'btn_' + pid) {
            b.innerHTML = '<i class="fas fa-play"></i> Play';
        }
    });

    // Open and play this clip
    player.classList.remove('d-none');
    
    // Add is-playing class to parent card
    const card = player.closest('.clip-card');
    if (card) card.classList.add('is-playing');
    
    const video = player.querySelector('video');
    if (video) {
        video.load();
        video.play().catch(err => {
            console.log('Autoplay blocked:', err);
            // Autoplay might be blocked by browser, that's ok
        });
    }
    if (btn) btn.innerHTML = '<i class="fas fa-stop"></i> Stop';
}

function playClip(filename, pid) {
    const player = document.getElementById(pid);
    const btn    = document.getElementById('btn_' + pid);
    if (!player) return;

    const isHidden = player.classList.contains('d-none');

    // Close all other players
    document.querySelectorAll('.clip-player').forEach(p => {
        if (p.id !== pid) {
            p.classList.add('d-none');
            const v = p.querySelector('video');
            if (v) { v.pause(); v.currentTime = 0; }
        }
    });
    
    // Remove is-playing class from all cards
    document.querySelectorAll('.clip-card').forEach(c => {
        c.classList.remove('is-playing');
    });
    
    document.querySelectorAll('.btn-play').forEach(b => {
        if (b.id !== 'btn_' + pid) {
            b.innerHTML = '<i class="fas fa-play"></i> Play';
        }
    });

    if (isHidden) {
        player.classList.remove('d-none');
        
        // Add is-playing class to parent card
        const card = player.closest('.clip-card');
        if (card) card.classList.add('is-playing');
        
        const video = player.querySelector('video');
        if (video) { video.load(); video.play().catch(() => {}); }
        if (btn) btn.innerHTML = '<i class="fas fa-stop"></i> Stop';
    } else {
        player.classList.add('d-none');
        const video = player.querySelector('video');
        if (video) { video.pause(); video.currentTime = 0; }
        if (btn) btn.innerHTML = '<i class="fas fa-play"></i> Play';
    }
}

// ── Results ───────────────────────────────────────────────────
function showResults(result, readyClips, videoFile) {
    document.getElementById('infoPanel').classList.add('d-none');
    document.getElementById('progressPanel').classList.add('d-none');

    const panel = document.getElementById('resultsPanel');
    panel.classList.remove('d-none');

    // Use result.clips if available, else fall back to ready_clips
    const clips = (result && result.clips && result.clips.length > 0)
        ? result.clips
        : (readyClips || []);

    const count = clips.length;
    document.getElementById('resultsTitle').textContent =
        count + ' clip' + (count !== 1 ? 's' : '') + ' ready';
    document.getElementById('resultsSub').textContent =
        (result && result.video_title) || '';

    const list = document.getElementById('clipsList');
    list.innerHTML = '';

    // Video download bar
    if (videoFile) {
        const vdl = document.createElement('div');
        vdl.className = 'video-download-bar';
        vdl.innerHTML =
            '<div class="video-dl-info">' +
                '<i class="fas fa-film"></i>' +
                '<span>' + videoFile + '</span>' +
            '</div>' +
            '<a href="/api/download-video/' + videoFile + '" class="btn-outline" download>' +
                '<i class="fas fa-download"></i> Download Video' +
            '</a>';
        list.appendChild(vdl);
    }

    // Clip cards
    clips.forEach((clip, i) => {
        const card = buildClipCard(clip);
        card.style.animationDelay = (i * 0.06) + 's';
        list.appendChild(card);
    });
}

// ── Reset ─────────────────────────────────────────────────────
function resetForm() {
    currentJobId = null;
    uploadedPath = '';
    stopPolling();
    
    // Clear localStorage
    localStorage.removeItem('viralClipsState');

    document.getElementById('resultsPanel').classList.add('d-none');
    document.getElementById('progressPanel').classList.add('d-none');
    document.getElementById('infoPanel').classList.remove('d-none');

    document.getElementById('videoUrl').value = '';
    document.getElementById('videoFile').value = '';
    const span = document.querySelector('#fileDrop span');
    if (span) span.textContent = 'Drop video here or click to browse';
}

function cancelProcessing() {
    stopPolling();
    setProcessing(false);
    hideProgressPanel();
    document.getElementById('infoPanel').classList.remove('d-none');
    showStatus('Processing cancelled.', 'error');
    currentJobId = null;
    localStorage.removeItem('viralClipsState');
}

// ── System Check ──────────────────────────────────────────────
async function checkSystem() {
    document.getElementById('sysModal').classList.remove('d-none');
    document.getElementById('sysModalBody').innerHTML =
        '<div class="checking"><i class="fas fa-spinner fa-spin"></i> Checking system…</div>';

    try {
        const res  = await fetch('/api/system-check');
        const data = await res.json();
        renderSysModal(data);
    } catch (err) {
        document.getElementById('sysModalBody').innerHTML =
            '<div class="sys-item fail">' +
                '<i class="fas fa-xmark sys-icon"></i>' +
                '<div class="sys-text"><strong>Connection Error</strong><span>' + err.message + '</span></div>' +
            '</div>';
    }
}

function renderSysModal(data) {
    const items = [
        {
            ok:       data.ffmpeg_ok,
            label:    'FFmpeg',
            ok_msg:   'Installed and working',
            fail_msg: 'Not found — run: brew install ffmpeg',
        },
        {
            ok:       data.dependencies_ok,
            label:    'Python Dependencies',
            ok_msg:   'All packages installed',
            fail_msg: 'Missing packages — run: pip install -r requirements.txt',
        },
        {
            ok:       data.ollama_models && data.ollama_models.length > 0,
            warn:     data.ollama_models && data.ollama_models.length > 0 && !data.recommended_model,
            label:    'AI Model',
            ok_msg:   data.ollama_models ? data.ollama_models.join(', ') : '',
            warn_msg: 'Running but recommended model missing — run: ollama pull llama3.2:3b',
            fail_msg: 'No models — run: ollama pull llama3.2:3b',
        },
    ];

    const html = items.map(item => {
        let cls, icon, msg;
        if (item.ok && !item.warn) {
            cls = 'ok';   icon = 'fa-circle-check';        msg = item.ok_msg;
        } else if (item.warn) {
            cls = 'warn'; icon = 'fa-triangle-exclamation'; msg = item.warn_msg;
        } else {
            cls = 'fail'; icon = 'fa-xmark';               msg = item.fail_msg;
        }
        return '<div class="sys-item ' + cls + '">' +
            '<i class="fas ' + icon + ' sys-icon"></i>' +
            '<div class="sys-text"><strong>' + item.label + '</strong><span>' + msg + '</span></div>' +
            '</div>';
    }).join('');

    document.getElementById('sysModalBody').innerHTML = html;
}

function closeSysModal() {
    document.getElementById('sysModal').classList.add('d-none');
}

// ── Helpers ───────────────────────────────────────────────────
function isYouTubeUrl(url) {
    return /^(https?:\/\/)?(www\.)?(youtube\.com\/watch\?v=|youtu\.be\/)[a-zA-Z0-9_-]{11}/.test(url);
}

function setProcessing(on) {
    const btn = document.getElementById('processBtn');
    btn.disabled = on;
    btn.innerHTML = on
        ? '<i class="fas fa-spinner fa-spin"></i> Processing…'
        : '<i class="fas fa-wand-magic-sparkles"></i> Generate Viral Clips';
}

function showStatus(msg, type) {
    type = type || 'info';
    const bar = document.getElementById('statusBar');
    bar.className = 'status-bar' + (type === 'error' ? ' is-error' : type === 'success' ? ' is-success' : '');
    document.getElementById('statusBarMsg').textContent = msg;
    bar.classList.remove('d-none');
    if (type !== 'error') {
        setTimeout(() => bar.classList.add('d-none'), 5000);
    }
}
