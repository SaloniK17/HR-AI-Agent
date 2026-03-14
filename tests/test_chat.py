"""
Tests for chat endpoints
"""

import pytest
from httpx import AsyncClient
from fastapi.testclient import TestClient
from unittest.mock import AsyncMock, patch

from app.schemas.chat_request import ChatRequest


class TestChatEndpoints:
    """Test chat API endpoints"""

    @pytest.mark.asyncio
    async def test_chat_endpoint_success(self, test_client: AsyncClient, mock_gemini_service):
        """Test successful chat request"""
        request_data = {
            "user_id": "TEST001",
            "message": "Hello, how are you?"
        }
        
        response = await test_client.post("/chat/", json=request_data)
        
        assert response.status_code == 200
        data = response.json()
        
        assert "session_id" in data
        assert "user_id" in data
        assert "response" in data
        assert "processing_time" in data
        assert "timestamp" in data
        assert data["user_id"] == "TEST001"
        assert data["message"] == "Hello, how are you?"

    @pytest.mark.asyncio
    async def test_chat_endpoint_with_session_id(self, test_client: AsyncClient, mock_gemini_service):
        """Test chat request with session ID"""
        request_data = {
            "user_id": "TEST001",
            "message": "What's my leave balance?",
            "session_id": "test-session-123"
        }
        
        response = await test_client.post("/chat/", json=request_data)
        
        assert response.status_code == 200
        data = response.json()
        assert data["session_id"] == "test-session-123"

    @pytest.mark.asyncio
    async def test_chat_endpoint_validation_error(self, test_client: AsyncClient):
        """Test chat request with invalid data"""
        # Missing user_id
        request_data = {
            "message": "Hello"
        }
        
        response = await test_client.post("/chat/", json=request_data)
        assert response.status_code == 422

    @pytest.mark.asyncio
    async def test_chat_endpoint_empty_message(self, test_client: AsyncClient):
        """Test chat request with empty message"""
        request_data = {
            "user_id": "TEST001",
            "message": ""
        }
        
        response = await test_client.post("/chat/", json=request_data)
        assert response.status_code == 422

    @pytest.mark.asyncio
    async def test_chat_endpoint_long_message(self, test_client: AsyncClient):
        """Test chat request with message too long"""
        request_data = {
            "user_id": "TEST001",
            "message": "a" * 2001  # Exceeds 2000 character limit
        }
        
        response = await test_client.post("/chat/", json=request_data)
        assert response.status_code == 422

    @pytest.mark.asyncio
    async def test_health_check_endpoint(self, test_client: AsyncClient):
        """Test health check endpoint"""
        response = await test_client.get("/chat/health")
        
        assert response.status_code == 200
        data = response.json()
        
        assert "healthy" in data
        assert "services" in data
        assert "sessions" in data
        assert "statistics" in data
        assert "timestamp" in data

    @pytest.mark.asyncio
    async def test_get_user_sessions(self, test_client: AsyncClient):
        """Test getting user sessions"""
        response = await test_client.get("/chat/sessions/TEST001")
        
        assert response.status_code == 200
        data = response.json()
        
        assert "user_id" in data
        assert "active_sessions" in data
        assert "total_sessions" in data
        assert data["user_id"] == "TEST001"

    @pytest.mark.asyncio
    async def test_get_user_sessions_invalid_user(self, test_client: AsyncClient):
        """Test getting sessions for invalid user"""
        response = await test_client.get("/chat/sessions/")
        
        assert response.status_code == 404

    @pytest.mark.asyncio
    async def test_get_conversation_history(self, test_client: AsyncClient):
        """Test getting conversation history"""
        # First create a session by sending a message
        request_data = {
            "user_id": "TEST001",
            "message": "Hello"
        }
        await test_client.post("/chat/", json=request_data)
        
        # Get session history (this would need a real session ID in practice)
        response = await test_client.get("/chat/sessions/TEST001/fake-session-id/history")
        
        # Should return 404 for non-existent session
        assert response.status_code == 404

    @pytest.mark.asyncio
    async def test_clear_session(self, test_client: AsyncClient):
        """Test clearing a session"""
        response = await test_client.delete("/chat/sessions/TEST001/fake-session-id")
        
        # Should return 404 for non-existent session
        assert response.status_code == 404

    @pytest.mark.asyncio
    async def test_get_available_tools(self, test_client: AsyncClient):
        """Test getting available tools"""
        response = await test_client.get("/chat/tools")
        
        assert response.status_code == 200
        data = response.json()
        
        assert "tools" in data
        assert isinstance(data["tools"], dict)

    @pytest.mark.asyncio
    async def test_get_metrics(self, test_client: AsyncClient):
        """Test getting metrics"""
        response = await test_client.get("/chat/metrics")
        
        assert response.status_code == 200
        data = response.json()
        
        assert "sessions" in data
        assert "tools" in data
        assert "timestamp" in data

    @pytest.mark.asyncio
    async def test_chat_with_tool_execution(self, test_client: AsyncClient, mock_gemini_service):
        """Test chat with tool execution"""
        # Mock Gemini to return tool calls
        mock_gemini_service.generate_response = AsyncMock(return_value={
            "response": "",
            "tool_calls": [
                {
                    "name": "leave_balance",
                    "parameters": {"employee_id": "TEST001"}
                }
            ],
            "tool_results": [],
            "requires_action": True
        })
        
        mock_gemini_service.execute_tool_calls = AsyncMock(return_value=[
            {
                "name": "leave_balance",
                "parameters": {"employee_id": "TEST001"},
                "result": {"success": True, "data": {"balance_days": 16}},
                "success": True
            }
        ])
        
        mock_gemini_service.generate_final_response = AsyncMock(
            return_value="You have 16 days of leave remaining."
        )
        
        request_data = {
            "user_id": "TEST001",
            "message": "What's my leave balance?"
        }
        
        response = await test_client.post("/chat/", json=request_data)
        
        assert response.status_code == 200
        data = response.json()
        
        assert "tool_calls" in data
        assert "tool_results" in data
        assert len(data["tool_calls"]) > 0
        assert data["response"] == "You have 16 days of leave remaining."

    @pytest.mark.asyncio
    async def test_chat_with_api_key(self, test_client: AsyncClient, mock_gemini_service):
        """Test chat with API key authentication"""
        # This test would require setting up API key in settings
        request_data = {
            "user_id": "TEST001",
            "message": "Hello"
        }
        
        response = await test_client.post("/chat/", json=request_data)
        
        # Should work without API key if not configured
        assert response.status_code == 200

    @pytest.mark.asyncio
    async def test_chat_error_handling(self, test_client: AsyncClient):
        """Test chat error handling"""
        with patch('app.services.agent_service.agent_service.process_message', 
                  side_effect=Exception("Test error")):
            
            request_data = {
                "user_id": "TEST001",
                "message": "Hello"
            }
            
            response = await test_client.post("/chat/", json=request_data)
            
            assert response.status_code == 500
            data = response.json()
            assert "error" in data


