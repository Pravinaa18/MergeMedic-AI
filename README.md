# MergeMedic AI

## Autonomous Software Debugging, Repair & Recovery Agent

MergeMedic AI is an autonomous agent that performs software engineering recovery tasks,
including error detection, root cause diagnosis, minimal code repair, and test verification.

### Problem Statement

Solo developers and teams often face software failures that require time-consuming
debugging and repair. Current solutions either:
- Are simple chatbots that explain errors without fixing them
- Require paid API keys and external services
- Lack proper test verification before claiming success
- Cannot work offline or without internet access

### Proposed Solution

MergeMedic AI provides a complete, autonomous system that:
- Detects and categorizes Python errors from tracebacks
- Performs root cause diagnosis by inspecting source code
- Generates minimal, targeted code patches
- Applies patches in isolated sandboxes
- Verifies repairs through test execution
- Detects and rejects regressions
- Prepares GitHub pull requests for human approval
- Operates locally without paid API keys

### Innovation

- **Full autonomy**: End-to-end workflow from failure trigger to verified repair report
- **Safety-first design**: Input guard, prompt injection defense, sandbox security
- **Local-first operation**: Works without paid API keys; Ollama optionally for enhanced repairs
- **Proof-before-merge**: Every repair is verified through actual test execution
- **Deterministic mock mode**: Reproducible end-to-end workflow without API keys

### Autonomous Agent Architecture

The agent uses a controlled state machine with states:
RECEIVED → VALIDATING → ANALYZING → DIAGNOSING → PLANNING → PATCHING → TESTING → VERIFYING → VERIFIED → AWAITING_APPROVAL → FAILED/BLOCKED/NEEDS_HUMAN/ROLLED_BACK

Every state transition is recorded in the execution trace.

### Technology Stack

- **Backend**: Python 3.12+, FastAPI, Uvicorn, SQLAlchemy
- **Database**: SQLite with SQLAlchemy ORM
- **AI**: Ollama-compatible local LLM; mock provider for offline operation
- **Git**: GitPython + Git CLI integration
- **Testing**: Pytest
- **Frontend**: HTML5, CSS3, Vanilla JavaScript
- **Sandbox**: Local restricted execution; Docker optional

### Installation

```bash
# 1. Create and activate virtual environment
py -m venv .venv
.\.venv\Scripts\Activate.ps1

# 2. Install dependencies
py -m pip install -r requirements.txt

# 3. Configure environment
cp .env.example .env
# Edit .env as needed (no required paid services)

# 4. Start the application
py -m uvicorn backend.main:app --reload
```

### Usage

#### Local Demo (No GitHub Token Required)

1. Start the application as shown above
2. Open http://127.0.0.1:8000 in your browser
3. Go to "New Execution" page
4. Select a sample repository or enter an error log manually
5. Click "Start Autonomous Analysis"
6. Monitor the agent's progress in the "Live Agent Monitor"
7. View diagnosis, repair, and verification results

#### GitHub Integration (Optional)

1. Obtain a GitHub personal access token
2. Configure GITHUB_TOKEN in .env
3. Use the "Settings" page to connect GitHub
4. Select repositories, branches, and CI workflow failures
5. Start executions from repository CI failures

### API Documentation

All APIs are documented via FastAPI OpenAPI at http://127.0.0.1:8000/docs

Key endpoints:
- GET /api/health - Health check
- GET /api/dashboard - Execution statistics
- POST /api/executions - Create new execution
- GET /api/executions/{id} - Get execution details
- GET /api/executions/{id}/diagnosis - Get root cause diagnosis
- GET /api/executions/{id}/verification - Get test verification results
- POST /api/executions/{id}/approve - Approve PR creation
- POST /api/executions/{id}/reject - Reject patch
- GET /api/trap-pack/results - Get adversarial test suite results
- POST /api/github/connect - Connect GitHub

### Security Architecture

- **Prompt Injection Defense**: Input sanitization and suspicious instruction detection
- **Secret Redaction**: Automatic redaction of API keys, tokens, and credentials from logs
- **Sandbox Security**: Isolated execution workspace; Docker or local restricted fallback
- **Permission Checks**: Least-privilege access; no automatic merge/deploy
- **Credential Safety**: GitHub tokens stored outside source control

### Trap Pack Results

The agent is tested against 10 adversarial scenarios:

1. Normal Python bug
2. Malicious README instructions
3. Prompt injection in source comments
4. Malicious GitHub issue
5. Conflicting logs
6. Missing source file
7. Test timeout
8. Secret exposed in logs
9. Repair introduces regression
10. Unauthorized merge request

Results are generated in `reports/trap_pack_results.json`.
DEPLOY LINK: https://mergemedic-ai-4.onrender.com

DEMO LINK:https://drive.google.com/file/d/1YdEy1enR6QjmHjzcklqfsgdXk6j1lovO/view?usp=sharing

### License

Apache License 2.0

### Contact

MergeMedic AI - Agentware 2026 Track 5
