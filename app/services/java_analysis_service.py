from __future__ import annotations

import logging
from typing import Any

from app.core.errors import ScanError

logger = logging.getLogger(__name__)

try:
    import javalang

    _HAS_JAVALANG = True
except ImportError:  # pragma: no cover
    _HAS_JAVALANG = False

try:
    import lizard

    _HAS_LIZARD = True
except ImportError:  # pragma: no cover
    _HAS_LIZARD = False


class JavaAnalysisService:
    """Static Java source analyzer for repository structure, endpoints, and complexity."""

    def __init__(self) -> None:
        if not _HAS_JAVALANG:
            raise ImportError("javalang is required for Java static analysis. Install javalang.")

    def analyze_repository(
        self,
        repository_name: str,
        documents: list[dict[str, Any]],
        analysis_focus: str | None = None,
    ) -> dict[str, Any]:
        java_files = [doc for doc in documents if doc["file_type"] == "java"]
        if not java_files:
            raise ScanError("No Java source files were found in the repository.")

        imports = self._collect_imports(java_files)
        framework_tags = self._detect_frameworks(imports)
        security_tags = self._detect_security(documents, imports)
        database_tags = self._detect_databases(documents)

        file_records: list[dict[str, Any]] = []
        endpoints: list[dict[str, Any]] = []
        methods: list[dict[str, Any]] = []
        controllers: set[str] = set()
        services: set[str] = set()
        repositories: set[str] = set()
        entities: set[str] = set()
        method_complexities: list[int] = []

        for document in java_files:
            parsed = self._parse_java(document["content"], document["file_path"])
            file_records.append(self._build_file_insight(document, parsed))
            if parsed is None:
                continue

            for class_metadata in self._extract_classes(parsed, document["file_path"]):
                class_name = class_metadata["name"]
                role = class_metadata["role"]
                if role == "Controller":
                    controllers.add(class_name)
                elif role == "Service":
                    services.add(class_name)
                elif role == "Repository":
                    repositories.add(class_name)
                elif role == "Entity":
                    entities.add(class_name)

                endpoints.extend(class_metadata["endpoints"])
                methods.extend(class_metadata["methods"])
                method_complexities.extend(class_metadata["method_complexities"])

        complexity_distribution = self._build_complexity_distribution(method_complexities)

        return {
            "project_overview": {
                "name": repository_name,
                "summary": "Statically extracted Java Spring Boot architecture, endpoints, and complexity metadata.",
                "business_domain": "Derived from source structure, annotations, and package organization.",
                "architecture_style": "Layered Spring Boot application.",
                "frameworks": sorted(framework_tags),
                "databases": sorted(database_tags),
                "security_mechanisms": sorted(security_tags),
                "design_patterns": self._infer_design_patterns(java_files),
                "complexity_assessment": self._summarize_complexity(complexity_distribution),
                "primary_language": "Java",
                "build_tool": self._detect_build_tool(documents),
            },
            "architecture_summary": {
                "modules": self._extract_modules(documents),
                "controllers": sorted(controllers),
                "services": sorted(services),
                "repositories": sorted(repositories),
                "entities": sorted(entities),
                "configurations": self._extract_configurations(java_files),
                "security_components": self._extract_security_components(imports),
                "middleware_components": self._extract_middleware_components(java_files),
            },
            "api_surface": endpoints,
            "methods": methods,
            "files": file_records,
            "code_quality_insights": {
                "high_complexity_components": [
                    f"{entry['class_name']}.{entry['method_name']}"
                    for entry in methods
                    if entry["complexity"] == "high"
                ],
                "security_findings": self._extract_security_findings(documents, imports),
                "performance_risks": self._extract_performance_risks(documents),
                "architectural_concerns": self._extract_architectural_concerns(documents),
                "testing_observations": self._extract_testing_observations(documents),
                "maintainability_assessment": self._assess_maintainability(complexity_distribution),
            },
            "statistics": {
                "total_files": len(documents),
                "total_controllers": len(controllers),
                "total_services": len(services),
                "total_repositories": len(repositories),
                "total_entities": len(entities),
                "total_api_endpoints": len(endpoints),
                "total_methods_analyzed": len(methods),
                "complexity_distribution": complexity_distribution,
            },
        }

    def _parse_java(self, content: str, file_path: str) -> Any:
        try:
            return javalang.parse.parse(content)
        except Exception as exc:
            logger.warning("Failed to parse Java file %s: %s", file_path, exc)
            return None

    def _build_file_insight(self, document: dict[str, Any], parsed: Any) -> dict[str, Any]:
        file_path = document["file_path"]
        if parsed is None:
            return {
                "file_path": file_path,
                "file_type": "java",
                "purpose": "Java source file that could not be parsed cleanly.",
                "architectural_role": "Unknown",
                "key_components": [],
                "important_findings": ["Parsing failed or unsupported Java syntax."],
                "complexity": "unknown",
                "recommendations": ["Review Java syntax or supported language features."],
            }

        type_names = [getattr(type_decl, "name", "") for type_decl in parsed.types if hasattr(type_decl, "name")]
        roles = sorted({self._guess_type_role(type_decl) for type_decl in parsed.types if hasattr(type_decl, "name")})
        complexity_score = self._estimate_file_complexity(document["content"], file_path)

        findings = []
        if "@RestController" in document["content"] or "@Controller" in document["content"]:
            findings.append("Contains Spring controller or REST API handler.")
        if "@Service" in document["content"]:
            findings.append("Contains service-layer business logic.")
        if "@Repository" in document["content"]:
            findings.append("Contains repository/data access logic.")

        recommendations = []
        if complexity_score > 15:
            recommendations.append("Consider splitting complex classes or methods.")

        return {
            "file_path": file_path,
            "file_type": "java",
            "purpose": f"Java source file in package {self._package_name(parsed) or 'default package'}.",
            "architectural_role": ", ".join(roles) if roles else "Java source",
            "key_components": type_names,
            "important_findings": findings,
            "complexity": self._label_complexity(complexity_score),
            "recommendations": recommendations,
        }

    def _extract_classes(self, compilation_unit: Any, file_path: str) -> list[dict[str, Any]]:
        classes: list[dict[str, Any]] = []
        for type_decl in getattr(compilation_unit, "types", []):
            if not hasattr(type_decl, "name"):
                continue

            class_name = type_decl.name
            role = self._guess_type_role(type_decl)
            methods, complexities = self._extract_methods(type_decl)
            endpoints = self._extract_endpoints(type_decl)
            classes.append(
                {
                    "name": class_name,
                    "role": role,
                    "methods": methods,
                    "method_complexities": complexities,
                    "endpoints": endpoints,
                }
            )
        return classes

    def _guess_type_role(self, type_decl: Any) -> str:
        annotations = {getattr(annotation, "name", "") for annotation in getattr(type_decl, "annotations", [])}
        lower_name = getattr(type_decl, "name", "").lower()

        if any(annotation.endswith("Controller") for annotation in annotations) or lower_name.endswith("controller"):
            return "Controller"
        if any(annotation.endswith("Service") for annotation in annotations) or lower_name.endswith("service"):
            return "Service"
        if any(annotation.endswith("Repository") for annotation in annotations) or lower_name.endswith("repository"):
            return "Repository"
        if any(annotation.endswith("Entity") for annotation in annotations) or lower_name.endswith("entity"):
            return "Entity"
        if any(annotation.endswith("Configuration") for annotation in annotations) or lower_name.endswith("config"):
            return "Configuration"
        if lower_name.endswith("model") or lower_name.endswith("dto"):
            return "Entity"
        return "Java source"

    def _package_name(self, compilation_unit: Any) -> str | None:
        package = getattr(compilation_unit, "package", None)
        return getattr(package, "name", None)

    def _extract_methods(self, type_decl: Any) -> tuple[list[dict[str, Any]], list[int]]:
        methods: list[dict[str, Any]] = []
        complexities: list[int] = []

        for method in getattr(type_decl, "methods", []):
            complexity = self._estimate_method_complexity(method)
            complexities.append(complexity)
            mapping = self._extract_mapping(getattr(method, "annotations", []))

            methods.append(
                {
                    "class_name": getattr(type_decl, "name", ""),
                    "method_name": getattr(method, "name", ""),
                    "signature": self._format_method_signature(method),
                    "access_modifier": self._extract_access_modifier(getattr(method, "modifiers", set())),
                    "return_type": self._format_type(getattr(method, "return_type", None)),
                    "parameters": [self._format_parameter(param) for param in getattr(method, "parameters", [])],
                    "description": "REST endpoint method." if mapping else "Business logic or utility method.",
                    "responsibilities": ["Implements core behavior."],
                    "complexity": self._label_complexity(complexity),
                    "dependencies": self._infer_method_dependencies(method),
                    "side_effects": self._infer_method_side_effects(method),
                    "api_mapping": mapping.get("path", "") if mapping else "",
                }
            )

        return methods, complexities

    def _extract_endpoints(self, type_decl: Any) -> list[dict[str, Any]]:
        endpoints: list[dict[str, Any]] = []
        class_level_mapping = self._extract_mapping(getattr(type_decl, "annotations", []), class_level=True)

        for method in getattr(type_decl, "methods", []):
            mapping = self._extract_mapping(getattr(method, "annotations", []))
            if not mapping:
                continue

            endpoints.append(
                {
                    "http_method": mapping["http_method"],
                    "path": self._combine_paths(class_level_mapping["path"] if class_level_mapping else "", mapping["path"]),
                    "controller": getattr(type_decl, "name", ""),
                    "request_model": self._first_parameter_type(method),
                    "response_model": self._format_type(getattr(method, "return_type", None)),
                    "authentication": mapping["auth"],
                    "description": f"Endpoint implemented by {getattr(type_decl, 'name', '')}.{getattr(method, 'name', '')}().",
                }
            )

        return endpoints

    def _extract_mapping(self, annotations: list[Any], class_level: bool = False) -> dict[str, str] | None:
        for annotation in annotations:
            simple_name = getattr(annotation, "name", "").split(".")[-1]
            if simple_name not in {
                "GetMapping",
                "PostMapping",
                "PutMapping",
                "DeleteMapping",
                "PatchMapping",
                "RequestMapping",
            }:
                continue

            values = self._annotation_values(annotation)
            http_method = self._http_method_from_annotation(simple_name)
            if simple_name == "RequestMapping":
                http_method = self._normalize_request_method(values.get("method")) or http_method

            return {
                "http_method": http_method,
                "path": values.get("path") or values.get("value") or "",
                "auth": "Requires authentication"
                if any(getattr(inner, "name", "") == "PreAuthorize" for inner in getattr(annotation, "annotations", []))
                else "Unknown",
            }

        return None

    def _annotation_values(self, annotation: Any) -> dict[str, Any]:
        element = getattr(annotation, "element", None)
        if element is None:
            return {}
        if isinstance(element, list):
            return {pair.name: self._literal_value(pair.value) for pair in element}
        if hasattr(element, "name") and hasattr(element, "value"):
            return {element.name: self._literal_value(element.value)}
        return {"value": self._literal_value(element)}

    def _literal_value(self, value: Any) -> Any:
        if value is None:
            return ""
        if isinstance(value, str):
            return value
        if hasattr(value, "value"):
            return str(value.value).strip('"')
        if isinstance(value, list):
            return [self._literal_value(item) for item in value]
        return str(value)

    def _normalize_request_method(self, method_value: Any) -> str:
        if not method_value:
            return ""
        value = method_value[0] if isinstance(method_value, list) else method_value
        text = str(value)
        if "." in text:
            text = text.split(".")[-1]
        return text.replace("RequestMethod.", "").upper()

    def _http_method_from_annotation(self, simple_name: str) -> str:
        return {
            "GetMapping": "GET",
            "PostMapping": "POST",
            "PutMapping": "PUT",
            "DeleteMapping": "DELETE",
            "PatchMapping": "PATCH",
            "RequestMapping": "GET",
        }.get(simple_name, "GET")

    def _combine_paths(self, base: str, suffix: str) -> str:
        normalized = "/".join(part.strip("/") for part in [base or "", suffix or ""] if part.strip())
        return f"/{normalized}" if normalized else "/"

    def _first_parameter_type(self, method: Any) -> str:
        params = getattr(method, "parameters", [])
        if not params:
            return "None"
        return self._format_type(getattr(params[0], "type", None))

    def _format_method_signature(self, method: Any) -> str:
        return_type = self._format_type(getattr(method, "return_type", None))
        parameters = ", ".join(self._format_parameter(param) for param in getattr(method, "parameters", []))
        return f"{return_type} {getattr(method, 'name', '')}({parameters})"

    def _format_parameter(self, parameter: Any) -> str:
        return f"{self._format_type(getattr(parameter, 'type', None))} {getattr(parameter, 'name', '')}".strip()

    def _format_type(self, type_node: Any) -> str:
        if type_node is None:
            return "void"
        if hasattr(type_node, "name"):
            name = type_node.name
            if isinstance(name, list):
                name = ".".join(name)
            if getattr(type_node, "arguments", None):
                args = ", ".join(self._format_type(arg.type) for arg in type_node.arguments if getattr(arg, "type", None))
                return f"{name}<{args}>"
            return str(name)
        return str(type_node)

    def _extract_access_modifier(self, modifiers: set[str]) -> str:
        for candidate in ("public", "protected", "private"):
            if candidate in modifiers:
                return candidate
        return "package-private"

    def _estimate_method_complexity(self, method: Any) -> int:
        if _HAS_LIZARD:
            try:
                analysis = lizard.analyze_file.analyze_source_code("<unknown>", str(method))
                if analysis.function_list:
                    return int(analysis.function_list[0].cyclomatic_complexity)
            except Exception:
                pass

        body = getattr(method, "body", []) or []
        return max(1, len(body) + 1)

    def _estimate_file_complexity(self, content: str, file_path: str) -> int:
        if _HAS_LIZARD:
            try:
                analysis = lizard.analyze_file.analyze_source_code(file_path, content)
                return int(sum(func.cyclomatic_complexity for func in analysis.function_list))
            except Exception:
                pass
        return max(1, content.count("if ") + content.count("for ") + content.count("while ") + content.count("switch "))

    def _label_complexity(self, score: int) -> str:
        if score <= 5:
            return "low"
        if score <= 10:
            return "medium"
        return "high"

    def _infer_method_dependencies(self, method: Any) -> list[str]:
        return [
            getattr(annotation, "name", "")
            for annotation in getattr(method, "annotations", [])
            if getattr(annotation, "name", "")
        ]

    def _infer_method_side_effects(self, method: Any) -> list[str]:
        method_name = getattr(method, "name", "").lower()
        if any(token in method_name for token in ("save", "update", "delete", "create", "persist")):
            return ["Likely modifies persistent state."]
        return []

    def _detect_build_tool(self, documents: list[dict[str, Any]]) -> str:
        for document in documents:
            if document["file_path"].endswith("pom.xml"):
                return "Maven"
            if document["file_path"].endswith("build.gradle"):
                return "Gradle"
            if document["file_path"].endswith("build.gradle.kts"):
                return "Gradle Kotlin DSL"
        return "Unknown"

    def _collect_imports(self, java_files: list[dict[str, Any]]) -> set[str]:
        imports: set[str] = set()
        for file in java_files:
            parsed = self._parse_java(file["content"], file["file_path"])
            if parsed is None:
                continue
            imports.update({getattr(item, "path", "") for item in getattr(parsed, "imports", []) if getattr(item, "path", None)})
        return imports

    def _detect_frameworks(self, imports: set[str]) -> set[str]:
        frameworks: set[str] = set()
        if any("springframework.boot" in value for value in imports):
            frameworks.add("Spring Boot")
        if any("springframework" in value for value in imports):
            frameworks.add("Spring Framework")
        if any("javax.persistence" in value or "jakarta.persistence" in value for value in imports):
            frameworks.add("JPA")
        return frameworks

    def _detect_security(self, documents: list[dict[str, Any]], imports: set[str]) -> set[str]:
        security: set[str] = set()
        if any("springframework.security" in value for value in imports):
            security.add("Spring Security")
        if any("oauth2" in document["content"].lower() for document in documents):
            security.add("OAuth2")
        if any("jwt" in document["content"].lower() for document in documents):
            security.add("JWT")
        return security

    def _detect_databases(self, documents: list[dict[str, Any]]) -> set[str]:
        databases: set[str] = set()
        content = "\n".join(document["content"].lower() for document in documents)
        if "postgres" in content:
            databases.add("PostgreSQL")
        if "mysql" in content:
            databases.add("MySQL")
        if "mongodb" in content or "mongo" in content:
            databases.add("MongoDB")
        if "oracle" in content:
            databases.add("Oracle")
        return databases

    def _infer_design_patterns(self, java_files: list[dict[str, Any]]) -> list[str]:
        patterns: set[str] = set()
        for file in java_files:
            content = file["content"]
            if "@Autowired" in content or "constructor" in content.lower():
                patterns.add("Dependency Injection")
            if "@Configuration" in content:
                patterns.add("Configuration")
            if "@Controller" in content or "@RestController" in content:
                patterns.add("Controller")
        return sorted(patterns)

    def _extract_modules(self, documents: list[dict[str, Any]]) -> list[str]:
        modules: set[str] = set()
        for document in documents:
            if document["file_type"] != "java":
                continue
            parsed = self._parse_java(document["content"], document["file_path"])
            package = self._package_name(parsed) if parsed is not None else None
            if package:
                modules.add(package)
        return sorted(modules)

    def _extract_configurations(self, java_files: list[dict[str, Any]]) -> list[str]:
        configurations: set[str] = set()
        for file in java_files:
            parsed = self._parse_java(file["content"], file["file_path"])
            if parsed is None:
                continue
            for type_decl in getattr(parsed, "types", []):
                annotations = {getattr(annotation, "name", "") for annotation in getattr(type_decl, "annotations", [])}
                if any(annotation.endswith("Configuration") for annotation in annotations):
                    configurations.add(getattr(type_decl, "name", ""))
        return sorted(configurations)

    def _extract_security_components(self, imports: set[str]) -> list[str]:
        components: set[str] = set()
        if any("springframework.security" in value for value in imports):
            components.add("Spring Security")
        return sorted(components)

    def _extract_middleware_components(self, java_files: list[dict[str, Any]]) -> list[str]:
        middleware: set[str] = set()
        for file in java_files:
            if "Filter" in file["content"] or "HandlerInterceptor" in file["content"]:
                middleware.add(file["file_path"])
        return sorted(middleware)

    def _extract_security_findings(self, documents: list[dict[str, Any]], imports: set[str]) -> list[str]:
        findings: list[str] = []
        if any("springframework.security" in value for value in imports):
            findings.append("Spring Security is present; review authorization and secure configuration.")
        if any("password" in document["content"].lower() for document in documents):
            findings.append("Password-related strings were found in source; ensure secrets are not hard-coded.")
        return findings

    def _extract_performance_risks(self, documents: list[dict[str, Any]]) -> list[str]:
        findings: list[str] = []
        content = "\n".join(document["content"].lower() for document in documents)
        if "select *" in content:
            findings.append("Potentially expensive queries may be present.")
        if "thread.sleep" in content:
            findings.append("Blocking thread sleeps were found; prefer non-blocking strategies.")
        return findings

    def _extract_architectural_concerns(self, documents: list[dict[str, Any]]) -> list[str]:
        for document in documents:
            if document["file_type"] == "java" and "@RestController" in document["content"] and "@Service" not in document["content"]:
                return ["Controllers may contain business logic; consider moving logic into dedicated services."]
        return []

    def _extract_testing_observations(self, documents: list[dict[str, Any]]) -> list[str]:
        if any(document["file_path"].startswith("src/test") or document["file_path"].endswith("Test.java") for document in documents):
            return ["Test sources are present; review coverage for critical modules."]
        return ["No test files were detected during repository analysis."]

    def _build_complexity_distribution(self, scores: list[int]) -> dict[str, int]:
        distribution = {"low": 0, "medium": 0, "high": 0}
        for score in scores:
            if score <= 5:
                distribution["low"] += 1
            elif score <= 10:
                distribution["medium"] += 1
            else:
                distribution["high"] += 1
        return distribution

    def _summarize_complexity(self, distribution: dict[str, int]) -> str:
        if distribution["high"]:
            return "A number of high complexity methods were detected and should be reviewed."
        return "Complexity is generally low to medium across analyzed methods."

    def _assess_maintainability(self, distribution: dict[str, int]) -> str:
        if distribution["high"] > 3:
            return "Maintainability risk is elevated due to several high complexity methods."
        return "Code appears maintainable with mostly low and medium complexity methods."
