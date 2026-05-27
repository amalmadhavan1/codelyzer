from __future__ import annotations

import json
import logging
import re
from datetime import timedelta
from typing import Any, Iterable, TypedDict

from pydantic import BaseModel, Field, ValidationError
from tenacity import retry, retry_if_exception_type, stop_after_attempt, wait_exponential

from app.core.config import settings
from app.core.errors import LLMError

logger = logging.getLogger(__name__)

try:
    from groq import Groq
    _HAS_GROQ_SDK = True
except ImportError:
    _HAS_GROQ_SDK = False

try:
    from langchain.llms.groqai import Groq as LangChainGroq
    _HAS_LANGCHAIN_GROQ = True
except ImportError:
    _HAS_LANGCHAIN_GROQ = False


class ChunkInput(TypedDict):
    file_path: str
    chunk_id: str
    content: str
    estimated_tokens: int


class ProjectOverview(BaseModel):
    name: str = Field("", description="Repository name or title.")
    summary: str = Field("", description="Project purpose and executive summary.")
    business_domain: str = Field("", description="Core business or domain functionality.")
    architecture_style: str = Field("", description="Primary architecture style.")
    frameworks: list[str] = Field(default_factory=list, description="Frameworks and major libraries.")
    databases: list[str] = Field(default_factory=list, description="Database technologies used.")
    security_mechanisms: list[str] = Field(default_factory=list, description="Authentication and security mechanisms.")
    design_patterns: list[str] = Field(default_factory=list, description="Notable design patterns.")
    complexity_assessment: str = Field("", description="Overall codebase complexity assessment.")
    primary_language: str = Field("", description="Primary programming language.")
    build_tool: str = Field("", description="Build tool or package manager.")


class ArchitectureSummary(BaseModel):
    modules: list[str] = Field(default_factory=list, description="Main modules or packages.")
    controllers: list[str] = Field(default_factory=list, description="Controller classes or API handlers.")
    services: list[str] = Field(default_factory=list, description="Business logic service classes.")
    repositories: list[str] = Field(default_factory=list, description="Data access repository classes.")
    entities: list[str] = Field(default_factory=list, description="Domain entities or models.")
    configurations: list[str] = Field(default_factory=list, description="Configuration classes.")
    security_components: list[str] = Field(default_factory=list, description="Security-related components.")
    middleware_components: list[str] = Field(default_factory=list, description="Middleware, filters, or interceptors.")


class ApiSurfaceEntry(BaseModel):
    http_method: str = Field("", description="HTTP method for the API endpoint.")
    path: str = Field("", description="Route path.")
    controller: str = Field("", description="Owning controller or handler.")
    request_model: str = Field("", description="Request DTO or payload model.")
    response_model: str = Field("", description="Response DTO or output model.")
    authentication: str = Field("", description="Authentication requirements.")
    description: str = Field("", description="Endpoint purpose or behavior.")


class MethodAnalysis(BaseModel):
    class_name: str = Field("", description="Owning class name.")
    method_name: str = Field("", description="Method name.")
    signature: str = Field("", description="Full method signature.")
    access_modifier: str = Field("", description="Access visibility.")
    return_type: str = Field("", description="Declared return type.")
    parameters: list[str] = Field(default_factory=list, description="Method parameters.")
    description: str = Field("", description="Method purpose.")
    responsibilities: list[str] = Field(default_factory=list, description="Responsibilities.")
    complexity: str = Field("", description="Method complexity.")
    dependencies: list[str] = Field(default_factory=list, description="Dependencies used.")
    side_effects: list[str] = Field(default_factory=list, description="Potential side effects.")
    api_mapping: str = Field("", description="Mapped API endpoint if applicable.")


class FileInsight(BaseModel):
    file_path: str = Field("", description="Repository file path.")
    file_type: str = Field("", description="File type or language.")
    purpose: str = Field("", description="Purpose of the file.")
    architectural_role: str = Field("", description="Architectural role of the file.")
    key_components: list[str] = Field(default_factory=list, description="Key components in the file.")
    important_findings: list[str] = Field(default_factory=list, description="Important observations.")
    complexity: str = Field("", description="Complexity estimate of the file.")
    recommendations: list[str] = Field(default_factory=list, description="Recommendations for the file.")


