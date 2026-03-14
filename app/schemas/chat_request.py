"""
Chat request and response schemas
"""

from typing import Dict, List, Any, Optional
from pydantic import BaseModel, Field, validator
from datetime import datetime


class ChatRequest(BaseModel):
    """Request schema for chat endpoint"""
    employee_id: str = Field(..., min_length=1, max_length=50, description="Employee ID")
    message: str = Field(..., min_length=1, max_length=2000, description="User message")
    session_id: Optional[str] = Field(None, description="Session ID for conversation continuity")
    
    @validator('employee_id')
    def validate_employee_id(cls, v):
        if not v or not v.strip():
            raise ValueError('Employee ID is required')
        return v.strip()
    
    @validator('message')
    def validate_message(cls, v):
        if not v or not v.strip():
            raise ValueError('Message is required')
        if len(v.strip()) > 2000:
            raise ValueError('Message too long (max 2000 characters)')
        return v.strip()


class ChatResponse(BaseModel):
    """Response schema for chat endpoint"""
    session_id: str = Field(..., description="Session ID")
    employee_id: str = Field(..., description="Employee ID")
    message: str = Field(..., description="Original message")
    response: str = Field(..., description="AI response")
    tool_calls: List[Dict[str, Any]] = Field(default_factory=list, description="Tool calls made")
    tool_results: List[Dict[str, Any]] = Field(default_factory=list, description="Results from tool calls")
    processing_time: float = Field(..., description="Processing time in seconds")
    timestamp: str = Field(..., description="Response timestamp")
    context: Optional[Dict[str, Any]] = Field(default=None, description="Conversation context")
    error: Optional[str] = Field(None, description="Error message if any")


class HealthResponse(BaseModel):
    """Response schema for health check"""
    healthy: bool = Field(..., description="Service health status")
    services: Dict[str, Any] = Field(..., description="Individual service health")
    sessions: Dict[str, Any] = Field(..., description="Session information")
    statistics: Dict[str, Any] = Field(..., description="Performance statistics")
    timestamp: str = Field(..., description="Health check timestamp")


class ErrorResponse(BaseModel):
    """Standard error response schema"""
    error: str = Field(..., description="Error message")
    detail: Optional[str] = Field(None, description="Error details")
    timestamp: str = Field(..., description="Error timestamp")


class SessionInfoResponse(BaseModel):
    """Response schema for session information"""
    user_id: str = Field(..., description="User ID")
    active_sessions: List[Dict[str, Any]] = Field(..., description="Active sessions")
    total_sessions: int = Field(..., description="Total number of sessions")


class ConversationHistoryResponse(BaseModel):
    """Response schema for conversation history"""
    session_id: str = Field(..., description="Session ID")
    user_id: str = Field(..., description="User ID")
    conversation_history: List[Dict[str, str]] = Field(..., description="Conversation history")
    context: Dict[str, Any] = Field(..., description="Conversation context")
    created_at: str = Field(..., description="Session creation time")
    last_activity: str = Field(..., description="Last activity time")


class ToolInfoResponse(BaseModel):
    """Response schema for tool information"""
    tools: Dict[str, Any] = Field(..., description="Available tools information")


class MetricsResponse(BaseModel):
    """Response schema for metrics"""
    sessions: Dict[str, Any] = Field(..., description="Session statistics")
    tools: Dict[str, Any] = Field(..., description="Tool execution statistics")
    timestamp: str = Field(..., description="Metrics timestamp")
