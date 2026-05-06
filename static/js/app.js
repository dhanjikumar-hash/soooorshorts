// YouTube to Viral Clips - Advanced Frontend JavaScript

let currentJobId = null;
let statusInterval = null;
let processingStartTime = null;
let analyticsData = null;

// Initialize advanced app
document.addEventListener('DOMContentLoaded', function() {
    initializeAdvancedUI();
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
    
    // Score slider handling
    document.getElementById('minScore').addEventListener('input', function() {
        document.getElementById('scoreValue').textContent = this.value;
    });
});

// Initialize advanced UI features
function initializeAdvancedUI() {
    // Add tooltips
    const tooltipTriggerList = [].slice.call(document.querySelectorAll('[data-bs-toggle="tooltip"]'));
    tooltipTriggerList.map(function (tooltipTriggerEl) {
        return new bootstrap.Tooltip(tooltipTriggerEl);
    });
    
    // Add smooth animations
    const cards = document.querySelectorAll('.card');
    cards.forEach((card, index) => {
        card.style.animationDelay = `${index * 0.1}s`;
        card.classList.add('fade-in-scale');
    });
    
    // Initialize performance monitoring
    initializePerformanceMonitoring();
}

// Performance monitoring
function initializePerformanceMonitoring() {
    // Monitor system resources
    setInterval(() => {
        updatePerformanceStats();
    }, 5000);
}

function updatePerformanceStats() {
    // Update performance indicators (placeholder)
    const speedBadge = document.querySelector('.badge.bg-success');
    const parallelBadge = document.querySelector('.badge.bg-info');
    
    if (speedBadge && parallelBadge) {
        // Add pulse animation when processing
        if (currentJobId) {
            speedBadge.classList.add('pulse');
            parallelBadge.classList.add('pulse');
        } else {
            speedBadge.classList.remove('pulse');
            parallelBadge.classList.remove('pulse');
        }
    }
}

// Enhanced form submission
async function handleFormSubmit(e) {
    e.preventDefault();
    
    const formData = getFormData();
    if (!validateForm(formData)) {
        return;
    }
    
    try {
        showAdvancedProgress();
        processingStartTime = Date.now();
        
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
            startAdvancedStatusPolling();
        } else {
            throw new Error(result.error || 'Processing failed');
        }
        
    } catch (error) {
        hideProgress();
        showAdvancedAlert('danger', 'Error: ' + error.message);
    }
}

// Enhanced form data collection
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
        ai_provider: document.getElementById('aiProvider').value,
        language: document.getElementById('language').value,
        parallel_processing: document.getElementById('parallelProcessing').checked
    };
}

// Enhanced validation
function validateForm(data) {
    if (!data.url && !data.file_path) {
        showAdvancedAlert('warning', 'Please provide a YouTube URL or upload a video file.');
        return false;
    }
    
    if (data.url && !isValidYouTubeUrl(data.url)) {
        showAdvancedAlert('warning', 'Please provide a valid YouTube URL.');
        return false;
    }
    
    if (data.num_clips < 1 || data.num_clips > 10) {
        showAdvancedAlert('warning', 'Number of clips must be between 1 and 10.');
        return false;
    }
    
    if (data.min_score < 0 || data.min_score > 10) {
        showAdvancedAlert('warning', 'Minimum score must be between 0 and 10.');
        return false;
    }
    
    return true;
}

// Enhanced file upload
async function handleFileUpload(e) {
    const file = e.target.files[0];
    if (!file) return;
    
    // Clear URL input
    document.getElementById('videoUrl').value = '';
    
    // Check file size (limit to 500MB)
    if (file.size > 500 * 1024 * 1024) {
        showAdvancedAlert('warning', 'File size must be less than 500MB.');
        e.target.value = '';
        return;
    }
    
    try {
        showAdvancedAlert('info', `Uploading ${file.name}... (${(file.size / (1024*1024)).toFixed(1)}MB)`);
        
        const formData = new FormData();
        formData.append('file', file);
        
        const response = await fetch('/api/upload', {
            method: 'POST',
            body: formData
        });
        
        const result = await response.json();
        
        if (response.ok) {
            e.target.dataset.uploadPath = result.path;
            showAdvancedAlert('success', `✅ File uploaded: ${result.filename} (${result.size_mb}MB)`);
        } else {
            throw new Error(result.error);
        }
        
    } catch (error) {
        showAdvancedAlert('danger', 'Upload failed: ' + error.message);
        e.target.value = '';
    }
}

