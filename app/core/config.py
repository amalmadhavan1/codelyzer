from pathlib import Path
import tempfile
from pydantic import AnyUrl, Field
from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    app_name: str = "Codelyzer"
    app_version: str = "0.1.0"
    repo_workdir: Path = Path(tempfile.gettempdir()) / "codelyzer_workdir"
    groq_api_key: str
    groq_api_base: AnyUrl = Field("https://api.groq.com", env="GROQ_API_BASE")
    groq_model: str = "llama-3.3-70b-versatile"
    max_tokens: int = 1200
    chunk_size: int = 6000
    chunk_overlap: int = 200
    max_chunks: int = 20
    request_timeout_seconds: int = 300
    github_token: str | None = None
    ignored_directories: tuple[str, ...] = (".git", "target", "build", "node_modules")
    allowed_extensions: tuple[str, ...] = (".java", ".xml", ".yml", ".yaml", ".properties", ".md")

    class Config:
        env_file = ".env"
        env_file_encoding = "utf-8"
        case_sensitive = False


settings = Settings()
