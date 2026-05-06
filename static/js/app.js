// YouTube to Viral Clips - Frontend JavaScript

let currentJobId = null;
let statusInterval = null;

// Initialize app
document.addEventListener('DOMContentLoaded', function() {
    // Auto-check system on load
    setTimeout(checkSystem, 1000);
    
    // Form submission
    document.getElementById('processForm').addEventListener('submit', handleFormSubmit);
    
    // File upload handling
    document.getElementById('videoFile').addEventListener('change', handleFileUpload);
    
    // URL input handling
    document.getElementById('videoUrl').addEventListener('input', function() {
        if (this.value.trim()) {
            document.getElementById('videoFile').value = '';
        }
    });
});

// Handle form submission
async function handleFormSubmit(e) {
    e.preventDefault();
    
    const formData = getFormData();
    if (!validateForm(formData)) {
        return;
    }
    
    try {
        showProgress();
        
        const response = await fetch('/api/process', {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json',
            },
            body: JSON.stringify(formData)
        });
        
        const result = await response.json();
        
        if (response.ok) {
            currentJobId = result.job_id;
            startStatusPolling();
        } else {
            throw new Error(result.error || 'Processing failed');
        }
        
    } catch (error) {
        hideProgress();
        showAlert('danger', 'Error: ' + error.message);
    }
}

// Get form data
function getFormData() {
    return {
        url: document.getElementById('videoUrl').value.trim(),
        file_path: document.getElementById('videoFile').files[0] ? 
                   document.getElementById('videoFile').dataset.uploadPath : '',
        quality: document.getElementById('quality').value,
        num_clips: parseInt(document.getElementById('numClips').value),
        min_score: parseFloat(document.getElementById('minScore').value),
        subtitle_style: document.getElementById('subtitleStyle').value,
        output_format: document.getElementById('outputFormat').value,
        add_subtitles: document.getElementById('addSubtitles').checked,
        ai_provider: document.getElementById('aiProvider').value
    };
}

// Validate form
function validateForm(data) {
    if (!data.url && !data.file_path) {
        showAlert('warning', 'Please provide a YouTube URL or upload a video file.');
        return false;
    }
    
    if (data.url && !isValidYouTubeUrl(data.url)) {
        showAlert('warning', 'Please provide a valid YouTube URL.');
        return false;
    }
    
    if (data.num_clips < 1 || data.num_clips > 10) {
        showAlert('warning', 'Number of clips must be between 1 and 10.');
        return false;
    }
    
    if (data.min_score < 0 || data.min_score > 10) {
        showAlert('warning', 'Minimum score must be between 0 and 10.');
        return false;
    }
    
    return true;
}

// Validate YouTube URL
function isValidYouTubeUrl(url) {
    const regex = /^(https?:\/\/)?(www\.)?(youtube\.com\/watch\?v=|youtu\.be\/)[a-zA-Z0-9_-]{11}/;
    return regex.test(url);
}

// Handle file upload
async function handleFileUpload(e) {
    const file = e.target.files[0];
    if (!file) return;
    
    // Clear URL input
    document.getElementById('videoUrl').value = '';
    
    // Check file size (limit to 500MB)
    if (file.size > 500 * 1024 * 1024) {
        showAlert('warning', 'File size must be less than 500MB.');
        e.target.value = '';
        return;
    }
    
    try {
        showAlert('info', 'Uploading file...');
        
        const formData = new FormData();
        formData.append('file', file);
        
        const response = await fetch('/api/upload', {
            method: 'POST',
            body: formData
        });
        
        const result = await response.json();
        
        if (response.ok) {
            e.target.dataset.uploadPath = result.path;
            showAlert('success', `File uploaded: ${result.filename} (${result.size_mb}MB)`);
        } else {
            throw new Error(result.error);
        }
        
    } catch (error) {
        showAlert('danger', 'Upload failed: ' + error.message);
        e.target.value = '';
    }
}

// Show progress section
function showProgress() {
    document.getElementById('progressSection').classList.remove('d-none');
    document.getElementById('resultsSection').classList.add('d-none');
    document.getElementById('processBtn').disabled = true;
    document.getElementById('processBtn').innerHTML = '<i class="fas fa-spinner fa-spin me-2"></i>Processing...';
}

// Hide progress section
function hideProgress() {
    document.getElementById('progressSection').classList.add('d-none');
    document.getElementById('processBtn').disabled = false;
    document.getElementById('processBtn').innerHTML = '<i class="fas fa-magic me-2"></i>Create Viral Clips';
}

