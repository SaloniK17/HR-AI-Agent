"""
Agent service for orchestrating HR assistant workflow
"""

import json
import logging
import asyncio
from typing import Dict, List, Any, Optional
from datetime import datetime
import uuid
import re

from app.services.gemini_service import gemini_service
from app.services.tool_service import tool_service
from app.services.employee_service import employee_service
from app.configs.settings import settings
from pydantic import BaseModel, Field, validator

logger = logging.getLogger(__name__)


# class MessageRequest(BaseModel):
#     """Request model for message processing"""
#     user_id: str = Field(..., min_length=1, max_length=50, description="Employee ID")
#     message: str = Field(..., min_length=1, max_length=2000, description="User message")
#     session_id: Optional[str] = Field(None, description="Session ID for continuity")
#
#     @validator('user_id')
#     def validate_user_id(cls, v):
#         if not v or not v.strip():
#             raise ValueError('User ID cannot be empty')
#         return v.strip()
#
#     @validator('message')
#     def validate_message(cls, v):
#         if not v or not v.strip():
#             raise ValueError('Message cannot be empty')
#         # Basic input sanitization
#         if len(v.strip()) > 2000:
#             raise ValueError('Message too long (max 2000 characters)')
#         return v.strip()


class ConversationState:
    """Manages conversation state and context"""
    
    def __init__(self, user_id: str):
        self.user_id = user_id
        self.employee_id = user_id  # Add employee_id property
        self.session_id = str(uuid.uuid4())
        self.conversation_history: List[Dict[str, str]] = []
        self.context: Dict[str, Any] = {}
        self.created_at = datetime.now()
        self.last_activity = datetime.now()
    
    def add_message(self, role: str, content: str) -> None:
        """Add message to conversation history"""
        # Validate role
        if role not in ["user", "assistant", "system"]:
            raise ValueError(f"Invalid role: {role}")
        
        # Sanitize content
        content = self._sanitize_content(content)
        
        self.conversation_history.append({
            "role": role,
            "content": content,
            "timestamp": datetime.now().isoformat()
        })
        self.last_activity = datetime.now()
        
        # Keep only last 20 messages to manage memory
        if len(self.conversation_history) > 20:
            self.conversation_history = self.conversation_history[-20:]
    
    def _sanitize_content(self, content: str) -> str:
        """Sanitize message content"""
        if not content:
            return ""
        
        # Remove potential harmful patterns
        content = re.sub(r'<script[^>]*>.*?</script>', '', content, flags=re.IGNORECASE | re.DOTALL)
        content = re.sub(r'javascript:', '', content, flags=re.IGNORECASE)
        
        # Limit length
        if len(content) > 5000:
            content = content[:5000] + "... [truncated]"
        
        return content.strip()
    
    def update_context(self, key: str, value: Any) -> None:
        """Update conversation context"""
        self.context[key] = value
        self.last_activity = datetime.now()
    
    def get_context_summary(self) -> str:
        """Get formatted context summary for AI"""
        context_parts = []
        
        if "employee_id" in self.context:
            context_parts.append(f"Employee ID: {self.context['employee_id']}")
        
        if "employee_name" in self.context:
            context_parts.append(f"Employee Name: {self.context['employee_name']}")
        
        if "department" in self.context:
            context_parts.append(f"Department: {self.context['department']}")
        
        return " | ".join(context_parts) if context_parts else "No context available"


