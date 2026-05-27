from __future__ import annotations

import json
import logging
from collections import Counter
from pathlib import Path
from typing import Any, Iterable, TypedDict

logger = logging.getLogger(__name__)


class FileAnalysis(TypedDict, total=False):
    file_path: str
    file_type: str
    purpose: str
    key_components: list[str]
    important_findings: list[str]
    recommendations: list[str]
    complexity: str
    classes: list[dict[str, Any]]
    methods: list[dict[str, Any]]
    rest_endpoints: list[dict[str, Any]]
    dependencies: list[dict[str, Any]]


class EndpointSummary(TypedDict):
    http_method: str
    path: str
    controller: str
    security: str
    description: str


class DependencySummary(TypedDict, total=False):
    group: str
    artifact: str
    version: str
    scope: str


class ProjectOverview(TypedDict, total=False):
    summary: str
    module_count: int
    primary_patterns: list[str]
    notable_risks: list[str]
    dependency_count: int
    endpoint_count: int
    complexity_overview: str
    metadata: dict[str, Any]


class ArchitectureSummary(TypedDict):
    layers: list[str]
    services: list[str]
    configuration: list[str]
    persistence: list[str]
    api_surface: list[str]


class Statistics(TypedDict):
    total_files: int
    total_endpoints: int
    total_dependencies: int
    average_recommendations_per_file: float
    files_with_issues: int
    complexity_counts: dict[str, int]


class RepositoryReport(TypedDict):
    project_overview: ProjectOverview
    architecture_summary: ArchitectureSummary
    files: list[FileAnalysis]
    statistics: Statistics


def normalize_string(value: Any) -> str:
    if value is None:
        return ""
    if isinstance(value, str):
        return value.strip()
    return str(value).strip()


def normalize_string_list(values: Any) -> list[str]:
    if not values:
        return []
    normalized: list[str] = []
    for item in values if isinstance(values, list) else [values]:
        text = normalize_string(item)
        if text:
            normalized.append(text)
    return list(dict.fromkeys(normalized))


def deduplicate_records(records: Iterable[dict[str, Any]]) -> list[dict[str, Any]]:
    seen: set[str] = set()
    deduplicated: list[dict[str, Any]] = []

    for record in records:
        key = json.dumps(record, sort_keys=True, default=str)
        if key not in seen:
            seen.add(key)
            deduplicated.append(record)

    return deduplicated


def build_file_analysis(file_data: dict[str, Any]) -> FileAnalysis:
    file_path = normalize_string(file_data.get("file_path"))
    file_type = normalize_string(file_data.get("file_type"))
    return FileAnalysis(
        file_path=file_path,
        file_type=file_type,
        purpose=normalize_string(file_data.get("purpose")),
        key_components=normalize_string_list(file_data.get("key_components")),
        important_findings=normalize_string_list(file_data.get("important_findings")),
        recommendations=normalize_string_list(file_data.get("recommendations")),
        complexity=normalize_string(file_data.get("complexity")),
        classes=deduplicate_records(file_data.get("classes", [])) if file_data.get("classes") else [],
        methods=deduplicate_records(file_data.get("methods", [])) if file_data.get("methods") else [],
        rest_endpoints=deduplicate_records(file_data.get("rest_endpoints", [])) if file_data.get("rest_endpoints") else [],
        dependencies=deduplicate_records(file_data.get("dependencies", [])) if file_data.get("dependencies") else [],
    )


def aggregate_endpoints(file_analyses: Iterable[FileAnalysis]) -> list[EndpointSummary]:
    endpoints: list[EndpointSummary] = []
    for file_analysis in file_analyses:
        raw_endpoints = file_analysis.get("rest_endpoints", [])
        if not isinstance(raw_endpoints, list):
            continue
        for endpoint in raw_endpoints:
            if not isinstance(endpoint, dict):
                continue
            endpoints.append(
                EndpointSummary(
                    http_method=normalize_string(endpoint.get("http_method")),
                    path=normalize_string(endpoint.get("path")),
                    controller=normalize_string(endpoint.get("controller")),
                    security=normalize_string(endpoint.get("security")),
                    description=normalize_string(endpoint.get("description")),
                )
            )
    return deduplicate_records(endpoints)


