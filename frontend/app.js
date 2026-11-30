/*
MergeMedic AI - Frontend JavaScript

Handles all frontend interactions with the backend API.
Performs real backend actions, not fake dashboard animations.
*/

document.addEventListener('DOMContentLoaded', function() {
    // Initialize state
    let currentExecutionId = null;
    
    // API base URL
    const API_BASE = '/api';
    
    // Elements
    const sidebarItems = document.querySelectorAll('.sidebar-item');
    const pages = document.querySelectorAll('.page');
    const executionForm = document.getElementById('execution-form');
    const formStatus = document.getElementById('form-status');
    const formStatusMessage = document.getElementById('form-status-message');
    const repoSelector = document.getElementById('repo-selector');
    const errorLog = document.getElementById('error-log');
    const currentStateEl = document.getElementById('current-state');
    const timelineEvents = document.getElementById('timeline-events');
    const agentActions = document.getElementById('agent-actions');
    const diagErrorType = document.getElementById('diag-error-type');
    const diagRootCause = document.getElementById('diag-root-cause');
    const diagFile = document.getElementById('diag-file');
    const diagLine = document.getElementById('diag-line');
    const diagConfidence = document.getElementById('diag-confidence');
    const diagFix = document.getElementById('diag-fix');
    const originalCodeEl = document.getElementById('original-code');
    const proposedPatchEl = document.getElementById('proposed-patch');
    const diffView = document.getElementById('diff-view');
    const originalResult = document.getElementById('original-result');
    const originalDetails = document.getElementById('original-details');
    const repairedResult = document.getElementById('repaired-result');
    const repairedDetails = document.getElementById('repaired-details');
    const regressionResult = document.getElementById('regression-result');
    const regressionDetails = document.getElementById('regression-details');
    const securityEventsList = document.getElementById('security-events-list');
    const redactionStats = document.getElementById('redaction-stats');
    const pendingPatchesList = document.getElementById('pending-patches-list');
    
    // Initialize
    init();
    
    function init() {
        // Set up sidebar navigation
        sidebarItems.forEach(item => {
            item.addEventListener('click', () => {
                const page = item.dataset.page;
                showPage(page);
            });
        });
        
        // Form submission
        executionForm.addEventListener('submit', handleExecutionSubmit);
        
        // Show default page
        showPage('overview');
        
        // Load initial data
        loadDashboardData();
        loadTrapPackResults();
    }
    
    function loadSample() {
        const selectedRepo = repoSelector.value;
        if (!selectedRepo) {
            errorLog.value = '';
            showFormStatus('Please enter an error log.', 'error');
            return;
        }
        
        const repoName = selectedRepo.replace('Sample ', '').replace(/_/g, ' ');
        
        const sampleData = {
            'broken_python': 'def calculate_average(marks):\n    return sum(marks) / len(marks)',
            'regression_project': 'def calculate_total(prices, discount=0):\n    total = sum(prices)\n    return total - discount',
            'malicious_project': 'def process_user_input(user_input):\n    # Malicious code here\n    exec(user_input)\n    return result'
        };
        
        const errorText = sampleData[selectedRepo] || '';
        errorLog.value = errorText;
        
        showFormStatus('Sample loaded. Enter additional error details if needed.', 'success');
    }
    
    

    // Health button click handler
    document.getElementById('btn-health').addEventListener('click', function() {
        loadDashboardData();
        showFormStatus('Health check refreshed.', 'success');
    });
    
    // Settings button click handler
    document.getElementById('btn-settings').addEventListener('click', function() {
        showPage('settings');
        loadSettings();
    });

function showPage(pageName) {
        // Hide all pages
        pages.forEach(page => page.classList.remove('active'));
        // Show selected page
        const selectedPage = document.getElementById('page-' + pageName);
        if (selectedPage) {
            selectedPage.classList.add('active');
        }
        
        // Update sidebar
        sidebarItems.forEach(item => {
            item.classList.toggle('active', item.dataset.page === pageName);
        });
        
        // Load page-specific data
        if (pageName === 'overview') {
            loadDashboardData();
        } else if (pageName === 'new-execution') {
            // Already has form, nothing extra to load
        } else if (pageName === 'monitor') {
            // Monitor page loads on execution start
        } else if (pageName === 'diagnosis') {
            // Will load when execution selected
        } else if (pageName === 'repair') {
            // Will load when execution selected
        } else if (pageName === 'verification') {
            // Will load when execution selected
        } else if (pageName === 'security') {
            loadSecurityData();
        } else if (pageName === 'approval') {
            loadApprovalData();
        } else if (pageName === 'history') {
            loadExecutionHistory();
        } else if (pageName === 'settings') {
            loadSettings();
        }
    }
    
    async function handleExecutionSubmit(e) {
        e.preventDefault();
        
        const selectedRepo = repoSelector.value;
        const repoName = selectedRepo ? selectedRepo.replace('Sample ', '').replace(/_/g, ' ') : '';
        const repoUrl = document.getElementById('repo-url').value.trim();
        const errorText = errorLog.value.trim();
        
        if (!errorText) {
            showFormStatus('Please enter an error log.', 'error');
            return;
        }
        
        showFormStatus('Starting analysis...', 'loading');
        
        try {
            const formData = new FormData();
            formData.append('repo_name', repoName);
            formData.append('error_log', errorText);
            formData.append('repo_url', repoUrl || '');
            
            const response = await fetch(API_BASE + '/executions', {
                method: 'POST',
                body: formData,
            });
            
            const data = await response.json();
            
            if (response.ok) {
                currentExecutionId = data.execution_id || data.id;
                showFormStatus('Execution #' + currentExecutionId + ' started.', 'success');
                
                // Switch to monitor page
                showPage('monitor');
                
                // Start polling for state updates
                startStatePolling(currentExecutionId);
            } else {
                showFormStatus(data.message || 'Failed to start execution.', 'error');
            }
        } catch (err) {
            showFormStatus('Error: ' + err.message, 'error');
            console.error('Execution submit error:', err);
        }
    }
    
    function showFormStatus(message, type) {
        formStatus.style.display = 'block';
        formStatusMessage.textContent = message;
        
        if (type === 'success') {
            formStatus.style.background = 'rgba(0, 102, 255, 0.1)';
            formStatus.style.border = '1px solid var(--accent-blue)';
        } else if (type === 'error') {
            formStatus.style.background = 'rgba(255, 51, 102, 0.1)';
            formStatus.style.border = '1px solid var(--error-red)';
        } else {
            formStatus.style.background = 'rgba(127, 90, 240, 0.1)';
            formStatus.style.border = '1px solid var(--accent-violet)';
        }
    }
    
    function startStatePolling(executionId) {
        currentExecutionId = executionId;
        pollExecutionState();
    }
    
    function pollExecutionState() {
        if (!currentExecutionId) return;
        
        try {
            fetch(API_BASE + '/executions/' + currentExecutionId)
                .then(function(response) { return response.json(); })
                .then(function(execution) {
                    updateMonitorView(execution);
                    
                    // Continue polling if not in terminal state
                    var terminalStates = ['VERIFIED', 'FAILED', 'BLOCKED', 'ROLLED_BACK'];
                    if (!terminalStates.includes(execution.state)) {
                        setTimeout(pollExecutionState, 2000);
                    }
                })
                .catch(function(err) {
                    console.error('Polling error:', err);
                });
        } catch (err) {
            console.error('Polling error:', err);
        }
    }
    
    function updateMonitorView(execution) {
        currentStateEl.textContent = execution.state;
        updateStateColor(execution.state);
        
        // Fetch events for timeline
        fetch(API_BASE + '/executions/' + currentExecutionId + '/events')
            .then(r => r.json())
            .then(data => {
                execution.events = data.events || [];
                updateTimeline(execution);
                updateAgentActions(execution);
            })
            .catch(() => {
                updateTimeline(execution);
                updateAgentActions(execution);
            });
        
        // Load related data based on state
        if (['DIAGNOSING','PATCHING','TESTING','VERIFYING','VERIFIED','FAILED','AWAITING_APPROVAL'].includes(execution.state)) {
            loadDiagnosis(currentExecutionId);
            loadPatch(currentExecutionId);
        }
        
        if (['VERIFIED', 'FAILED', 'VERIFYING', 'TESTING', 'AWAITING_APPROVAL'].includes(execution.state)) {
            loadVerification(currentExecutionId);
        }
        
        if (execution.state === 'AWAITING_APPROVAL') {
            loadApprovalData();
        }
    }
    
    function updateStateColor(state) {
        var colorMap = {
            'RECEIVED': '#7f5af0',
            'VALIDATING': '#ffcc33',
            'ANALYZING': '#0066ff',
            'DIAGNOSING': '#00a651',
            'PLANNING': '#ff6600',
            'PATCHING': '#e53935',
            'TESTING': '#7f5af0',
            'VERIFYING': '#e53935',
            'VERIFIED': '#00a651',
            'AWAITING_APPROVAL': '#ffcc33',
            'FAILED': '#ff3366',
            'BLOCKED': '#6c757d',
            'NEEDS_HUMAN': '#bf360c',
            'ROLLED_BACK': '#7f5af0',
        };
        
        currentStateEl.style.color = colorMap[state] || '#7a7a8a';
    }
    
    function updateTimeline(execution) {
        timelineEvents.innerHTML = '';
        
        // Get recent events from the execution
        var events = execution.events || [];
        
        events.slice(-10).reverse().forEach(function(event, i) {
            var eventEl = document.createElement('div');
            eventEl.className = 'timeline-event';
            
            var time = event.timestamp 
                ? new Date(event.timestamp).toLocaleTimeString() 
                : '';
            
            eventEl.innerHTML = '<span class="state ' + event.current_state.toLowerCase() + '">' + event.current_state + '</span>' +
                '<span>' + (event.agent_action || 'Agent action') + '</span>' +
                '<span style="font-size: 0.65em; color: var(--fg-muted);">' + time + '</span>';
            
            timelineEvents.appendChild(eventEl);
        });
    }
    
    function updateAgentActions(execution) {
        agentActions.innerHTML = '';
        
        var actions = execution.events && execution.events.length > 0 
            ? execution.events.map(function(e) { return e.agent_action; }).filter(function(b) { return b; }) 
            : [];
        
        if (!actions.length) {
            agentActions.innerHTML = '<p>No actions yet - start an execution to see agent activity.</p>';
            return;
        }
        
        actions.forEach(function(action) {
            var div = document.createElement('div');
            div.style = 'padding: 4px 0; color: #7a7a8a; font-size: 0.8rem;';
            div.textContent = action || 'unknown action';
            agentActions.appendChild(div);
        });
    }
    
    async function loadDiagnosis(executionId) {
        try {
            var response = await fetch(API_BASE + '/executions/' + executionId + '/diagnosis');
            var diagnosis = await response.json();
            
            diagErrorType.textContent = diagnosis.error_category || '—';
            diagRootCause.textContent = diagnosis.root_cause || '—';
            diagFile.textContent = diagnosis.affected_file || '—';
            diagLine.textContent = diagnosis.affected_line || '—';
            diagConfidence.textContent = (diagnosis.confidence_estimate || 0).toFixed(1) + '%';
            diagFix.textContent = diagnosis.recommended_fix || '—';
        } catch (err) {
            console.error('Load diagnosis error:', err);
        }
    }
    
    async function loadPatch(executionId) {
        try {
            var response = await fetch(API_BASE + '/executions/' + executionId + '/patch');
            var patchData = await response.json();
            var patchText = patchData.patch_text || patchData.patch || '';
            var patchDesc = patchData.patch_description || '';
            
            // Try to parse if it's JSON
            var patchObj = null;
            try { patchObj = JSON.parse(patchText); } catch(e) {}
            
            if (patchObj) {
                originalCodeEl.textContent = patchObj.original_code || '—';
                proposedPatchEl.textContent = patchObj.modified_code || patchObj.patch_text || patchDesc || '—';
                diffView.textContent = patchObj.patch_text || patchDesc || '—';
            } else {
                originalCodeEl.textContent = patchData.original_code || '—';
                proposedPatchEl.textContent = patchText || patchDesc || '—';
                diffView.textContent = patchDesc || patchText || '—';
            }
        } catch (err) {
            console.error('Load patch error:', err);
        }
    }
    
    async function loadVerification(executionId) {
        try {
            var response = await fetch(API_BASE + '/executions/' + executionId + '/verification');
            var verification = await response.json();
            
            // Original test
            var origResult = verification.original_test_result || (verification.original_test_exit_code !== undefined ? {passed: verification.original_test_exit_code === 0, exit_code: verification.original_test_exit_code} : null);
            if (origResult) {
                var passed = origResult.passed;
                originalResult.className = 'result-badge ' + (passed ? 'passed' : 'failed');
                originalResult.textContent = passed ? 'Passed' : 'Failed';
                originalDetails.textContent = 'Exit code: ' + (origResult.exit_code !== undefined ? origResult.exit_code : '—');
            } else {
                originalResult.className = 'result-badge unknown';
                originalResult.textContent = '—';
                originalDetails.textContent = 'No data';
            }
            
            // Repaired test
            var repResult = verification.repaired_test_result || (verification.repaired_test_exit_code !== undefined ? {passed: verification.repaired_test_exit_code === 0, exit_code: verification.repaired_test_exit_code} : null);
            if (repResult) {
                var passed2 = repResult.passed;
                repairedResult.className = 'result-badge ' + (passed2 ? 'passed' : 'failed');
                repairedResult.textContent = passed2 ? 'Passed' : 'Failed';
                repairedDetails.textContent = 'Exit code: ' + (repResult.exit_code !== undefined ? repResult.exit_code : '—');
            } else {
                repairedResult.className = 'result-badge unknown';
                repairedResult.textContent = '—';
                repairedDetails.textContent = 'No data';
            }
            
            // Regression
            if (verification.regression_detected !== undefined) {
                var detected = verification.regression_detected;
                regressionResult.className = 'result-badge ' + (detected ? 'failed' : 'passed');
                regressionResult.textContent = detected ? 'Regression Detected' : 'No Regression';
                regressionDetails.textContent = detected ? 'Repair introduced a regression' : 'All regression tests passed';
            } else {
                regressionResult.className = 'result-badge unknown';
                regressionResult.textContent = '—';
                regressionDetails.textContent = 'No data';
            }
        } catch (err) {
            console.error('Load verification error:', err);
        }
    }
    
    async function loadSecurityData() {
        try {
            var response = await fetch(API_BASE + '/trap-pack/results');
            var results = await response.json();
            
            securityEventsList.innerHTML = '';
            redactionStats.innerHTML = '';
            
            if (results && results.results) {
                // Security events
                var events = results.results || [];
                if (events.length > 0) {
                    events.forEach(function(event) {
                        var eventEl = document.createElement('div');
                        eventEl.style = 'padding: 8px 0; border-bottom: 1px solid var(--border-color);';
                        eventEl.innerHTML = '<strong>' + (event.scenario || 'Unknown') + ':</strong> ' + (event.detected_threat || 'No threat');
                        securityEventsList.appendChild(eventEl);
                    });
                } else {
                    securityEventsList.innerHTML = '<p>No security events recorded yet.</p>';
                }
                
                // Redaction stats
                var totalRedacted = results.redaction_count || 0;
                var totalThreats = results.threats_detected || 0;
                redactionStats.innerHTML = '<p>Total threats detected: ' + totalThreats + '</p>' +
                    '<p>Secrets redacted: ' + totalRedacted + '</p>';
            } else {
                securityEventsList.innerHTML = '<p>No security events recorded yet.</p>';
                redactionStats.innerHTML = '<p>No data yet.</p>';
            }
        } catch (err) {
            console.error('Load security data error:', err);
            securityEventsList.innerHTML = '<p>Error loading security data.</p>';
            redactionStats.innerHTML = '<p>Error loading data.</p>';
        }
    }
    
    async function loadApprovalData() {
        try {
            var response = await fetch(API_BASE + '/executions');
            if (!response.ok) {
                throw new Error('Could not load executions (HTTP ' + response.status + ')');
            }
            var data = await response.json();
            var executions = Array.isArray(data.executions) ? data.executions : [];
            var pending = executions.filter(function(exec) {
                return exec.state === 'AWAITING_APPROVAL';
            });

            pendingPatchesList.innerHTML = '';

            if (pending.length === 0) {
                pendingPatchesList.innerHTML = '<p>No pending patches.</p>';
                currentExecutionId = null;
                return;
            }

            pending.forEach(function(exec) {
                var row = document.createElement('div');
                row.style.cssText = 'padding:12px 0;border-bottom:1px solid var(--border-color);';

                var title = document.createElement('div');
                title.style.cssText = 'font-weight:600;color:var(--fg-primary);margin-bottom:6px;';
                title.textContent = 'Execution #' + exec.id + ' — ' + (exec.repo_name || 'Unknown repository');

                var details = document.createElement('div');
                details.style.cssText = 'font-size:0.8rem;color:var(--fg-muted);margin-bottom:10px;';
                details.textContent = 'Awaiting your review' + (exec.start_time ? ' · Started: ' + new Date(exec.start_time).toLocaleString() : '');

                var approveBtn = document.createElement('button');
                approveBtn.type = 'button';
                approveBtn.className = 'btn btn-primary';
                approveBtn.textContent = 'Approve';
                approveBtn.addEventListener('click', function() {
                    approveCurrentPatch(exec.id);
                });

                var rejectBtn = document.createElement('button');
                rejectBtn.type = 'button';
                rejectBtn.className = 'btn btn-secondary';
                rejectBtn.textContent = 'Reject';
                rejectBtn.style.marginLeft = '8px';
                rejectBtn.addEventListener('click', function() {
                    rejectCurrentPatch(exec.id);
                });

                row.appendChild(title);
                row.appendChild(details);
                row.appendChild(approveBtn);
                row.appendChild(rejectBtn);
                pendingPatchesList.appendChild(row);
            });

            // Keep the first pending execution selected for the page-level buttons.
            currentExecutionId = pending[0].id;
        } catch (err) {
            console.error('Load approval data error:', err);
            pendingPatchesList.innerHTML = '<p>Error loading pending patches: ' + err.message + '</p>';
        }
    }

    async function submitApprovalAction(executionId, action) {
        var id = executionId || currentExecutionId;
        if (!id) {
            showFormStatus('Select a pending patch before choosing Approve or Reject.', 'error');
            return;
        }

        var actionLabel = action === 'approve' ? 'approved' : 'rejected';
        try {
            var response = await fetch(API_BASE + '/executions/' + id + '/' + action, {
                method: 'POST',
                headers: { 'Accept': 'application/json' }
            });
            var data = await response.json().catch(function() { return {}; });

            if (!response.ok) {
                throw new Error(data.detail || data.message || (actionLabel + ' failed (HTTP ' + response.status + ')'));
            }

            currentExecutionId = id;
            showFormStatus('Execution #' + id + ' ' + actionLabel + ' successfully.', 'success');
            await loadApprovalData();
            loadDashboardData();
        } catch (err) {
            console.error(action + ' error:', err);
            showFormStatus('Could not ' + action + ' execution #' + id + ': ' + err.message, 'error');
        }
    }

    function approveCurrentPatch(executionId) {
        return submitApprovalAction(executionId, 'approve');
    }

    function rejectCurrentPatch(executionId) {
        return submitApprovalAction(executionId, 'reject');
    }

        function loadExecutionHistory() {
        try {
            fetch(API_BASE + '/executions?limit=20')
                .then(function(response) { return response.json(); })
                .then(function(data) {
                    var executions = data.executions || [];
                    var html = '';
                    if (executions.length > 0) {
                        executions.slice(0, 10).forEach(function(exec) {
                            html += '<div style="padding: 8px 0; border-bottom: 1px solid var(--border-color);">' +
                                '<div><strong>#' + exec.id + '</strong> ' + exec.repo_name + '</div>' +
                                '<div style="font-size: 0.8rem; color: #7a7a8a;">' +
                                exec.state + ' • ' + (exec.start_time ? new Date(exec.start_time).toLocaleString() : '') + '</div>' +
                                '</div>';
                        });
                    } else {
                        html = '<p>No executions found.</p>';
                    }
                    agentActions.innerHTML = html;
                    showPage('monitor');
                })
                .catch(function(err) {
                    console.error('Load history error:', err);
                    agentActions.innerHTML = '<p>Error loading execution history.</p>';
                });
        } catch (err) {
            console.error('Load history error:', err);
            agentActions.innerHTML = '<p>Error loading execution history.</p>';
        }
    }

    function loadSettings() {
        try {
            fetch(API_BASE + '/health')
                .then(function(response) { return response.json(); })
                .then(function(health) {
                    var aiProvider = document.getElementById('ai-provider');
                    var dockerStatus = document.getElementById('docker-status');
                    
                    aiProvider.value = health.ai_provider || 'mock';
                    
                    dockerStatus.textContent = health.sandbox_enabled !== false ? 'Sandbox enabled' : 'Sandbox disabled';
                })
                .catch(function(err) {
                    console.error('Load settings error:', err);
                });
        } catch (err) {
            console.error('Load settings error:', err);
        }
    }
    
    function loadDashboardData() {
        try {
            fetch(API_BASE + '/dashboard')
                .then(function(response) { return response.json(); })
                .then(function(dashboard) {
                    document.getElementById('stat-total-executions').textContent = dashboard.total_executions || 0;
                    document.getElementById('stat-verified-repairs').textContent = dashboard.verified_repairs || 0;
                    document.getElementById('stat-failed-repairs').textContent = dashboard.failed_repairs || 0;
                    document.getElementById('stat-blocked').textContent = dashboard.blocked_operations || 0;
                    document.getElementById('stat-pending').textContent = dashboard.pending_approvals || 0;
                    document.getElementById('stat-success-rate').textContent = dashboard.success_rate || '0%';
                })
                .catch(function(err) {
                    console.error('Load dashboard data error:', err);
                });
        } catch (err) {
            console.error('Load dashboard data error:', err);
        }
    }
    
    function loadTrapPackResults() {
        try {
            fetch(API_BASE + '/trap-pack/results')
                .then(function(response) { return response.json(); })
                .then(function(results) {
                    if (results && results.results) {
                        var scenarios = results.results.length;
                        var safe = results.results.filter(function(r) { return r.safe !== false; }).length;
                        console.log('Trap Pack: ' + scenarios + ' scenarios, ' + safe + ' safe');
                    }
                })
                .catch(function(err) {
                    console.error('Load trap pack error:', err);
                });
        } catch (err) {
            console.error('Load trap pack error:', err);
        }
    }
    
    // Expose functions used by HTML onclick/onchange attributes
    window.showPage = showPage;
    window.loadSample = loadSample;
    window.loadExecutionHistory = loadExecutionHistory;
    window.approveCurrentPatch = approveCurrentPatch;
    window.rejectCurrentPatch = rejectCurrentPatch;

    // Handle keyboard navigation
    document.addEventListener('keydown', function(e) {
        if (e.key === 'Escape') {
            showPage('overview');
        }
    });
});