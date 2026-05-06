// Viral Clips Studio — Frontend Logic

let currentJobId   = null;
let statusInterval = null;
let startTime      = null;
let timerInterval  = null;
let uploadedPath   = '';

// ── Init ──────────────────────────────────────────────────────
document.addEventListener('DOMContentLoaded', () => {
    // File drop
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

    // Auto system check
    setTimeout(checkSystem, 800);
});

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
    document.getElementById('fmtVertical').classList.toggle('active',   fmt === 'vertical');
    document.getElementById('fmtHorizontal').classList.toggle('active', fmt === 'horizontal');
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

    showStatus(`Uploading ${file.name}…`);

    const fd = new FormData();
    fd.append('file', file);

    try {
        const res  = await fetch('/api/upload', { method: 'POST', body: fd });
        const data = await res.json();
        if (!res.ok) throw new Error(data.error);
        uploadedPath = data.path;
        showStatus(`Uploaded: ${data.filename} (${data.size_mb} MB)`, 'success');

        // Update drop zone label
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
        file_path:          filePath,
        quality:            document.getElementById('quality').value,
        num_clips:          parseInt(document.getElementById('numClips').value),
        min_score:          parseFloat(document.getElementById('minScore').value),
        subtitle_style:     document.getElementById('subtitleStyle').value,
        output_format:      document.getElementById('outputFormat').value,
        add_subtitles:      document.getElementById('addSubtitles').checked,
        ai_provider:        document.getElementById('aiProvider').value,
        language:           document.getElementById('language').value,
        parallel_processing: document.getElementById('parallelProcessing').checked,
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
        const res  = await fetch(`/api/status/${currentJobId}`);
        const data = await res.json();
        if (!res.ok) return;

        updateProgress(data);

        if (data.status === 'completed') {
            stopPolling();
            setProcessing(false);
            hideProgressPanel();
            showResults(data.result);
        } else if (data.status === 'error') {
            stopPolling();
            setProcessing(false);
            hideProgressPanel();
            showStatus('Processing failed: ' + data.error, 'error');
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

    // Pipeline steps
    const order = ['downloading','transcribing','analyzing','extracting','subtitles'];
    const cur   = PIPE_MAP[data.status];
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
            `${m}:${String(sec).padStart(2,'0')}`;
    }, 1000);
}
function stopTimer() {
    clearInterval(timerInterval);
    timerInterval = null;
}

// ── Results ───────────────────────────────────────────────────
function showResults(result) {
    document.getElementById('infoPanel').classList.add('d-none');
    document.getElementById('progressPanel').classList.add('d-none');

    const panel = document.getElementById('resultsPanel');
    panel.classList.remove('d-none');

    document.getElementById('resultsTitle').textContent =
        `${result.clips_generated} clip${result.clips_generated !== 1 ? 's' : ''} ready`;
    document.getElementById('resultsSub').textContent =
        result.video_title || '';

    const list = document.getElementById('clipsList');
    list.innerHTML = '';

    result.clips.forEach((clip, i) => {
        const m     = clip.moment || {};
        const score = m.score || 0;
        const cls   = score >= 8 ? 'score-high' : score >= 6 ? 'score-medium' : 'score-low';

        const card = document.createElement('div');
        card.className = 'clip-card fade-in';
        card.style.animationDelay = (i * 0.06) + 's';
        card.innerHTML = `
            <div class="clip-top">
                <span class="clip-name">${clip.filename}</span>
                <span class="clip-score-badge ${cls}">${score.toFixed(1)}</span>
            </div>
            <div class="clip-meta">
                <span class="clip-meta-item">
                    <i class="fas fa-clock"></i>
                    ${(m.duration || 0).toFixed(1)}s
                </span>
                <span class="clip-meta-item">
                    <i class="fas fa-file-video"></i>
                    ${clip.size_mb} MB
                </span>
                <span class="clip-meta-item">
                    <i class="fas fa-hashtag"></i>
                    Clip ${i + 1}
                </span>
            </div>
            ${m.reason ? `<div class="clip-reason">${m.reason}</div>` : ''}
            <div class="clip-actions">
                <a href="/api/download/${clip.filename}" class="btn-download" download>
                    <i class="fas fa-download"></i> Download
                </a>
            </div>
        `;
        list.appendChild(card);
    });
}

// ── Reset ─────────────────────────────────────────────────────
function resetForm() {
    currentJobId = null;
    uploadedPath = '';
    stopPolling();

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
            `<div class="sys-item fail">
                <i class="fas fa-xmark sys-icon"></i>
                <div class="sys-text">
                    <strong>Connection Error</strong>
                    <span>${err.message}</span>
                </div>
            </div>`;
    }
}

function renderSysModal(data) {
    const items = [
        {
            ok:    data.ffmpeg_ok,
            label: 'FFmpeg',
            ok_msg:   'Installed and working',
            fail_msg: 'Not found — run: brew install ffmpeg',
        },
        {
            ok:    data.dependencies_ok,
            label: 'Python Dependencies',
            ok_msg:   'All packages installed',
            fail_msg: 'Missing packages — run: pip install -r requirements.txt',
        },
        {
            ok:    data.ollama_models.length > 0,
            warn:  data.ollama_models.length > 0 && !data.recommended_model,
            label: 'AI Model',
            ok_msg:   `${data.ollama_models.join(', ')}`,
            warn_msg: 'Running but recommended model missing — run: ollama pull llama3.2:3b',
            fail_msg: 'No models — run: ollama pull llama3.2:3b',
        },
    ];

    const html = items.map(item => {
        let cls, icon, msg;
        if (item.ok && !item.warn) {
            cls = 'ok';   icon = 'fa-circle-check'; msg = item.ok_msg;
        } else if (item.warn) {
            cls = 'warn'; icon = 'fa-triangle-exclamation'; msg = item.warn_msg;
        } else {
            cls = 'fail'; icon = 'fa-xmark'; msg = item.fail_msg;
        }
        return `
            <div class="sys-item ${cls}">
                <i class="fas ${icon} sys-icon"></i>
                <div class="sys-text">
                    <strong>${item.label}</strong>
                    <span>${msg}</span>
                </div>
            </div>`;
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

function showStatus(msg, type = 'info') {
    const bar = document.getElementById('statusBar');
    bar.className = 'status-bar' + (type === 'error' ? ' is-error' : type === 'success' ? ' is-success' : '');
    document.getElementById('statusBarMsg').textContent = msg;
    bar.classList.remove('d-none');
    if (type !== 'error') {
        setTimeout(() => bar.classList.add('d-none'), 5000);
    }
}
