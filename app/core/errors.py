class AnalysisError(Exception):
    "Base exception for analysis failures."


class RepositoryError(AnalysisError):
    "Repository cloning or cleanup failure."


class ScanError(AnalysisError):
    "Code scanning failed or returned no analyzable files."


class LLMError(AnalysisError):
    "Language model invocation failed."
