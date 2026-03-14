"""
Custom exception classes for HR Assistant
"""

from typing import Optional, Dict, Any


class BaseHRAssistantException(Exception):
    """Base exception for HR Assistant"""
    
    def __init__(self, message: str, error_code: str = None, details: Dict[str, Any] = None):
        self.message = message
        self.error_code = error_code or self.__class__.__name__
        self.details = details or {}
        super().__init__(self.message)


class ValidationError(BaseHRAssistantException):
    """Raised when input validation fails"""
    pass


class AuthenticationError(BaseHRAssistantException):
    """Raised when authentication fails"""
    pass


class AuthorizationError(BaseHRAssistantException):
    """Raised when authorization fails"""
    pass


class ResourceNotFoundError(BaseHRAssistantException):
    """Raised when a resource is not found"""
    pass


class DatabaseError(BaseHRAssistantException):
    """Raised when database operation fails"""
    pass


class ExternalServiceError(BaseHRAssistantException):
    """Raised when external service call fails"""
    
    def __init__(self, message: str, service_name: str = None, status_code: int = None, **kwargs):
        self.service_name = service_name
        self.status_code = status_code
        super().__init__(message, **kwargs)


class GeminiAPIError(ExternalServiceError):
    """Raised when Gemini API call fails"""
    
    def __init__(self, message: str, **kwargs):
        super().__init__(message, service_name="Gemini API", **kwargs)


class ToolExecutionError(BaseHRAssistantException):
    """Raised when tool execution fails"""
    
    def __init__(self, message: str, tool_name: str = None, **kwargs):
        self.tool_name = tool_name
        super().__init__(message, **kwargs)


class RateLimitError(BaseHRAssistantException):
    """Raised when rate limit is exceeded"""
    
    def __init__(self, message: str, retry_after: int = None, **kwargs):
        self.retry_after = retry_after
        super().__init__(message, **kwargs)


class TimeoutError(BaseHRAssistantException):
    """Raised when operation times out"""
    
    def __init__(self, message: str, timeout_seconds: int = None, **kwargs):
        self.timeout_seconds = timeout_seconds
        super().__init__(message, **kwargs)


class ConfigurationError(BaseHRAssistantException):
    """Raised when configuration is invalid"""
    pass


class SessionError(BaseHRAssistantException):
    """Raised when session operation fails"""
    
    def __init__(self, message: str, session_id: str = None, **kwargs):
        self.session_id = session_id
        super().__init__(message, **kwargs)


class PromptInjectionError(BaseHRAssistantException):
    """Raised when prompt injection is detected"""
    pass


class ContentFilterError(BaseHRAssistantException):
    """Raised when content is filtered"""
    pass


class EmployeeNotFoundError(ResourceNotFoundError):
    """Raised when employee is not found"""
    pass


class InsufficientLeaveError(BaseHRAssistantException):
    """Raised when insufficient leave balance"""
    pass


class LeaveRequestError(BaseHRAssistantException):
    """Raised when leave request fails"""
    pass


class PolicyNotFoundError(ResourceNotFoundError):
    """Raised when policy is not found"""
    pass