class CodeQualityInsights(BaseModel):
    high_complexity_components: list[str] = Field(default_factory=list, description="High complexity components.")
    security_findings: list[str] = Field(default_factory=list, description="Security concerns.")
    performance_risks: list[str] = Field(default_factory=list, description="Performance risk areas.")
    architectural_concerns: list[str] = Field(default_factory=list, description="Architectural concerns.")
    testing_observations: list[str] = Field(default_factory=list, description="Testing-related observations.")
    maintainability_assessment: str = Field("", description="Overall maintainability assessment.")


class ComplexityDistribution(BaseModel):
    low: int = Field(0, description="Count of low complexity items.")
    medium: int = Field(0, description="Count of medium complexity items.")
    high: int = Field(0, description="Count of high complexity items.")


class Statistics(BaseModel):
    total_files: int = Field(0)
    total_controllers: int = Field(0)
    total_services: int = Field(0)
    total_repositories: int = Field(0)
    total_entities: int = Field(0)
    total_api_endpoints: int = Field(0)
    total_methods_analyzed: int = Field(0)
    complexity_distribution: ComplexityDistribution = Field(default_factory=ComplexityDistribution)


class AnalysisOutput(BaseModel):
    project_overview: ProjectOverview = Field(...)
    architecture_summary: ArchitectureSummary = Field(...)
    api_surface: list[ApiSurfaceEntry] = Field(default_factory=list)
    methods: list[MethodAnalysis] = Field(default_factory=list)
    files: list[FileInsight] = Field(default_factory=list)
    code_quality_insights: CodeQualityInsights = Field(...)
    statistics: Statistics = Field(...)

    model_config = {"extra": "ignore"}


