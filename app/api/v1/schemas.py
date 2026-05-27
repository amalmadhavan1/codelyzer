from pydantic import BaseModel, Field, HttpUrl
from typing import Any


class AnalyzeRequest(BaseModel):
    repo_url: HttpUrl = Field(..., description="Public or authenticated GitHub repository URL.")
    branch: str | None = Field(None, description="Optional branch name to analyze.")
    analysis_focus: str | None = Field(
        default="Analyze architecture, module boundaries, cloud readiness, dependency management, and security patterns.",
        max_length=512,
        description="Optional analysis focus for the LLM.",
    )


class ApiSurfaceEntry(BaseModel):
    http_method: str = Field(..., description="HTTP method for the API endpoint.")
    path: str = Field(..., description="Route path.")
    controller: str = Field(..., description="Owning controller or handler.")
    request_model: str = Field(..., description="Request DTO or payload model.")
    response_model: str = Field(..., description="Response DTO or output model.")
    authentication: str = Field(..., description="Authentication requirements.")
    description: str = Field(..., description="Endpoint purpose or behavior.")


class MethodInfo(BaseModel):
    class_name: str = Field(..., description="Owning class name.")
    method_name: str = Field(..., description="Method name.")
    signature: str = Field(..., description="Full method signature.")
    access_modifier: str = Field(..., description="Access visibility.")
    return_type: str = Field(..., description="Declared return type.")
    parameters: list[str] = Field(default_factory=list, description="Method parameters.")
    description: str = Field(..., description="Method purpose.")
    responsibilities: list[str] = Field(default_factory=list, description="Responsibilities.")
    complexity: str = Field(..., description="Method complexity.")
    dependencies: list[str] = Field(default_factory=list, description="Dependencies used.")
    side_effects: list[str] = Field(default_factory=list, description="Potential side effects.")
    api_mapping: str = Field(..., description="Mapped API endpoint if applicable.")


class FileAnalysis(BaseModel):
    file_path: str = Field(..., description="Repository file path.")
    file_type: str = Field(..., description="File type or language.")
    purpose: str = Field(..., description="Purpose of the file.")
    architectural_role: str = Field(..., description="Architectural role of the file.")
    key_components: list[str] = Field(default_factory=list)
    important_findings: list[str] = Field(default_factory=list)
    complexity: str = Field(..., description="Complexity estimate for the file.")
    recommendations: list[str] = Field(default_factory=list)


class ProjectOverview(BaseModel):
    name: str = Field(..., description="Repository name or title.")
    summary: str = Field(..., description="Project purpose and executive summary.")
    business_domain: str = Field(..., description="Core business or domain functionality.")
    architecture_style: str = Field(..., description="Primary architecture style.")
    frameworks: list[str] = Field(default_factory=list, description="Frameworks and major libraries.")
    databases: list[str] = Field(default_factory=list, description="Database technologies used.")
    security_mechanisms: list[str] = Field(default_factory=list, description="Authentication and security mechanisms.")
    design_patterns: list[str] = Field(default_factory=list, description="Notable design patterns.")
    complexity_assessment: str = Field(..., description="Overall codebase complexity assessment.")
    primary_language: str = Field(..., description="Primary programming language.")
    build_tool: str = Field(..., description="Build tool or package manager.")


class ArchitectureSummary(BaseModel):
    modules: list[str] = Field(default_factory=list, description="Main modules or packages.")
    controllers: list[str] = Field(default_factory=list, description="Controller classes or API handlers.")
    services: list[str] = Field(default_factory=list, description="Business logic service classes.")
    repositories: list[str] = Field(default_factory=list, description="Data access repository classes.")
    entities: list[str] = Field(default_factory=list, description="Domain entities or models.")
    configurations: list[str] = Field(default_factory=list, description="Configuration classes.")
    security_components: list[str] = Field(default_factory=list, description="Security-related components.")
    middleware_components: list[str] = Field(default_factory=list, description="Middleware, filters, or interceptors.")


class CodeQualityInsights(BaseModel):
    high_complexity_components: list[str] = Field(default_factory=list, description="High complexity components.")
    security_findings: list[str] = Field(default_factory=list, description="Security concerns.")
    performance_risks: list[str] = Field(default_factory=list, description="Performance risk areas.")
    architectural_concerns: list[str] = Field(default_factory=list, description="Architectural concerns.")
    testing_observations: list[str] = Field(default_factory=list, description="Testing-related observations.")
    maintainability_assessment: str = Field(..., description="Overall maintainability assessment.")


class ComplexityDistribution(BaseModel):
    low: int = Field(..., description="Count of low complexity items.")
    medium: int = Field(..., description="Count of medium complexity items.")
    high: int = Field(..., description="Count of high complexity items.")


class Statistics(BaseModel):
    total_files: int = Field(...)
    total_controllers: int = Field(...)
    total_services: int = Field(...)
    total_repositories: int = Field(...)
    total_entities: int = Field(...)
    total_api_endpoints: int = Field(...)
    total_methods_analyzed: int = Field(...)
    complexity_distribution: ComplexityDistribution = Field(...)


class AnalyzeResponse(BaseModel):
    project_overview: ProjectOverview
    architecture_summary: ArchitectureSummary
    api_surface: list[ApiSurfaceEntry]
    methods: list[MethodInfo]
    files: list[FileAnalysis]
    code_quality_insights: CodeQualityInsights
    statistics: Statistics


class HealthResponse(BaseModel):
    status: str = Field(..., description="Health status of the analysis service.")
    version: str = Field(..., description="Application version.")


class RootResponse(BaseModel):
    status: str = Field(..., description="Service readiness state.")
    version: str = Field(..., description="Application version.")
    documentation: str = Field(..., description="OpenAPI documentation path.")
