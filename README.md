# Codelyzer

A production-ready FastAPI service for automated analysis of GitHub codebases using LLMs. Codelyzer focuses on Java Spring Boot repositories and produces deterministic, structured JSON analysis using token-aware chunking and enterprise-grade LLM orchestration.

Contents
 - Project overview
 - Architecture and design
 - Installation and setup
 - API usage and examples
 - JSON output format
 - Chunking, token, and retry strategies
 - Assumptions, limitations, and future improvements

## Project overview

Codelyzer performs the following high-level steps:

- Clone a target GitHub repository (supports private repos via `GITHUB_TOKEN`).
- Recursively scan supported files and ignore build or VCS artifacts.
- Token-aware chunking of large files to preserve contextual integrity for the LLM.
- Send chunks to a Groq LLM (Llama 3.3 family) via a resilient service layer.
- Aggregate and validate the structured JSON output into a repository-level report.

Key goals:

- Deterministic, JSON-only model outputs
- Scale to large repositories with safe pre-splitting
- Enterprise-ready retries, logging, and configuration

## Architecture

- FastAPI application (`main.py`) with an app factory, startup/shutdown events and middleware.
- Modular services: repository loader, scanner, chunker, LLM service, JSON formatter.
- Centralized prompts and Pydantic models for schema validation.
- Application-scoped clients attached to `app.state` for dependency injection.

Diagram (high level):

Repository -> `repo_loader` -> `chunking_service` -> `groq_llm_service` -> `json_formatter` -> API response

## Technologies used

- Python 3.11+
- FastAPI (web framework)
- LangChain (prompt + LLM orchestration)
- Groq / Groq SDK (LLM provider)
- Llama 3.3 (model family: `llama-3.3-70b-versatile`)
- tiktoken (token counting)
- GitPython (repo cloning)
- Tenacity (retry/backoff)

## Installation

1. Create a virtual environment (Python 3.11+):

```bash
python -m venv .venv
source .venv/bin/activate  # or .venv\Scripts\activate on Windows
```

2. Install dependencies:

```bash
python -m pip install -r requirements.txt
```

If you prefer explicit Groq SDK installation, install:

```bash
python -m pip install groq
```

3. Copy the example env and set required variables:

```bash
cp .env.example .env
# Then edit .env and set GROQ_API_KEY and optionally GITHUB_TOKEN
```

## Setup

Required environment variables (see `.env.example`):

- `GROQ_API_KEY` — API key for Groq
- `GROQ_API_BASE` — Groq API base URL (default: https://api.groq.com)
- `GITHUB_TOKEN` — optional token for cloning private repos
- `CORS_ALLOWED_ORIGINS` — comma-separated origins for CORS

Run the server locally (development):

```bash
uvicorn main:app --reload --host 0.0.0.0 --port 8000
```

Or, use the built-in runner:

```bash
python -m main
```

## API Usage

POST /api/v1/analyze

Request JSON:

```json
{
  "repo_url": "https://github.com/example/spring-boot-repo",
  "branch": "main",
  "analysis_focus": "Focus on controllers, security, and DI patterns"
}
```

Successful response (abridged):

```json
{
  "project_overview": { /* project-level summary and counts */ },
  "architecture_summary": { /* layered architecture details */ },
  "files": [ /* per-file analysis objects */ ],
  "statistics": { /* numeric summary */ }
}
```

See the Pydantic models in `app/api/v1/schemas.py` for full response definitions.

## JSON output format

Top-level object:

```json
{
  "project_overview": { /* high-level summary */ },
  "architecture_summary": { /* architecture breakdown */ },
  "files": [ /* normalized file analyses */ ],
  "statistics": { /* aggregated metrics */ }
}
```

File entry example:

```json
{
  "file_path": "src/main/java/com/example/controller/UserController.java",
  "file_type": "java",
  "purpose": "REST controller for user management",
  "key_components": ["UserController", "UserService"],
  "important_findings": ["Missing input validation on /create endpoint"],
  "recommendations": ["Add request validation and global exception handling"]
}
```

## Chunking strategy and token management

- Primary chunker: `RecursiveCharacterTextSplitter` with token-aware `length_function` using `tiktoken`.
- Configured defaults for analysis: `chunk_size=12000`, `chunk_overlap=500` to balance context vs token limits.
- Extremely large files are pre-split into token-weighted blocks to avoid deep recursion and performance issues.
- Token estimation uses the same tokenizer as the LLM (`cl100k_base`) to ensure prompt sizing is accurate.

Design rationale:

- Large chunk sizes reduce cross-chunk context loss while keeping the number of LLM calls manageable.
- Overlap preserves boundary context for slices that may contain related declarations or method definitions.

## Retry strategy and rate limits

- LLM calls are wrapped with exponential backoff using `tenacity` (default: 4 attempts, exponential wait 2-30s).
- The retry decorator targets transient LLM or network errors and raises a clear `LLMError` after exhaustion.
- The service enforces `timeout` per LLM call configured via `settings.request_timeout_seconds`.

## Assumptions

- Target repositories are primarily Java Spring Boot projects.
- Supported file extensions: `.java`, `.xml`, `.yml`, `.yaml`, `.properties`, `.md`.
- The Groq LLM will return well-formed JSON when prompted deterministically; the service validates and rejects malformed JSON.

## Limitations

- Analysis is bounded by model context length; very large repositories will be summarized from selected chunks.
- LLM hallucinations are mitigated but not eliminated; outputs are validated and suspicious results flagged.
- The project currently requires a Groq-compatible SDK at runtime; if not present the app will fallback when possible.

## Future improvements

- Add a parallelized chunk-to-LLM batching pipeline to speed up large repository analysis.
- Add caching of previous analysis results keyed by commit hash.
- Add role-based access and job queue for asynchronous, long-running analyses.
- Add more robust schema versioning and diffable reports.

## Contributing

Contributions are welcome via pull requests. Please follow repository coding standards and add tests for new features.

## License

Add a license file to the project root to indicate the intended licensing for this codebase.