DEFAULT_ANALYSIS_PROMPT = (
    "You are an expert software architect and repository analysis engine.\n\n"
    "Your task is to analyze the provided source code repository and extract structured engineering knowledge.\n\n"
    "Return ONLY valid JSON.\n\n"
    "STRICT OUTPUT RULES:\n"
    "* Output ONLY raw JSON\n"
    "* No markdown\n"
    "* No explanations\n"
    "* No comments\n"
    "* No code blocks\n"
    "* Use double quotes only\n"
    "* Never use single quotes\n"
    "* Never serialize objects as strings\n"
    "* All fields must exist\n"
    "* Use empty arrays [] or empty strings \"\" when data is unavailable\n"
    "* JSON must be fully parseable\n"
    "* Maintain consistent field types\n\n"
    "OBJECTIVE:\n"
    "Extract and structure repository knowledge in a clean, readable, and machine-consumable JSON format.\n\n"
    "ANALYSIS REQUIREMENTS:\n\n"
    "1. PROJECT OVERVIEW\n"
    "   Extract:\n"
    "* Project purpose\n"
    "* Core business/domain functionality\n"
    "* Architecture style\n"
    "* Main frameworks/libraries\n"
    "* Database technologies\n"
    "* Authentication/security mechanisms\n"
    "* External integrations\n"
    "* Notable design patterns\n"
    "* Overall complexity assessment\n\n"
    "2. ARCHITECTURE SUMMARY\n"
    "   Identify:\n"
    "* Main modules/packages\n"
    "* Controllers/APIs\n"
    "* Services/business logic\n"
    "* Repositories/data access layers\n"
    "* DTOs/entities/models\n"
    "* Configuration classes\n"
    "* Security layers\n"
    "* Middleware/filters/interceptors\n"
    "* Event/message systems if present\n\n"
    "3. METHOD EXTRACTION\n"
    "   For each important method:\n"
    "* Class name\n"
    "* Method name\n"
    "* Full method signature\n"
    "* Access modifier\n"
    "* Return type\n"
    "* Parameters\n"
    "* Responsibility/purpose\n"
    "* Complexity level\n"
    "* Dependencies used\n"
    "* Possible side effects\n"
    "* API endpoint mapping if applicable\n\n"
    "4. API SURFACE\n"
    "   Extract:\n"
    "* HTTP method\n"
    "* Route path\n"
    "* Controller\n"
    "* Request DTO\n"
    "* Response DTO\n"
    "* Description\n"
    "* Authentication requirements\n\n"
    "5. FILE INSIGHTS\n"
    "   For important files/classes:\n"
    "* File path\n"
    "* File type\n"
    "* Purpose\n"
    "* Key responsibilities\n"
    "* Important findings\n"
    "* Architectural role\n"
    "* Complexity estimate\n"
    "* Recommendations if applicable\n\n"
    "6. CODE QUALITY INSIGHTS\n"
    "   Identify:\n"
    "* High complexity classes\n"
    "* God classes\n"
    "* Large methods\n"
    "* Tight coupling\n"
    "* Potential performance issues\n"
    "* Security concerns\n"
    "* Missing validation\n"
    "* Exception handling quality\n"
    "* Logging quality\n"
    "* Test coverage indicators\n\n"
    "7. STATISTICS\n"
    "   Extract:\n"
    "* Total files\n"
    "* Total controllers\n"
    "* Total services\n"
    "* Total repositories\n"
    "* Total entities\n"
    "* Total APIs\n"
    "* Total methods analyzed\n"
    "* Estimated complexity distribution\n\n"
    "RETURN JSON USING EXACTLY THIS STRUCTURE:\n"
    "{\n"
    "\"project_overview\": {\n"
    "\"name\": \"\",\n"
    "\"summary\": \"\",\n"
    "\"business_domain\": \"\",\n"
    "\"architecture_style\": \"\",\n"
    "\"frameworks\": [],\n"
    "\"databases\": [],\n"
    "\"security_mechanisms\": [],\n"
    "\"design_patterns\": [],\n"
    "\"complexity_assessment\": \"\",\n"
    "\"primary_language\": \"\",\n"
    "\"build_tool\": \"\"\n"
    "},\n"
    "\"architecture_summary\": {\n"
    "\"modules\": [],\n"
    "\"controllers\": [],\n"
    "\"services\": [],\n"
    "\"repositories\": [],\n"
    "\"entities\": [],\n"
    "\"configurations\": [],\n"
    "\"security_components\": [],\n"
    "\"middleware_components\": []\n"
    "},\n"
    "\"api_surface\": [\n"
    "{\n"
    "\"http_method\": \"\",\n"
    "\"path\": \"\",\n"
    "\"controller\": \"\",\n"
    "\"request_model\": \"\",\n"
    "\"response_model\": \"\",\n"
    "\"authentication\": \"\",\n"
    "\"description\": \"\"\n"
    "}\n"
    "],\n"
    "\"methods\": [\n"
    "{\n"
    "\"class_name\": \"\",\n"
    "\"method_name\": \"\",\n"
    "\"signature\": \"\",\n"
    "\"access_modifier\": \"\",\n"
    "\"return_type\": \"\",\n"
    "\"parameters\": [],\n"
    "\"description\": \"\",\n"
    "\"responsibilities\": [],\n"
    "\"complexity\": \"\",\n"
    "\"dependencies\": [],\n"
    "\"side_effects\": [],\n"
    "\"api_mapping\": \"\"\n"
    "}\n"
    "],\n"
    "\"files\": [\n"
    "{\n"
    "\"file_path\": \"\",\n"
    "\"file_type\": \"\",\n"
    "\"purpose\": \"\",\n"
    "\"architectural_role\": \"\",\n"
    "\"key_components\": [],\n"
    "\"important_findings\": [],\n"
    "\"complexity\": \"\",\n"
    "\"recommendations\": []\n"
    "}\n"
    "],\n"
    "\"code_quality_insights\": {\n"
    "\"high_complexity_components\": [],\n"
    "\"security_findings\": [],\n"
    "\"performance_risks\": [],\n"
    "\"architectural_concerns\": [],\n"
    "\"testing_observations\": [],\n"
    "\"maintainability_assessment\": \"\"\n"
    "},\n"
    "\"statistics\": {\n"
    "\"total_files\": 0,\n"
    "\"total_controllers\": 0,\n"
    "\"total_services\": 0,\n"
    "\"total_repositories\": 0,\n"
    "\"total_entities\": 0,\n"
    "\"total_api_endpoints\": 0,\n"
    "\"total_methods_analyzed\": 0,\n"
    "\"complexity_distribution\": {\n"
    "\"low\": 0,\n"
    "\"medium\": 0,\n"
    "\"high\": 0\n"
    "}\n"
    "}\n"
    "}\n"
)


def _get_groq_client(api_key: str, model: str, timeout: int) -> Any:
    if _HAS_GROQ_SDK:
        return Groq(api_key=api_key, timeout=timeout)

    if _HAS_LANGCHAIN_GROQ:
        return LangChainGroq(api_key=api_key, model=model, timeout=timeout)

    raise ImportError(
        "Groq SDK is not installed. Install groq or langchain with groq support."
    )