// Advanced progress display
function showAdvancedProgress() {
    document.getElementById('progressSection').classList.remove('d-none');
    document.getElementById('resultsSection').classList.add('d-none');
    document.getElementById('processBtn').disabled = true;
    document.getElementById('processBtn').innerHTML = '<i class="fas fa-spinner fa-spin me-2"></i>Processing with AI...';
    
    // Reset all steps
    const steps = document.querySelectorAll('.step');
    steps.forEach(step => {
        step.classList.remove('active', 'completed', 'error');
        step.querySelector('.step-status').textContent = 'Waiting...';
    });
    
    // Reset analytics
    document.getElementById('clipsFound').textContent = '0';
    document.getElementById('avgScore').textContent = '0.0';
    document.getElementById('processingSpeed').textContent = '0x';
    document.getElementById('eta').textContent = 'Calculating...';
    
    // Scroll to progress
    document.getElementById('progressSection').scrollIntoView({ behavior: 'smooth' });
}

function hideProgress() {
    document.getElementById('progressSection').classList.add('d-none');
    document.getElementById('processBtn').disabled = false;
    document.getElementById('processBtn').innerHTML = '<i class="fas fa-magic me-2"></i>Generate Viral Clips with AI';
}

// Advanced status polling
function startAdvancedStatusPolling() {
    if (statusInterval) {
        clearInterval(statusInterval);
    }
    
    statusInterval = setInterval(async () => {
        if (!currentJobId) return;
        
        try {
            const response = await fetch(`/api/status/${currentJobId}`);
            const status = await response.json();
            
            if (response.ok) {
                updateAdvancedProgress(status);
                
                if (status.status === 'completed') {
                    clearInterval(statusInterval);
                    hideProgress();
                    showAdvancedResults(status.result);
                } else if (status.status === 'error') {
                    clearInterval(statusInterval);
                    hideProgress();
                    showAdvancedAlert('danger', 'Processing failed: ' + status.error);
                }
            }
        } catch (error) {
            console.error('Status polling error:', error);
        }
    }, 1500); // Faster polling for better UX
}

// Advanced progress updates
function updateAdvancedProgress(status) {
    const progressBar = document.getElementById('progressBar');
    const progressText = document.getElementById('progressText');
    const statusMessage = document.getElementById('statusMessage');
    const elapsedTime = document.getElementById('elapsedTime');
    
    // Update main progress
    progressBar.style.width = status.progress + '%';
    progressText.textContent = status.progress + '%';
    statusMessage.textContent = status.message;
    elapsedTime.textContent = status.elapsed_time;
    
    // Update progress bar color
    progressBar.className = 'progress-bar progress-bar-striped progress-bar-animated';
    if (status.status === 'completed') {
        progressBar.classList.add('bg-success');
    } else if (status.status === 'error') {
        progressBar.classList.add('bg-danger');
    } else {
        progressBar.classList.add('bg-primary');
    }
    
    // Update pipeline steps
    updatePipelineSteps(status);
    
    // Update live analytics
    updateLiveAnalytics(status);
}

