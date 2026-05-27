import logging
import shutil
from pathlib import Path

from fastapi import APIRouter, BackgroundTasks, HTTPException, Request, status

from app.api.v1.schemas import AnalyzeRequest, AnalyzeResponse, HealthResponse, RootResponse
from app.core.config import settings
from app.core.errors import LLMError, RepositoryError, ScanError
from app.services.java_analysis_service import JavaAnalysisService

router = APIRouter()
logger = logging.getLogger(__name__)


def _normalize_repository_name(repo_url: str) -> str:
    normalized = Path(repo_url.rstrip("/")).stem
    return normalized[:-4] if normalized.endswith(".git") else normalized


def _cleanup_directory(path: Path) -> None:
    try:
        if path.exists():
            shutil.rmtree(path)
            logger.info("Cleaned up repository workspace: %s", path)
    except OSError as exc:
        logger.warning("Failed to remove workspace %s: %s", path, exc)


@router.get(
    "/",
    response_model=RootResponse,
    status_code=status.HTTP_200_OK,
    summary="API root",
    description="Returns service readiness and documentation metadata.",
)
async def root() -> RootResponse:
    return RootResponse(status="ready", version=settings.app_version, documentation="/docs")


@router.get(
    "/health",
    response_model=HealthResponse,
    status_code=status.HTTP_200_OK,
    summary="Health check",
    description="Returns the runtime status of the code analysis service.",
)
async def health_check() -> HealthResponse:
    return HealthResponse(status="ok", version=settings.app_version)


@router.post(
    "/analyze",
    response_model=AnalyzeResponse,
    status_code=status.HTTP_200_OK,
    summary="Analyze a GitHub repository",
    description=(
        "Clone a GitHub repository, scan Java Spring Boot files, chunk the code, "
        "analyze with Groq, and return a structured JSON analysis report."
    ),
)


async def analyze_repository(request: AnalyzeRequest, background_tasks: BackgroundTasks, http_request: Request) -> AnalyzeResponse:
    repository_name = _normalize_repository_name(str(request.repo_url))
    destination_root = settings.repo_workdir / "repositories"
    repository_path = destination_root / repository_name
    repository_already_present = (repository_path / ".git").exists()

    try:
        # Use application-scoped repository loader if available
        repo_loader = getattr(http_request.app.state, "repo_loader", None)
        if repo_loader is None:
            # fall back to ephemeral loader bound to destination_root for this request
            from app.services.repo_loader import RepositoryLoader

            repo_loader = RepositoryLoader(workdir=destination_root)

        documents = repo_loader.load_repository(str(request.repo_url), request.branch)
        if not documents:
            raise ScanError("No supported files were found in the repository.")

        analyzer = getattr(http_request.app.state, "java_analyzer", None)
        if analyzer is None:
            logger.warning("Java analysis service not attached to app state; creating ephemeral analyzer")
            analyzer = JavaAnalysisService()

        response_payload = analyzer.analyze_repository(
            repository_name=repository_name,
            documents=documents,
            analysis_focus=request.analysis_focus,
        )

        if not repository_already_present:
            background_tasks.add_task(_cleanup_directory, repository_path)

        return AnalyzeResponse(**response_payload)
    except RepositoryError as exc:
        logger.error("Repository failure: %s", exc)
        raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail=str(exc))
    except ScanError as exc:
        logger.warning("Scan failure: %s", exc)
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(exc))
    except LLMError as exc:
        logger.error("LLM analysis failure: %s", exc)
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=str(exc))
    except Exception as exc:
        logger.exception("Unexpected analysis error.")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Internal analysis service error.",
        )