class AgentService:
    """
    Main agent service that orchestrates the HR assistant workflow
    """
    
    def __init__(self):
        self.gemini_service = gemini_service
        self.tool_service = tool_service
        self.employee_service = employee_service
        self.active_sessions: Dict[str, ConversationState] = {}
        self.max_session_age_hours = 24
    
    async def process_message(self, 
                            employee_id: str,
                            message: str,
                            session_id: Optional[str] = None) -> Dict[str, Any]:
        """
        Process user message through the complete agent workflow
        
        Args:
            employee_id: Employee's employee ID
            message: User message
            session_id: Optional session ID for conversation continuity
            
        Returns:
            Complete response with metadata
        """
        start_time = datetime.now()
        
        try:
            # Validate inputs
            if not employee_id or not employee_id.strip():
                raise ValueError("Employee ID is required")
            if not message or not message.strip():
                raise ValueError("Message is required")
            
            # Get or create conversation state
            session = await self._get_or_create_session(employee_id, session_id)
            
            # Add user message to conversation
            session.add_message("user", message)
            
            # Extract user context
            user_context = await self._extract_user_context(employee_id, session)
            
            # Generate AI response with tool calls
            ai_response = await self.gemini_service.generate_response(
                message=message,
                conversation_history=session.conversation_history,
                user_context=user_context
            )
            
            # Process tool calls if any
            tool_results = []
            if ai_response.get("tool_calls"):
                logger.info(f"Executing {len(ai_response['tool_calls'])} tool calls")
                tool_results = await self.gemini_service.execute_tool_calls(
                    ai_response["tool_calls"]
                )
                
                # Update session context based on tool results
                await self._update_context_from_tools(session, tool_results)
                
                # Generate final response with tool results
                final_response = await self.gemini_service.generate_final_response(
                    message=message,
                    tool_results=tool_results,
                    conversation_history=session.conversation_history
                )
                
                response_text = final_response
            else:
                response_text = ai_response.get("response", "")
            
            # Validate AI response
            if not response_text:
                response_text = "I apologize, but I couldn't generate a response. Please try again."
            
            # Add AI response to conversation
            session.add_message("assistant", response_text)
            
            # Calculate processing time
            processing_time = (datetime.now() - start_time).total_seconds()
            
            # Prepare complete response
            complete_response = {
                "session_id": session.session_id,
                "employee_id": employee_id,
                "message": message,
                "response": response_text,
                "tool_calls": ai_response.get("tool_calls", []),
                "tool_results": tool_results,
                "processing_time": round(processing_time, 3),
                "timestamp": datetime.now().isoformat(),
                "context": session.context
            }
            
            logger.info(f"Processed message for user {employee_id} in {processing_time:.3f}s")
            return complete_response
            
        except ValueError as e:
            # Handle validation errors
            return {
                "session_id": session_id or "unknown",
                "employee_id": employee_id,
                "message": message,
                "response": f"Invalid input: {str(e)}",
                "tool_calls": [],
                "tool_results": [],
                "processing_time": round((datetime.now() - start_time).total_seconds(), 3),
                "timestamp": datetime.now().isoformat(),
                "error": "validation_error"
            }
            
        except Exception as e:
            logger.error(f"Error processing message for user {employee_id}: {e}")
            
            # Return error response
            return {
                "session_id": session_id or "unknown",
                "employee_id": employee_id,
                "message": message,
                "response": "I apologize, but I encountered an error while processing your request. Please try again or contact HR support.",
                "tool_calls": [],
                "tool_results": [],
                "processing_time": round((datetime.now() - start_time).total_seconds(), 3),
                "timestamp": datetime.now().isoformat(),
                "error": str(e)
            }
    
    async def _get_or_create_session(self, 
                                   employee_id: str,
                                   session_id: Optional[str] = None) -> ConversationState:
        """Get existing session or create new one"""
        # Clean up old sessions
        await self._cleanup_old_sessions()
        
        if session_id and session_id in self.active_sessions:
            session = self.active_sessions[session_id]
            if session.employee_id == employee_id:
                return session
        
        # Create new session
        session = ConversationState(employee_id)
        self.active_sessions[session.session_id] = session
        
        # Try to load employee context
        await self._load_employee_context(session)
        
        return session
    
    async def _load_employee_context(self, session: ConversationState) -> None:
        """Load basic employee context"""
        try:
            employee_data = await self.employee_service.get_employee_by_id(session.employee_id)
            if employee_data:
                session.update_context("employee_id", employee_data["employee_id"])
                session.update_context("employee_name", employee_data["full_name"])
                session.update_context("department", employee_data["department"])
                session.update_context("position", employee_data["position"])
                logger.info(f"Loaded context for employee {session.user_id}")
        except Exception as e:
            logger.warning(f"Failed to load employee context for {session.employee_id}: {e}")
    
    async def _extract_user_context(self, 
                                  employee_id: str,
                                  session: ConversationState) -> Dict[str, Any]:
        """Extract relevant user context for AI"""
        context = session.context.copy()
        context['employee_id'] = employee_id
        context["session_summary"] = session.get_context_summary()
        context["conversation_length"] = len(session.conversation_history)
        return context
    
    async def _update_context_from_tools(self, 
                                      session: ConversationState,
                                      tool_results: List[Dict[str, Any]]) -> None:
        """Update session context based on tool results"""
        for result in tool_results:
            if not result.get("success"):
                continue
            
            tool_name = result.get("name")
            tool_data = result.get("result", {}).get("data", {})
            
            # Update context based on tool type
            if tool_name == "employee_lookup" and tool_data:
                employees = tool_data.get("employees", [])
                if employees and isinstance(employees, dict):
                    # Single employee result
                    session.update_context("current_employee", employees)
                    session.update_context("employee_id", employees.get("employee_id"))
                    session.update_context("employee_name", employees.get("full_name"))
                elif employees and isinstance(employees, list):
                    # Multiple employees - store the first one as current
                    if employees:
                        session.update_context("current_employee", employees[0])
                        session.update_context("employee_id", employees[0].get("employee_id"))
                        session.update_context("employee_name", employees[0].get("full_name"))
            
            elif tool_name == "leave_balance" and tool_data:
                session.update_context("leave_balance", tool_data)
                if "employee_name" in tool_data:
                    session.update_context("employee_name", tool_data["employee_name"])
            
            elif tool_name == "apply_leave" and tool_data:
                session.update_context("last_leave_request", tool_data)
                session.update_context("employee_name", tool_data.get("employee_name"))
    
    async def _cleanup_old_sessions(self) -> None:
        """Remove old inactive sessions"""
        current_time = datetime.now()
        sessions_to_remove = []
        
        for session_id, session in self.active_sessions.items():
            age_hours = (current_time - session.last_activity).total_seconds() / 3600
            if age_hours > self.max_session_age_hours:
                sessions_to_remove.append(session_id)
        
        for session_id in sessions_to_remove:
            del self.active_sessions[session_id]
            logger.info(f"Cleaned up old session: {session_id}")
    
    async def get_conversation_history(self, 
                                     employee_id: str,
                                     session_id: str) -> Dict[str, Any]:
        """Get conversation history for a session"""
        if session_id not in self.active_sessions:
            return {"error": "Session not found"}
        
        session = self.active_sessions[session_id]
        if session.employee_id != employee_id:
            return {"error": "Access denied"}
        
        return {
            "session_id": session_id,
            "employee_id": employee_id,
            "conversation_history": session.conversation_history,
            "context": session.context,
            "created_at": session.created_at.isoformat(),
            "last_activity": session.last_activity.isoformat()
        }
    
    async def clear_session(self, employee_id: str, session_id: str) -> Dict[str, Any]:
        """Clear a conversation session"""
        if session_id not in self.active_sessions:
            return {"error": "Session not found"}
        
        session = self.active_sessions[session_id]
        if session.employee_id != employee_id:
            return {"error": "Access denied"}
        
        del self.active_sessions[session_id]
        return {"success": True, "message": "Session cleared"}
    
    async def get_session_info(self, employee_id: str) -> Dict[str, Any]:
        """Get information about user's active sessions"""
        user_sessions = []
        for session_id, session in self.active_sessions.items():
            if session.employee_id == employee_id:
                user_sessions.append({
                    "session_id": session_id,
                    "created_at": session.created_at.isoformat(),
                    "last_activity": session.last_activity.isoformat(),
                    "message_count": len(session.conversation_history),
                    "context_summary": session.get_context_summary()
                })
        
        return {
            "employee_id": employee_id,
            "active_sessions": user_sessions,
            "total_sessions": len(user_sessions)
        }
    
    async def health_check(self) -> Dict[str, Any]:
        """Perform comprehensive health check"""
        try:
            # Check all services
            gemini_healthy = await self.gemini_service.health_check()
            tool_healthy = await self.tool_service.health_check()
            employee_healthy = await self.employee_service.health_check()
            
            # Get session stats
            total_sessions = len(self.active_sessions)
            tool_stats = self.tool_service.get_execution_stats()
            
            return {
                "healthy": all([
                    gemini_healthy,
                    tool_healthy.get("healthy", False),
                    employee_healthy.get("healthy", False)
                ]),
                "services": {
                    "gemini": gemini_healthy,
                    "tool_service": tool_healthy,
                    "employee_service": employee_healthy
                },
                "sessions": {
                    "active_count": total_sessions,
                    "max_age_hours": self.max_session_age_hours
                },
                "statistics": tool_stats,
                "timestamp": datetime.now().isoformat()
            }
            
        except Exception as e:
            logger.error(f"Agent service health check failed: {e}")
            return {
                "healthy": False,
                "error": str(e),
                "timestamp": datetime.now().isoformat()
            }
    
    def get_available_tools(self) -> Dict[str, Any]:
        """Get information about available tools"""
        return self.tool_service.get_all_tools_info()
    
    async def get_agent_stats(self) -> Dict[str, Any]:
        """Get agent performance statistics"""
        try:
            tool_stats = self.tool_service.get_execution_stats()
            session_count = len(self.active_sessions)
            
            # Calculate session statistics
            total_messages = sum(
                len(session.conversation_history) 
                for session in self.active_sessions.values()
            )
            
            return {
                "sessions": {
                    "active_count": session_count,
                    "total_messages": total_messages,
                    "avg_messages_per_session": round(total_messages / session_count, 2) if session_count > 0 else 0
                },
                "tools": tool_stats,
                "timestamp": datetime.now().isoformat()
            }
            
        except Exception as e:
            logger.error(f"Error getting agent stats: {e}")
            return {
                "error": str(e),
                "timestamp": datetime.now().isoformat()
            }


# Global agent service instance
agent_service = AgentService()
