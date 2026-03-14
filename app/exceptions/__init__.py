"""Exceptions module"""

from app.exceptions.custom_exceptions import (
    BaseHRAssistantException,
    ValidationError,
    AuthenticationError,
    AuthorizationError,
    ResourceNotFoundError,
    DatabaseError,
    ExternalServiceError,
    GeminiAPIError,
    ToolExecutionError,
    RateLimitError,
    TimeoutError,
    ConfigurationError,
    SessionError,
    PromptInjectionError,
    ContentFilterError,
    EmployeeNotFoundError,
    InsufficientLeaveError,
    LeaveRequestError,
    PolicyNotFoundError
)

__all__ = [
    "BaseHRAssistantException",
    "ValidationError",
    "AuthenticationError",
    "AuthorizationError",
    "ResourceNotFoundError",
    "DatabaseError",
    "ExternalServiceError",
    "GeminiAPIError",
    "ToolExecutionError",
    "RateLimitError",
    "TimeoutError",
    "ConfigurationError",
    "SessionError",
    "PromptInjectionError",
    "ContentFilterError",
    "EmployeeNotFoundError",
    "InsufficientLeaveError",
    "LeaveRequestError",
    "PolicyNotFoundError"
]