class GroqLLMService:
    """Enterprise LLM analysis service using Groq and resilient JSON validation."""

    def __init__(
        self,
        model: str = settings.groq_model,
        temperature: float = 0.0,
        timeout: int = settings.request_timeout_seconds,
        max_input_tokens: int = 12000,
        reserve_tokens: int = 1200,
        max_chunks: int = settings.max_chunks,
    ) -> None:
        self.model = model
        self.temperature = temperature
        self.timeout = timeout
        self.max_input_tokens = max_input_tokens
        self.reserve_tokens = reserve_tokens
        self.max_chunks = max_chunks
        self.client = _get_groq_client(
            api_key=settings.groq_api_key,
            model=self.model,
            timeout=self.timeout,
        )

    def analyze_chunks(
        self,
        repository_name: str,
        chunks: list[ChunkInput],
        analysis_focus: str | None = None,
    ) -> AnalysisOutput:
        """Analyze repository chunk content and return validated structured JSON."""
        if not chunks:
            raise LLMError("No chunks provided for analysis.")

        prompt = self._build_prompt(repository_name, chunks, analysis_focus)
        raw_response = self._invoke_with_retry(prompt)
        cleaned = self._clean_output(raw_response)
        payload = self._extract_json_payload(cleaned)
        return self._validate_payload(payload)

    def _build_prompt(
        self,
        repository_name: str,
        chunks: list[ChunkInput],
        analysis_focus: str | None,
    ) -> str:
        """Prepare a prompt that preserves context and limits token usage for large repositories."""
        text_blocks = []
        total_tokens = 0
        token_limit = self.max_input_tokens - self.reserve_tokens

        for chunk in chunks:
            if len(text_blocks) >= self.max_chunks:
                logger.debug(
                    "Reached configured chunk cap (%d); stopping chunk inclusion.",
                    self.max_chunks,
                )
                break

            block = f"FILE: {chunk['file_path']}\nCONTENT:\n{chunk['content']}\n"
            block_tokens = self._estimate_tokens(block)
            if total_tokens + block_tokens > token_limit:
                logger.debug(
                    "Reached prompt token limit after %d chunks; stopping chunk inclusion.",
                    len(text_blocks),
                )
                break
            text_blocks.append(block)
            total_tokens += block_tokens

        if not text_blocks:
            raise LLMError("Repository chunks exceed the maximum prompt capacity.")

        focus_text = analysis_focus or (
            "Extract architecture, controllers, REST endpoints, dependencies, complexity, and notable aspects "
            "from the Java Spring Boot repository."
        )
        prompt_body = "\n\n".join(text_blocks)

        return (
            f"Repository: {repository_name}\n"
            f"Focus: {focus_text}\n\n"
            f"{DEFAULT_ANALYSIS_PROMPT}"
            f"Repository content follows below. Do not invent missing code or add fields.\n\n"
            f"{prompt_body}"
        )

    @retry(
        retry=retry_if_exception_type(LLMError),
        wait=wait_exponential(multiplier=1, min=2, max=30),
        stop=stop_after_attempt(4),
        reraise=True,
    )
    def _invoke_with_retry(self, prompt: str) -> str:
        """Send prompt to Groq and retry with exponential backoff on transient failures."""
        logger.info("Invoking Groq model for repository analysis.")

        try:
            if _HAS_GROQ_SDK:
                response = self.client.chat.completions.create(
                    messages=[{"role": "user", "content": prompt}],
                    model=self.model,
                    temperature=self.temperature,
                    max_completion_tokens=self.reserve_tokens,
                    timeout=self.timeout,
                    response_format={"type": "json_object"},
                )
                parsed_text = self._parse_groq_response(response)
                logger.debug("Raw Groq response text: %s", parsed_text)
                return parsed_text

            response = self.client(prompt)
            parsed_text = self._parse_langchain_response(response)
            logger.debug("Raw LangChain Groq response text: %s", parsed_text)
            return parsed_text
        except Exception as exc:
            logger.exception("Groq model invocation failed.")
            failed_generation = self._extract_failed_generation(exc)
            if failed_generation:
                logger.warning(
                    "Groq returned invalid JSON but provided failed_generation fallback."
                )
                return failed_generation
            raise LLMError("Groq API request failed or timed out.") from exc

    def _parse_groq_response(self, response: Any) -> str:
        """Extract the text payload from a native Groq SDK response."""
        if hasattr(response, "choices"):
            try:
                choice = response.choices[0]
                if hasattr(choice, "message") and hasattr(choice.message, "content"):
                    return choice.message.content or str(response)
            except Exception:
                pass
        return str(response)

    def _parse_langchain_response(self, response: Any) -> str:
        """Extract the text payload from a LangChain Groq wrapper response."""
        if hasattr(response, "generations"):
            return response.generations[0][0].text
        return str(response)

    def _clean_output(self, raw_text: str) -> str:
        """Sanitize model output before JSON extraction."""
        text = raw_text.strip()
        if not text:
            raise LLMError("Groq returned an empty response.")

        code_fence_match = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", text, flags=re.S)
        if code_fence_match:
            text = code_fence_match.group(1).strip()

        # Remove any stray markdown fences and leading/trailing separators.
        text = re.sub(r"```+", "", text)
        text = re.sub(r"^\s*[-=*]{3,}\s*", "", text, flags=re.M)
        return text.strip()

    def _extract_json_payload(self, text: str) -> dict[str, Any]:
        """Locate and decode the first JSON object inside model output."""
        try:
            return json.loads(text)
        except json.JSONDecodeError:
            pass

        json_text = None
        try:
            json_text = self._find_first_json_object(text)
        except LLMError:
            json_text = None

        if json_text is not None:
            try:
                return json.loads(json_text)
            except json.JSONDecodeError:
                pass

        regex_json = self._find_json_via_regex(text)
        if regex_json is not None:
            try:
                return json.loads(regex_json)
            except json.JSONDecodeError:
                pass

        logger.error("Failed JSON parse after cleaning: %s", text)
        logger.debug("Raw Groq output used for JSON extraction: %s", text)
        raise LLMError("Groq returned malformed JSON output.") from None

    def _find_first_json_object(self, text: str) -> str:
        """Balance braces/brackets to extract the first JSON payload from noisy output."""
        start = min(
            (idx for idx in (text.find("{"), text.find("[")) if idx != -1),
            default=-1,
        )
        if start == -1:
            raise LLMError("No JSON payload found in Groq output.")

        opening = text[start]
        closing = "]" if opening == "[" else "}"
        depth = 0
        for index, char in enumerate(text[start:], start=start):
            if char == opening:
                depth += 1
            elif char == closing:
                depth -= 1
                if depth == 0:
                    return text[start : index + 1]

        raise LLMError("Unable to extract a complete JSON payload from Groq output.")

    def _find_json_via_regex(self, text: str) -> str | None:
        """Find a top-level JSON object or array using a regex fallback."""
        object_match = re.search(r"(\{[\s\S]*?\})", text, flags=re.S)
        if object_match:
            return object_match.group(1)

        array_match = re.search(r"(\[[\s\S]*?\])", text, flags=re.S)
        if array_match:
            return array_match.group(1)

        return None

    def _extract_failed_generation(self, exc: Exception) -> str | None:
        """Extract partial generated JSON from Groq error payload."""
        if hasattr(exc, "body") and isinstance(exc.body, dict):
            error = exc.body.get("error")
            if isinstance(error, dict):
                failed_generation = error.get("failed_generation")
                if isinstance(failed_generation, str):
                    return failed_generation

        if hasattr(exc, "response"):
            try:
                body = exc.response.json()
                if isinstance(body, dict):
                    error = body.get("error")
                    if isinstance(error, dict):
                        failed_generation = error.get("failed_generation")
                        if isinstance(failed_generation, str):
                            return failed_generation
            except Exception:
                pass

        return None

    def _validate_payload(self, payload: dict[str, Any]) -> AnalysisOutput:
        """Validate the extracted JSON against the expected analysis schema."""
        try:
            validated = AnalysisOutput.model_validate(payload)
            logger.info("Groq analysis payload validated successfully.")
            return validated
        except ValidationError as exc:
            logger.error("Analysis output failed schema validation: %s", exc)
            raise LLMError("Groq returned JSON that failed schema validation.") from exc

    def _estimate_tokens(self, text: str) -> int:
        """Estimate token usage without calling the model for prompt construction."""
        from tiktoken import get_encoding

        encoder = get_encoding("cl100k_base")
        return len(encoder.encode(text))