// Start status polling
function startStatusPolling() {
    if (statusInterval) {
        clearInterval(statusInterval);
    }
    
    statusInterval = setInterval(async () => {
        if (!currentJobId) return;
        
        try {
            const response = await fetch(`/api/status/${currentJobId}`);
            const status = await response.json();
            
            if (response.ok) {
                updateProgress(status);
                
                if (status.status === 'completed') {
                    clearInterval(statusInterval);
                    hideProgress();
                    showResults(status.result);
                } else if (status.status === 'error') {
                    clearInterval(statusInterval);
                    hideProgress();
                    showAlert('danger', 'Processing failed: ' + status.error);
                }
            }
        } catch (error) {
            console.error('Status polling error:', error);
        }
    }, 2000);
}

// Update progress display
function updateProgress(status) {
    const progressBar = document.getElementById('progressBar');
    const progressText = document.getElementById('progressText');
    const statusMessage = document.getElementById('statusMessage');
    const elapsedTime = document.getElementById('elapsedTime');
    
    progressBar.style.width = status.progress + '%';
    progressText.textContent = status.progress + '%';
    statusMessage.textContent = status.message;
    elapsedTime.textContent = status.elapsed_time;
    
    // Update progress bar color based on status
    progressBar.className = 'progress-bar progress-bar-striped progress-bar-animated';
    if (status.status === 'completed') {
        progressBar.classList.add('bg-success');
    } else if (status.status === 'error') {
        progressBar.classList.add('bg-danger');
    } else {
        progressBar.classList.add('bg-primary');
    }
}

// Show results
function showResults(result) {
    const resultsSection = document.getElementById('resultsSection');
    const resultsContent = document.getElementById('resultsContent');
    
    let html = `
        <div class="row mb-3">
            <div class="col-md-6">
                <h6><i class="fas fa-video me-2"></i>Video: ${result.video_title}</h6>
            </div>
            <div class="col-md-6 text-end">
                <span class="badge bg-success fs-6">
                    <i class="fas fa-check me-1"></i>
                    ${result.clips_generated} clips generated
                </span>
            </div>
        </div>
    `;
    
    result.clips.forEach((clip, index) => {
        const moment = clip.moment;
        html += `
            <div class="clip-card">
                <div class="row align-items-center">
                    <div class="col-md-8">
                        <h6 class="mb-1">
                            <i class="fas fa-film me-2"></i>
                            ${clip.filename}
                        </h6>
                        <p class="mb-1 text-muted">
                            <strong>Score:</strong> <span class="clip-score">${moment.score?.toFixed(1) || 'N/A'}/10</span>
                            <span class="ms-3"><strong>Duration:</strong> <span class="clip-duration">${moment.duration?.toFixed(1) || 'N/A'}s</span></span>
                            <span class="ms-3"><strong>Size:</strong> ${clip.size_mb}MB</span>
                        </p>
                        <p class="mb-0 small text-muted">
                            <i class="fas fa-lightbulb me-1"></i>
                            ${moment.reason || 'Viral moment detected'}
                        </p>
                    </div>
                    <div class="col-md-4 text-end">
                        <a href="/api/download/${clip.filename}" class="btn btn-primary btn-sm me-2" download>
                            <i class="fas fa-download me-1"></i>
                            Download
                        </a>
                        <button class="btn btn-outline-secondary btn-sm" onclick="previewClip('${clip.filename}')">
                            <i class="fas fa-play me-1"></i>
                            Preview
                        </button>
                    </div>
                </div>
            </div>
        `;
    });
    
    html += `
        <div class="text-center mt-4">
            <button class="btn btn-success btn-lg" onclick="downloadAll()">
                <i class="fas fa-download me-2"></i>
                Download All Clips
            </button>
            <button class="btn btn-outline-primary btn-lg ms-2" onclick="resetForm()">
                <i class="fas fa-plus me-2"></i>
                Create More Clips
            </button>
        </div>
    `;
    
    resultsContent.innerHTML = html;
    resultsSection.classList.remove('d-none');
    
    // Scroll to results
    resultsSection.scrollIntoView({ behavior: 'smooth' });
}

// Preview clip (placeholder function)
function previewClip(filename) {
    showAlert('info', `Preview functionality coming soon for: ${filename}`);
}

// Download all clips (placeholder function)
function downloadAll() {
    showAlert('info', 'Bulk download functionality coming soon!');
}

// Reset form
function resetForm() {
    document.getElementById('processForm').reset();
    document.getElementById('videoUrl').value = 'https://youtube.com/watch?v=dQw4w9WgXcQ';
    document.getElementById('resultsSection').classList.add('d-none');
    currentJobId = null;
    if (statusInterval) {
        clearInterval(statusInterval);
    }
}

