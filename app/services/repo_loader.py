from __future__ import annotations

import logging
import shutil
from pathlib import Path
from typing import TypedDict

from git import GitCommandError, Repo

logger = logging.getLogger(__name__)

SUPPORTED_EXTENSIONS = (".java", ".xml", ".yml", ".properties", ".md")
IGNORED_DIRECTORIES = {".git", "target", "build", "node_modules", "__pycache__"}


class Document(TypedDict):
    file_path: str
    content: str
    file_type: str


class RepoLoaderError(Exception):
    "Base exception for repository loading failures."


class RepositoryCloneError(RepoLoaderError):
    "Raised when cloning a repository fails."


class RepositoryScanError(RepoLoaderError):
    "Raised when repository scanning fails."


class RepositoryLoader:
    """RepositoryLoader encapsulates cloning and scanning logic for a workspace.

    Usage:
        loader = RepositoryLoader(workdir=Path("/tmp/repos"))
        documents = loader.load_repository("https://github.com/owner/repo", branch="main")
    """

    def __init__(self, workdir: Path) -> None:
        self.workdir = workdir
        self.workdir.mkdir(parents=True, exist_ok=True)

    def repository_name(self, repo_url: str) -> str:
        normalized_url = repo_url.rstrip("/")
        name = Path(normalized_url).stem
        return name[:-4] if name.endswith(".git") else name

    def clone_repository(self, repo_url: str, destination: Path, branch: str | None = None) -> Path:
        destination = destination.resolve()
        destination.mkdir(parents=True, exist_ok=True)

        if (destination / ".git").exists():
            logger.info("Repository already cloned at %s; skipping clone.", destination)
            return destination

        if destination.exists() and any(destination.iterdir()):
            message = (
                "Destination '%s' exists and is not a Git repository. "
                "Remove or choose a different directory."
            )
            logger.error(message, destination)
            raise RepositoryCloneError(message % destination)

        clone_kwargs = {"depth": 1}
        if branch:
            clone_kwargs["branch"] = branch

        try:
            logger.info("Cloning repository %s into %s", repo_url, destination)
            Repo.clone_from(repo_url, destination, **clone_kwargs)
            return destination
        except GitCommandError as exc:
            logger.exception("Failed to clone repository %s", repo_url)
            raise RepositoryCloneError(f"Failed to clone repository '{repo_url}': {exc}") from exc

    def scan_repository(self, repository_path: Path) -> list[Document]:
        repository_path = repository_path.resolve()
        if not repository_path.exists() or not repository_path.is_dir():
            raise RepositoryScanError(f"Repository path does not exist: {repository_path}")

        documents: list[Document] = []
        for candidate in repository_path.rglob("*"):
            if candidate.is_dir():
                if _is_ignored(candidate):
                    logger.debug("Ignoring directory %s", candidate)
                    continue

            if candidate.is_file() and _should_process_file(candidate):
                try:
                    content = candidate.read_text(encoding="utf-8", errors="replace")
                    documents.append(
                        Document(
                            file_path=candidate.relative_to(repository_path).as_posix(),
                            content=content,
                            file_type=candidate.suffix.lower().lstrip("."),
                        )
                    )
                except OSError as exc:
                    logger.warning("Unable to read file %s; skipping. %s", candidate, exc)

        if not documents:
            raise RepositoryScanError("No supported files were found during repository scan.")

        logger.info("Scanned %d documents from %s", len(documents), repository_path)
        return documents

    def load_repository(self, repo_url: str, branch: str | None = None) -> list[Document]:
        repository_path = self.workdir / self.repository_name(repo_url)
        self.clone_repository(repo_url, repository_path, branch)
        return self.scan_repository(repository_path)

    def cleanup(self, repo_path: Path | str) -> None:
        """Remove a cloned repository from the workdir.

        `repo_path` may be either a `Path` to the repository directory or the
        original `repo_url` used for cloning — in the latter case the stored
        repository folder under `self.workdir` will be removed.
        """
        if isinstance(repo_path, str):
            if repo_path.startswith("http://") or repo_path.startswith("https://"):
                repo_path = self.workdir / self.repository_name(repo_path)
            else:
                repo_path = Path(repo_path)

        repo_path = Path(repo_path).resolve()
        if repo_path.exists():
            logger.info("Removing repository at %s", repo_path)
            shutil.rmtree(repo_path, ignore_errors=True)
        else:
            logger.debug("Repository path does not exist, skipping cleanup: %s", repo_path)


def _is_ignored(path: Path) -> bool:
    return any(part in IGNORED_DIRECTORIES for part in path.parts)


def _should_process_file(path: Path) -> bool:
    return path.suffix.lower() in SUPPORTED_EXTENSIONS