class TestChatRequestSchema:
    """Test chat request schema validation"""

    def test_valid_chat_request(self):
        """Test valid chat request"""
        request = ChatRequest(
            user_id="TEST001",
            message="Hello, how are you?"
        )
        
        assert request.user_id == "TEST001"
        assert request.message == "Hello, how are you?"
        assert request.session_id is None

    def test_chat_request_with_session(self):
        """Test chat request with session ID"""
        request = ChatRequest(
            user_id="TEST001",
            message="Hello",
            session_id="session-123"
        )
        
        assert request.session_id == "session-123"

    def test_invalid_user_id_empty(self):
        """Test invalid empty user ID"""
        with pytest.raises(ValueError):
            ChatRequest(user_id="", message="Hello")

    def test_invalid_user_id_whitespace(self):
        """Test invalid whitespace-only user ID"""
        with pytest.raises(ValueError):
            ChatRequest(user_id="   ", message="Hello")

    def test_invalid_message_empty(self):
        """Test invalid empty message"""
        with pytest.raises(ValueError):
            ChatRequest(user_id="TEST001", message="")

    def test_invalid_message_too_long(self):
        """Test invalid message too long"""
        with pytest.raises(ValueError):
            ChatRequest(user_id="TEST001", message="a" * 2001)

    def test_message_sanitization(self):
        """Test message sanitization"""
        request = ChatRequest(
            user_id="TEST001",
            message="  Hello with spaces  "
        )
        
        assert request.message == "Hello with spaces"


class TestIntegration:
    """Integration tests"""

    @pytest.mark.integration
    @pytest.mark.asyncio
    async def test_full_chat_flow(self, test_client: AsyncClient, sample_employee, sample_leave_balance):
        """Test full chat flow with database"""
        request_data = {
            "user_id": "TEST001",
            "message": "What's my leave balance?"
        }
        
        response = await test_client.post("/chat/", json=request_data)
        
        assert response.status_code == 200
        data = response.json()
        
        assert "session_id" in data
        assert "response" in data
        assert data["user_id"] == "TEST001"

    @pytest.mark.integration
    @pytest.mark.asyncio
    async def test_session_continuity(self, test_client: AsyncClient):
        """Test session continuity across multiple messages"""
        # First message
        request1 = {
            "user_id": "TEST001",
            "message": "Hello, my name is John"
        }
        
        response1 = await test_client.post("/chat/", json=request1)
        assert response1.status_code == 200
        session_id = response1.json()["session_id"]
        
        # Second message with session
        request2 = {
            "user_id": "TEST001",
            "message": "What's my name?",
            "session_id": session_id
        }
        
        response2 = await test_client.post("/chat/", json=request2)
        assert response2.status_code == 200
        
        # Should maintain same session
        assert response2.json()["session_id"] == session_id