// System check
async function checkSystem() {
    try {
        const response = await fetch('/api/system-check');
        const result = await response.json();
        
        if (response.ok) {
            updateSystemStatus(result);
        } else {
            showAlert('danger', 'System check failed: ' + result.error);
        }
    } catch (error) {
        showAlert('warning', 'Could not check system status: ' + error.message);
    }
}

// Update system status
function updateSystemStatus(status) {
    let alertClass = 'success';
    let message = '<i class="fas fa-check-circle me-2"></i>All systems ready!';
    
    if (!status.dependencies_ok || !status.ffmpeg_ok || !status.recommended_model) {
        alertClass = 'warning';
        message = '<i class="fas fa-exclamation-triangle me-2"></i>Some requirements missing. ';
        message += '<button class="btn btn-sm btn-outline-warning ms-2" onclick="showSystemModal()">View Details</button>';
    }
    
    const alert = document.getElementById('systemAlert');
    alert.className = `alert alert-${alertClass}`;
    alert.querySelector('#systemMessage').innerHTML = message;
    alert.classList.remove('d-none');
    
    // Store status for modal
    window.systemStatus = status;
}

// Show system modal
function showSystemModal() {
    const modal = new bootstrap.Modal(document.getElementById('systemModal'));
    const content = document.getElementById('systemCheckContent');
    const status = window.systemStatus;
    
    let html = '';
    
    // Dependencies check
    html += `
        <div class="system-check-item ${status.dependencies_ok ? 'success' : 'danger'}">
            <i class="fas fa-${status.dependencies_ok ? 'check' : 'times'} me-2"></i>
            <strong>Python Dependencies:</strong> ${status.dependencies_ok ? 'All installed' : 'Missing packages'}
        </div>
    `;
    
    // FFmpeg check
    html += `
        <div class="system-check-item ${status.ffmpeg_ok ? 'success' : 'danger'}">
            <i class="fas fa-${status.ffmpeg_ok ? 'check' : 'times'} me-2"></i>
            <strong>FFmpeg:</strong> ${status.ffmpeg_ok ? 'Installed' : 'Not found'}
        </div>
    `;
    
    // Ollama models check
    html += `
        <div class="system-check-item ${status.recommended_model ? 'success' : 'warning'}">
            <i class="fas fa-${status.recommended_model ? 'check' : 'exclamation-triangle'} me-2"></i>
            <strong>AI Models:</strong> ${status.ollama_models.length} models available
            ${status.recommended_model ? '' : '(Recommended model missing)'}
        </div>
    `;
    
    if (status.ollama_models.length > 0) {
        html += '<div class="mt-3"><strong>Available Models:</strong><ul class="mt-2">';
        status.ollama_models.forEach(model => {
            html += `<li><code>${model}</code></li>`;
        });
        html += '</ul></div>';
    }
    
    if (!status.dependencies_ok || !status.ffmpeg_ok) {
        html += `
            <div class="alert alert-info mt-3">
                <i class="fas fa-info-circle me-2"></i>
                <strong>Quick Fix:</strong> Run <code>./quick_setup.sh</code> to install missing requirements.
            </div>
        `;
    }
    
    if (!status.recommended_model) {
        html += `
            <div class="alert alert-warning mt-3">
                <i class="fas fa-download me-2"></i>
                <strong>Recommended:</strong> Install llama3.2:3b model for best performance.
            </div>
        `;
        document.getElementById('installModelBtn').style.display = 'inline-block';
    } else {
        document.getElementById('installModelBtn').style.display = 'none';
    }
    
    content.innerHTML = html;
    modal.show();
}

// Install model
async function installModel() {
    try {
        showAlert('info', 'Starting model download... This may take a few minutes.');
        
        const response = await fetch('/api/install-model', {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json',
            },
            body: JSON.stringify({ model_name: 'llama3.2:3b' })
        });
        
        const result = await response.json();
        
        if (response.ok) {
            showAlert('success', result.message);
            // Re-check system after a delay
            setTimeout(checkSystem, 5000);
        } else {
            throw new Error(result.error);
        }
        
    } catch (error) {
        showAlert('danger', 'Model installation failed: ' + error.message);
    }
}

// Show alert
function showAlert(type, message) {
    const alertDiv = document.getElementById('systemAlert');
    alertDiv.className = `alert alert-${type}`;
    alertDiv.querySelector('#systemMessage').innerHTML = message;
    alertDiv.classList.remove('d-none');
    
    // Auto-hide success/info alerts after 5 seconds
    if (type === 'success' || type === 'info') {
        setTimeout(() => {
            alertDiv.classList.add('d-none');
        }, 5000);
    }
}