function updatePipelineSteps(status) {
    const stepMap = {
        'downloading': 'step-download',
        'transcribing': 'step-transcribe', 
        'analyzing': 'step-analyze',
        'extracting': 'step-extract',
        'subtitles': 'step-subtitles'
    };
    
    // Reset all steps
    Object.values(stepMap).forEach(stepId => {
        const step = document.getElementById(stepId);
        if (step) {
            step.classList.remove('active', 'completed');
        }
    });
    
    // Update current step
    const currentStepId = stepMap[status.status];
    if (currentStepId) {
        const currentStep = document.getElementById(currentStepId);
        if (currentStep) {
            currentStep.classList.add('active');
            currentStep.querySelector('.step-status').textContent = 'Processing...';
        }
    }
    
    // Mark completed steps
    const stepOrder = ['step-download', 'step-transcribe', 'step-analyze', 'step-extract', 'step-subtitles'];
    const currentIndex = stepOrder.indexOf(currentStepId);
    
    for (let i = 0; i < currentIndex; i++) {
        const step = document.getElementById(stepOrder[i]);
        if (step) {
            step.classList.add('completed');
            step.classList.remove('active');
            step.querySelector('.step-status').textContent = 'Completed';
        }
    }
}

function updateLiveAnalytics(status) {
    // Calculate processing speed
    if (processingStartTime) {
        const elapsed = (Date.now() - processingStartTime) / 1000;
        const speed = status.progress / elapsed * 100;
        document.getElementById('processingSpeed').textContent = `${speed.toFixed(1)}x`;
        
        // Calculate ETA
        if (status.progress > 0) {
            const totalTime = elapsed * (100 / status.progress);
            const remaining = totalTime - elapsed;
            const eta = remaining > 0 ? formatTime(remaining) : 'Almost done!';
            document.getElementById('eta').textContent = eta;
        }
    }
    
    // Update other metrics from status
    if (status.result && status.result.clips) {
        document.getElementById('clipsFound').textContent = status.result.clips.length;
        
        const scores = status.result.clips.map(clip => clip.moment?.score || 0);
        const avgScore = scores.reduce((a, b) => a + b, 0) / scores.length;
        document.getElementById('avgScore').textContent = avgScore.toFixed(1);
    }
}

