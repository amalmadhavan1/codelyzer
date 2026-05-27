import json
import logging
from pathlib import Path
from typing import Iterable

from langchain.llms.groqai import Groq
from langchain.prompts import PromptTemplate

from app.core.config import settings
from app.core.errors import LLMError
from app.services.token_chunker import TokenAwareChunker
from app.utils.retry import retry_on_rate_limit

logger = logging.getLogger(__name__)


class LLManalyzer:
    def __init__(self) -> None:
        self.chunker = TokenAwareChunker(
            chunk_size=settings.chunk_size,
            overlap=settings.chunk_overlap,
        )
        self.llm = Groq(
            api_key=settings.groq_api_key,
            model=settings.groq_model,
            timeout=settings.request_timeout_seconds,
        )
        self.prompt_template = PromptTemplate(
            input_variables=["repo_name", "focus", "chunk_index", "chunk_text"],
            template=(
                "You are a codebase analysis assistant for Java Spring Boot repositories. "
                "Analyze the provided repository text and respond with valid JSON only. "
                "Do not include markdown formatting. Use keys: summary, findings, recommendations, metadata. "
                "Focus on architecture, dependency injection, configuration, cloud readiness, security, and maintainability.\n\n"
                "Repository: {repo_name}\n"
                "Focus: {focus}\n"
                "Chunk: {chunk_index}\n"
                "Text:\n{chunk_text}\n"
            ),
        )

    def analyze(self, repository_name: str, file_contents: list[tuple[Path, str]], focus: str) -> list[dict]:
        combined_text = self._prepare_repository_text(file_contents)
        chunks = self.chunker.chunk_text(combined_text)
        analysis_results: list[dict] = []

        if not chunks:
            raise LLMError("Unable to generate token-aware chunks for analysis.")

        for index, chunk_text in enumerate(chunks[: settings.max_chunks], start=1):
            prompt = self.prompt_template.format(
                repo_name=repository_name,
                focus=focus,
                chunk_index=index,
                chunk_text=chunk_text,
            )
            raw_response = self._invoke_llm(prompt)
            parsed_response = self._parse_json(raw_response, index)
            analysis_results.append(parsed_response)

        return analysis_results

    def _prepare_repository_text(self, file_contents: list[tuple[Path, str]]) -> str:
        builder = []
        for path, content in file_contents:
            builder.append(f"FILE: {path.relative_to(path.parents[len(path.parents) - 1])}\n")
            builder.append(content)
            builder.append("\n\n")
        return "".join(builder)

    @retry_on_rate_limit
    def _invoke_llm(self, prompt: str) -> str:
        logger.info("Sending prompt chunk to Groq model")
        try:
            response = self.llm(prompt)
        except Exception as exc:
            logger.exception("Groq LLM invocation failed")
            raise LLMError("Groq API request failed or was rate-limited") from exc

        if hasattr(response, "generations"):
            response_text = response.generations[0][0].text
        else:
            response_text = str(response)

        logger.debug("Raw model response: %s", response_text)
        return response_text

    def _parse_json(self, raw_text: str, chunk_index: int) -> dict:
        try:
            result = json.loads(raw_text)
            if not isinstance(result, dict):
                raise ValueError("Response body is not a JSON object.")
            result.setdefault("metadata", {})
            result["metadata"]["chunk_index"] = chunk_index
            return result
        except json.JSONDecodeError as exc:
            raise LLMError("LLM returned invalid JSON; check model prompt or tokenization.") from exc
        except ValueError as exc:
            raise LLMError(str(exc)) from exc