def aggregate_dependencies(file_analyses: Iterable[FileAnalysis]) -> list[DependencySummary]:
    dependencies: list[DependencySummary] = []
    for file_analysis in file_analyses:
        raw_dependencies = file_analysis.get("dependencies", [])
        if not isinstance(raw_dependencies, list):
            continue
        for dependency in raw_dependencies:
            if not isinstance(dependency, dict):
                continue
            dependencies.append(
                DependencySummary(
                    group=normalize_string(dependency.get("group")),
                    artifact=normalize_string(dependency.get("artifact")),
                    version=normalize_string(dependency.get("version")),
                    scope=normalize_string(dependency.get("scope")),
                )
            )
    return deduplicate_records(dependencies)


def summarize_architecture(project_summary: dict[str, Any]) -> ArchitectureSummary:
    return ArchitectureSummary(
        layers=normalize_string_list(project_summary.get("architecture_patterns")) or [],
        services=normalize_string_list(project_summary.get("main_modules")) or [],
        configuration=normalize_string_list(project_summary.get("runtime_components")) or [],
        persistence=normalize_string_list(project_summary.get("dependencies_overview")) or [],
        api_surface=normalize_string_list(project_summary.get("rest_endpoints")) or [],
    )


def build_project_overview(
    project_summary: dict[str, Any],
    endpoints: list[EndpointSummary],
    dependencies: list[DependencySummary],
    metadata: dict[str, Any] | None = None,
) -> ProjectOverview:
    return ProjectOverview(
        summary=normalize_string(project_summary.get("project_summary")),
        module_count=int(project_summary.get("module_count", 0) or 0),
        primary_patterns=normalize_string_list(project_summary.get("architecture_patterns")),
        notable_risks=normalize_string_list(project_summary.get("notable_risks")),
        dependency_count=len(dependencies),
        endpoint_count=len(endpoints),
        complexity_overview=normalize_string(project_summary.get("complexity")) or normalize_string(
            project_summary.get("complexity_overview")
        ),
        metadata=metadata or {},
    )


def build_statistics(file_analyses: Iterable[FileAnalysis]) -> Statistics:
    file_list = list(file_analyses)
    total_files = len(file_list)
    total_endpoints = sum(len(file.get("rest_endpoints", [])) for file in file_list)
    total_dependencies = sum(len(file.get("dependencies", [])) for file in file_list)
    total_recommendations = sum(len(file.get("recommendations", [])) for file in file_list)
    files_with_issues = sum(1 for file in file_list if file.get("important_findings"))

    complexity_counter: Counter[str] = Counter()
    for file in file_list:
        complexity = normalize_string(file.get("complexity"))
        if complexity:
            complexity_counter[complexity] += 1

    avg_recommendations = float(total_recommendations) / total_files if total_files else 0.0

    return Statistics(
        total_files=total_files,
        total_endpoints=total_endpoints,
        total_dependencies=total_dependencies,
        average_recommendations_per_file=round(avg_recommendations, 2),
        files_with_issues=files_with_issues,
        complexity_counts=dict(complexity_counter),
    )


def build_repository_report(
    project_summary: dict[str, Any],
    file_analyses: Iterable[dict[str, Any]],
    metadata: dict[str, Any] | None = None,
) -> RepositoryReport:
    file_data_list = list(file_analyses)
    logger.info("Building repository report from %d file analyses", len(file_data_list))

    normalized_files = [build_file_analysis(file_data) for file_data in file_data_list]
    endpoints = aggregate_endpoints(normalized_files)
    dependencies = aggregate_dependencies(normalized_files)
    project_overview = build_project_overview(project_summary, endpoints, dependencies, metadata)
    architecture_summary = summarize_architecture(project_summary)
    statistics = build_statistics(normalized_files)

    return RepositoryReport(
        project_overview=project_overview,
        architecture_summary=architecture_summary,
        files=normalized_files,
        statistics=statistics,
    )


def format_repository_report(report: RepositoryReport, indent: int = 2) -> str:
    return json.dumps(report, indent=indent, sort_keys=False)