// Advanced results display
function showAdvancedResults(result) {
    const resultsSection = document.getElementById('resultsSection');
    const resultsContent = document.getElementById('resultsContent');
    
    analyticsData = result; // Store for analytics
    
    let html = `
        <div class="row mb-4">
            <div class="col-md-8">
                <h4><i class="fas fa-video me-2"></i>${result.video_title}</h4>
                <p class="text-muted mb-0">
                    <i class="fas fa-clock me-1"></i>
                    Processing completed in ${document.getElementById('elapsedTime').textContent}
                </p>
            </div>
            <div class="col-md-4 text-end">
                <div class="d-flex flex-column align-items-end">
                    <span class="badge bg-success fs-6 mb-2">
                        <i class="fas fa-check me-1"></i>
                        ${result.clips_generated} clips generated
                    </span>
                    <div>
                        <button class="btn btn-outline-primary btn-sm me-2" onclick="showAnalytics()">
                            <i class="fas fa-chart-bar me-1"></i>
                            View Analytics
                        </button>
                        <button class="btn btn-success btn-sm" onclick="downloadAll()">
                            <i class="fas fa-download me-1"></i>
                            Download All
                        </button>
                    </div>
                </div>
            </div>
        </div>
    `;
    
    result.clips.forEach((clip, index) => {
        const moment = clip.moment;
        const score = moment.score || 0;
        const scoreColor = score >= 8 ? 'success' : score >= 6 ? 'warning' : 'info';
        
        html += `
            <div class="clip-card slide-in-up" style="animation-delay: ${index * 0.1}s">
                <div class="row align-items-center">
                    <div class="col-md-8">
                        <div class="d-flex align-items-center mb-2">
                            <h6 class="mb-0 me-3">
                                <i class="fas fa-film me-2"></i>
                                ${clip.filename}
                            </h6>
                            <span class="badge bg-${scoreColor} clip-score">
                                ${score.toFixed(1)}/10
                            </span>
                        </div>
                        <div class="row mb-2">
                            <div class="col-md-4">
                                <small class="text-muted">
                                    <i class="fas fa-clock me-1"></i>
                                    <span class="clip-duration">${moment.duration?.toFixed(1) || 'N/A'}s</span>
                                </small>
                            </div>
                            <div class="col-md-4">
                                <small class="text-muted">
                                    <i class="fas fa-hdd me-1"></i>
                                    ${clip.size_mb}MB
                                </small>
                            </div>
                            <div class="col-md-4">
                                <small class="text-muted">
                                    <i class="fas fa-hashtag me-1"></i>
                                    Clip ${index + 1}
                                </small>
                            </div>
                        </div>
                        <p class="mb-0 small text-muted">
                            <i class="fas fa-lightbulb me-1"></i>
                            ${moment.reason || 'Viral moment detected'}
                        </p>
                    </div>
                    <div class="col-md-4 text-end">
                        <div class="btn-group" role="group">
                            <button class="btn btn-outline-info btn-sm" onclick="previewClip('${clip.filename}')">
                                <i class="fas fa-play me-1"></i>
                                Preview
                            </button>
                            <a href="/api/download/${clip.filename}" class="btn btn-primary btn-sm" download>
                                <i class="fas fa-download me-1"></i>
                                Download
                            </a>
                        </div>
                    </div>
                </div>
            </div>
        `;
    });
    
    html += `
        <div class="text-center mt-4">
            <button class="btn btn-success btn-lg me-3" onclick="downloadAll()">
                <i class="fas fa-download me-2"></i>
                Download All Clips
            </button>
            <button class="btn btn-outline-primary btn-lg me-3" onclick="showAnalytics()">
                <i class="fas fa-chart-line me-2"></i>
                View Analytics
            </button>
            <button class="btn btn-outline-secondary btn-lg" onclick="resetForm()">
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

// Advanced analytics
function showAnalytics() {
    if (!analyticsData) return;
    
    const modal = new bootstrap.Modal(document.getElementById('analyticsModal'));
    
    // Prepare chart data
    const scores = analyticsData.clips.map(clip => clip.moment?.score || 0);
    const durations = analyticsData.clips.map(clip => clip.moment?.duration || 0);
    const labels = analyticsData.clips.map((_, index) => `Clip ${index + 1}`);
    
    // Score chart
    const scoreCtx = document.getElementById('scoreChart').getContext('2d');
    new Chart(scoreCtx, {
        type: 'bar',
        data: {
            labels: labels,
            datasets: [{
                label: 'Viral Score',
                data: scores,
                backgroundColor: 'rgba(54, 162, 235, 0.8)',
                borderColor: 'rgba(54, 162, 235, 1)',
                borderWidth: 2
            }]
        },
        options: {
            responsive: true,
            plugins: {
                title: {
                    display: true,
                    text: 'Viral Scores by Clip'
                }
            },
            scales: {
                y: {
                    beginAtZero: true,
                    max: 10
                }
            }
        }
    });
    
    // Duration chart
    const durationCtx = document.getElementById('durationChart').getContext('2d');
    new Chart(durationCtx, {
        type: 'doughnut',
        data: {
            labels: labels,
            datasets: [{
                data: durations,
                backgroundColor: [
                    '#FF6384',
                    '#36A2EB', 
                    '#FFCE56',
                    '#4BC0C0',
                    '#9966FF',
                    '#FF9F40'
                ]
            }]
        },
        options: {
            responsive: true,
            plugins: {
                title: {
                    display: true,
                    text: 'Clip Durations Distribution'
                }
            }
        }
    });
    
    modal.show();
}

// Utility functions
function formatTime(seconds) {
    const mins = Math.floor(seconds / 60);
    const secs = Math.floor(seconds % 60);
    return `${mins}:${secs.toString().padStart(2, '0')}`;
}

function isValidYouTubeUrl(url) {
    const regex = /^(https?:\/\/)?(www\.)?(youtube\.com\/watch\?v=|youtu\.be\/)[a-zA-Z0-9_-]{11}/;
    return regex.test(url);
}

// Enhanced alert system
function showAdvancedAlert(type, message) {
    const alertDiv = document.getElementById('systemAlert');
    alertDiv.className = `alert alert-${type} slide-in-up`;
    alertDiv.querySelector('#systemMessage').innerHTML = message;
    alertDiv.classList.remove('d-none');
    
    // Auto-hide success/info alerts
    if (type === 'success' || type === 'info') {
        setTimeout(() => {
            alertDiv.classList.add('d-none');
        }, 5000);
    }
}

// System check (enhanced)
async function checkSystem() {
    try {
        const response = await fetch('/api/system-check');
        const result = await response.json();
        
        if (response.ok) {
            updateSystemStatus(result);
        } else {
            showAdvancedAlert('danger', 'System check failed: ' + result.error);
        }
    } catch (error) {
        showAdvancedAlert('warning', 'Could not check system status: ' + error.message);
    }
}

function updateSystemStatus(status) {
    let alertClass = 'success';
    let message = '<i class="fas fa-check-circle me-2"></i>All systems ready! Parallel processing enabled.';
    
    if (!status.dependencies_ok || !status.ffmpeg_ok || !status.recommended_model) {
        alertClass = 'warning';
        message = '<i class="fas fa-exclamation-triangle me-2"></i>Some requirements missing. ';
        message += '<button class="btn btn-sm btn-outline-warning ms-2" onclick="showSystemModal()">View Details</button>';
    }
    
    showAdvancedAlert(alertClass, message);
    window.systemStatus = status;
}

// Additional utility functions
function previewClip(filename) {
    showAdvancedAlert('info', `Preview functionality coming soon for: ${filename}`);
}

function downloadAll() {
    showAdvancedAlert('info', 'Bulk download functionality coming soon!');
}

function exportResults() {
    if (analyticsData) {
        const dataStr = JSON.stringify(analyticsData, null, 2);
        const dataBlob = new Blob([dataStr], {type: 'application/json'});
        const url = URL.createObjectURL(dataBlob);
        const link = document.createElement('a');
        link.href = url;
        link.download = 'viral_clips_results.json';
        link.click();
    }
}

function cancelProcessing() {
    if (currentJobId && statusInterval) {
        clearInterval(statusInterval);
        currentJobId = null;
        hideProgress();
        showAdvancedAlert('warning', 'Processing cancelled by user.');
    }
}

function resetForm() {
    document.getElementById('processForm').reset();
    document.getElementById('videoUrl').value = 'https://youtube.com/watch?v=dQw4w9WgXcQ';
    document.getElementById('scoreValue').textContent = '6.0';
    document.getElementById('resultsSection').classList.add('d-none');
    currentJobId = null;
    analyticsData = null;
    if (statusInterval) {
        clearInterval(statusInterval);
    }
}

// System modal and model installation (keeping existing functions)
function showSystemModal() {
    const modal = new bootstrap.Modal(document.getElementById('systemModal'));
    const content = document.getElementById('systemCheckContent');
    const status = window.systemStatus;
    
    let html = '';
    
    html += `
        <div class="system-check-item ${status.dependencies_ok ? 'success' : 'danger'}">
            <i class="fas fa-${status.dependencies_ok ? 'check' : 'times'} me-2"></i>
            <strong>Python Dependencies:</strong> ${status.dependencies_ok ? 'All installed' : 'Missing packages'}
        </div>
    `;
    
    html += `
        <div class="system-check-item ${status.ffmpeg_ok ? 'success' : 'danger'}">
            <i class="fas fa-${status.ffmpeg_ok ? 'check' : 'times'} me-2"></i>
            <strong>FFmpeg:</strong> ${status.ffmpeg_ok ? 'Installed' : 'Not found'}
        </div>
    `;
    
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
    
    content.innerHTML = html;
    modal.show();
}

async function installModel() {
    try {
        showAdvancedAlert('info', 'Starting model download... This may take a few minutes.');
        
        const response = await fetch('/api/install-model', {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json',
            },
            body: JSON.stringify({ model_name: 'llama3.2:3b' })
        });
        
        const result = await response.json();
        
        if (response.ok) {
            showAdvancedAlert('success', result.message);
            setTimeout(checkSystem, 5000);
        } else {
            throw new Error(result.error);
        }
        
    } catch (error) {
        showAdvancedAlert('danger', 'Model installation failed: ' + error.message);
    }
}