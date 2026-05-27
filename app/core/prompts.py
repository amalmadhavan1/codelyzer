from __future__ import annotations

from typing import TypedDict


class PromptSpec(TypedDict):
    name: str
    description: str
    template: str
    schema_example: str


COMMON_INSTRUCTIONS = (
    "You are an expert Java Spring Boot code analyst.\n"
    "Analyze only the provided repository content and return strictly valid JSON.\n"
    "Do not add any markdown, natural language explanation, or code fences.\n"
    "If a field cannot be determined exactly, return an empty string or empty array.\n"
    "Do not hallucinate packages, classes, or endpoints not present in the content.\n"
    "Use deterministic output keys and preserve the JSON structure exactly.\n"
)


REPOSITORY_SUMMARY_SCHEMA = '''{
  "project_summary": "string",
  "architecture_patterns": ["string"],
  "main_modules": ["string"],
  "runtime_components": ["string"],
  "dependencies_overview": ["string"],
  "notable_risks": ["string"]
}'''

FILE_ANALYSIS_SCHEMA = '''{
  "file_path": "string",
  "file_type": "string",
  "purpose": "string",
  "key_components": ["string"],
  "important_findings": ["string"],
  "recommendations": ["string"]
}'''

ENDPOINT_EXTRACTION_SCHEMA = '''{
  "rest_endpoints": [
    {
      "http_method": "string",
      "path": "string",
      "controller": "string",
      "security": "string",
      "description": "string"
    }
  ]
}'''

COMPLEXITY_ANALYSIS_SCHEMA = '''{
  "complexity_score": "string",
  "maintainability": "string",
  "technical_debt_areas": ["string"],
  "key_hotspots": ["string"],
  "recommendations": ["string"]
}'''


REPOSITORY_SUMMARY_PROMPT: PromptSpec = {
    "name": "repository_summary",
    "description": "Summarizes the overall Java Spring Boot repository architecture, components, and risks.",
    "template": (
        f"{COMMON_INSTRUCTIONS}"
        "Focus on the Spring Boot application structure, module responsibilities, dependency surface, and any configuration patterns.\n"
        "Only return a JSON object with the keys: project_summary, architecture_patterns, main_modules, runtime_components, dependencies_overview, notable_risks.\n"
        "Example schema:\n"
        f"{REPOSITORY_SUMMARY_SCHEMA}\n"
        "Analyze the repository content below and return the JSON object exactly.\n\n"
        "Repository content:\n{repository_text}"
    ),
    "schema_example": REPOSITORY_SUMMARY_SCHEMA,
}

FILE_ANALYSIS_PROMPT: PromptSpec = {
    "name": "file_analysis",
    "description": "Analyzes a single file and extracts its role, risks, and recommendations.",
    "template": (
        f"{COMMON_INSTRUCTIONS}"
        "Review the given file content and identify its purpose in a Java Spring Boot app.\n"
        "Output a JSON object with the keys: file_path, file_type, purpose, key_components, important_findings, recommendations.\n"
        "Example schema:\n"
        f"{FILE_ANALYSIS_SCHEMA}\n"
        "Do not infer missing classes or methods. Always use exact field names.\n\n"
        "File path: {file_path}\n"
        "File content:\n{file_content}"
    ),
    "schema_example": FILE_ANALYSIS_SCHEMA,
}

ENDPOINT_EXTRACTION_PROMPT: PromptSpec = {
    "name": "endpoint_extraction",
    "description": "Extracts Spring Boot REST endpoints from controller and configuration files.",
    "template": (
        f"{COMMON_INSTRUCTIONS}"
        "Identify REST endpoints declared in the provided Java Spring Boot content.\n"
        "Output only a JSON object with the key rest_endpoints, where each endpoint includes http_method, path, controller, security, and description.\n"
        "Example schema:\n"
        f"{ENDPOINT_EXTRACTION_SCHEMA}\n"
        "If the repository has no REST controllers, return rest_endpoints as an empty array.\n\n"
        "Content:\n{repository_text}"
    ),
    "schema_example": ENDPOINT_EXTRACTION_SCHEMA,
}

COMPLEXITY_ANALYSIS_PROMPT: PromptSpec = {
    "name": "complexity_analysis",
    "description": "Evaluates code complexity, maintainability, and technical debt in the repository.",
    "template": (
        f"{COMMON_INSTRUCTIONS}"
        "Estimate the codebase complexity and maintainability based on the Java Spring Boot repository content.\n"
        "Output only valid JSON with the keys: complexity_score, maintainability, technical_debt_areas, key_hotspots, recommendations.\n"
        "Example schema:\n"
        f"{COMPLEXITY_ANALYSIS_SCHEMA}\n"
        "Do not speculate about unknown implementation details. Use conservative conclusions.\n\n"
        "Repository content:\n{repository_text}"
    ),
    "schema_example": COMPLEXITY_ANALYSIS_SCHEMA,
}


def get_prompt_spec(prompt_name: str) -> PromptSpec:
    """Return one of the predefined prompt specs by name."""
    mapping = {
        "repository_summary": REPOSITORY_SUMMARY_PROMPT,
        "file_analysis": FILE_ANALYSIS_PROMPT,
        "endpoint_extraction": ENDPOINT_EXTRACTION_PROMPT,
        "complexity_analysis": COMPLEXITY_ANALYSIS_PROMPT,
    }

    if prompt_name not in mapping:
        raise ValueError(f"Unknown prompt name: {prompt_name}")

    return mapping[prompt_name]
