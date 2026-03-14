"""
Chat controller for HR Assistant API
"""

import logging
from typing import Dict, Any, Optional
from fastapi import APIRouter, HTTPException, Depends, status, Header, Request
from fastapi.responses import JSONResponse
from datetime import datetime
import asyncio

from app.services.agent_service import agent_service
from app.schemas.chat_request import (
    ChatRequest, ChatResponse, HealthResponse, ErrorResponse,
    SessionInfoResponse, ConversationHistoryResponse,
    ToolInfoResponse, MetricsResponse
)
from app.configs.settings import settings

logger = logging.getLogger(__name__)

# Create router
router = APIRouter(prefix="/chat", tags=["chat"])


def validate_api_key(api_key: str = Header(None, alias="X-API-Key")) -> Optional[str]:
    """
    Validate API key if required
    """
    if settings.api_key and api_key != settings.api_key:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid API key"
        )
    return api_key


@router.post("/", response_model=ChatResponse, status_code=status.HTTP_200_OK)
async def chat(
    request: ChatRequest,
    api_key: str = Depends(validate_api_key)
) -> ChatResponse:
    """
    Process chat message and return AI response
    
    Args:
        request: Chat request containing user_id and message
        api_key: API key for authentication
        
    Returns:
        Chat response with AI reply and metadata
    """
    try:
        # Process message through agent service
        response_data = await agent_service.process_message(
            employee_id=request.employee_id,
            message=request.message,
            session_id=request.session_id
        )
        
        # Convert to response model
        return ChatResponse(**response_data)
        
    except Exception as e:
        logger.error(f"Error in chat endpoint: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Internal server error while processing request"
        )


@router.get("/health", response_model=HealthResponse)
async def health_check() -> HealthResponse:
    """
    Check health of all services
    
    Returns:
        Health status of all components
    """
    try:
        health_data = await agent_service.health_check()
        return HealthResponse(**health_data)
        
    except Exception as e:
        logger.error(f"Error in health check: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Health check failed"
        )


@router.get("/sessions/{user_id}", response_model=SessionInfoResponse)
async def get_user_sessions(
    user_id: str,
    api_key: str = Depends(validate_api_key)
) -> SessionInfoResponse:
    """
    Get session information for a user
    
    Args:
        user_id: Employee ID
        api_key: API key for authentication
        
    Returns:
        User's active session information
    """
    try:
        if not user_id or not user_id.strip():
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="User ID is required"
            )
        
        session_data = await agent_service.get_session_info(user_id.strip())
        return SessionInfoResponse(**session_data)
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error getting user sessions: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to retrieve session information"
        )


@router.get("/sessions/{user_id}/{session_id}/history", response_model=ConversationHistoryResponse)
async def get_conversation_history(
    user_id: str,
    session_id: str,
    api_key: str = Depends(validate_api_key)
) -> ConversationHistoryResponse:
    """
    Get conversation history for a specific session
    
    Args:
        user_id: Employee ID
        session_id: Session ID
        api_key: API key for authentication
        
    Returns:
        Conversation history for a session
    """
    try:
        if not user_id or not User_id.strip():
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="User ID is required"
            )
        
        if not session_id or not session_id.strip():
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Session ID is required"
            )
        
        history_data = await agent_service.get_conversation_history(
            user_id.strip(),
            session_id.strip()
        )
        
        if "error" in history_data:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=history_data["error"]
            )
        
        return ConversationHistoryResponse(**history_data)
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error getting conversation history: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to retrieve conversation history"
        )


@router.delete("/sessions/{user_id}/{session_id}")
async def clear_session(
    user_id: str,
    session_id: str,
    api_key: str = Depends(validate_api_key)
) -> Dict[str, Any]:
    """
    Clear a conversation session
    
    Args:
        user_id: Employee ID
        session_id: Session ID
        api_key: API key for authentication
        
    Returns:
        Result of session clearing
    """
    try:
        if not user_id or not User_id.strip():
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="User ID is required"
            )
        
        if not session_id or not session_id.strip():
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Session ID is required"
            )
        
        result = await agent_service.clear_session(
            user_id.strip(),
            session_id.strip()
        )
        
        if "error" in result:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=result["error"]
            )
        
        return result
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error clearing session: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to clear session"
        )


@router.get("/tools", response_model=ToolInfoResponse)
async def get_available_tools(
    api_key: str = Depends(validate_api_key)
) -> ToolInfoResponse:
    """
    Get information about available tools
    
    Args:
        api_key: API key for authentication
        
    Returns:
        Available tools information
    """
    try:
        tools_data = agent_service.get_available_tools()
        return ToolInfoResponse(tools=tools_data)
        
    except Exception as e:
        logger.error(f"Error getting tools information: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to retrieve tools information"
        )


@router.get("/metrics", response_model=MetricsResponse)
async def get_metrics(
    api_key: str = Depends(validate_api_key)
) -> MetricsResponse:
    """
    Get agent performance metrics
    
    Args:
        api_key: API key for authentication
        
    Returns:
        Performance metrics
    """
    try:
        metrics_data = await agent_service.get_agent_stats()
        return MetricsResponse(**metrics_data)
        
    except Exception as e:
        logger.error(f"Error getting metrics: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to retrieve metrics"
        )
