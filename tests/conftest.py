"""
Pytest configuration and fixtures
"""

import pytest
import asyncio
from typing import Generator, AsyncGenerator
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine
from sqlalchemy.orm import sessionmaker
from fastapi.testclient import TestClient

from app.main import app
from app.models import Base, get_async_session
from app.configs.settings import settings
from app.services import agent_service, gemini_service, tool_service, employee_service


# Test database URL
TEST_DATABASE_URL = "sqlite+aiosqlite:///:memory:"


@pytest.fixture(scope="session")
def event_loop():
    """Create an instance of the default event loop for the test session."""
    loop = asyncio.get_event_loop_policy().new_event_loop()
    yield loop
    loop.close()


@pytest.fixture(scope="function")
async def test_engine():
    """Create test database engine"""
    engine = create_async_engine(
        TEST_DATABASE_URL,
        echo=False,
        future=True
    )
    
    # Create tables
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    
    yield engine
    
    # Clean up
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)
    
    await engine.dispose()


@pytest.fixture(scope="function")
async def test_session(test_engine) -> AsyncGenerator[AsyncSession, None]:
    """Create test database session"""
    async_session = sessionmaker(
        test_engine, class_=AsyncSession, expire_on_commit=False
    )
    
    async with async_session() as session:
        yield session


@pytest.fixture(scope="function")
async def test_client(test_session) -> AsyncGenerator[AsyncClient, None]:
    """Create test client with database override"""
    
    # Override database dependency
    async def override_get_async_session():
        yield test_session
    
    app.dependency_overrides[get_async_session] = override_get_async_session
    
    async with AsyncClient(app=app, base_url="http://test") as client:
        yield client
    
    # Clean up
    app.dependency_overrides.clear()


@pytest.fixture(scope="function")
def sync_test_client():
    """Create synchronous test client"""
    return TestClient(app)


@pytest.fixture
def mock_employee_data():
    """Mock employee data for testing"""
    return {
        "employee_id": "TEST001",
        "first_name": "Test",
        "last_name": "User",
        "email": "test.user@company.com",
        "phone": "555-0123",
        "department": "Engineering",
        "position": "Software Engineer",
        "manager_id": "MGR001",
        "hire_date": "2023-01-15",
        "salary": 85000.00,
        "status": "active"
    }


@pytest.fixture
def mock_leave_balance_data():
    """Mock leave balance data for testing"""
    return {
        "employee_id": "TEST001",
        "leave_type": "annual",
        "total_days": 21,
        "used_days": 5,
        "balance_days": 16,
        "year": 2024
    }


@pytest.fixture
def mock_chat_request():
    """Mock chat request for testing"""
    return {
        "user_id": "TEST001",
        "message": "What is my leave balance?"
    }


@pytest.fixture
def mock_gemini_response():
    """Mock Gemini AI response"""
    return {
        "response": "You currently have 16 days of annual leave remaining.",
        "tool_calls": [
            {
                "name": "leave_balance",
                "parameters": {"employee_id": "TEST001"}
            }
        ],
        "tool_results": [],
        "requires_action": True
    }


@pytest.fixture
async def sample_employee(test_session):
    """Create a sample employee in test database"""
    from app.models import Employee
    
    employee = Employee(
        employee_id="TEST001",
        first_name="Test",
        last_name="User",
        email="test.user@company.com",
        department="Engineering",
        position="Software Engineer",
        hire_date="2023-01-15",
        status="active"
    )
    
    test_session.add(employee)
    await test_session.commit()
    await test_session.refresh(employee)
    
    return employee


@pytest.fixture
async def sample_leave_balance(test_session, sample_employee):
    """Create sample leave balance in test database"""
    from app.models import LeaveBalance
    
    leave_balance = LeaveBalance(
        employee_id=sample_employee.employee_id,
        leave_type="annual",
        total_days=21,
        used_days=5,
        year=2024
    )
    
    test_session.add(leave_balance)
    await test_session.commit()
    await test_session.refresh(leave_balance)
    
    return leave_balance


@pytest.fixture
def mock_settings():
    """Mock settings for testing"""
    original_values = {}
    
    # Store original values
    for key in ["database_url", "redis_url", "gemini_api_key"]:
        if hasattr(settings, key):
            original_values[key] = getattr(settings, key)
    
    # Set test values
    settings.database_url = TEST_DATABASE_URL
    settings.redis_url = "redis://localhost:6379/1"  # Use test DB
    settings.gemini_api_key = "test-api-key"
    
    yield settings
    
    # Restore original values
    for key, value in original_values.items():
        setattr(settings, key, value)


# Mock services
@pytest.fixture
def mock_gemini_service(monkeypatch):
    """Mock Gemini service"""
    class MockGeminiService:
        async def generate_response(self, message, conversation_history=None, user_context=None):
            return {
                "response": f"Mock response to: {message}",
                "tool_calls": [],
                "tool_results": [],
                "requires_action": False
            }
        
        async def execute_tool_calls(self, tool_calls):
            return []
        
        async def generate_final_response(self, message, tool_results, conversation_history=None):
            return "Final mock response"
        
        async def health_check(self):
            return True
    
    mock_service = MockGeminiService()
    monkeypatch.setattr("app.services.gemini_service.gemini_service", mock_service)
    return mock_service


@pytest.fixture
def mock_tool_service(monkeypatch):
    """Mock tool service"""
    class MockToolService:
        def get_all_tools_info(self):
            return {
                "leave_balance": {
                    "name": "leave_balance",
                    "description": "Check leave balance",
                    "parameters": {"employee_id": {"type": "string"}},
                    "required_parameters": ["employee_id"]
                }
            }
        
        async def execute_tool_call(self, tool_name, parameters, user_id=None):
            return {
                "success": True,
                "data": {"balance_days": 16},
                "tool_name": tool_name
            }
        
        async def health_check(self):
            return {"healthy": True}
    
    mock_service = MockToolService()
    monkeypatch.setattr("app.services.tool_service.tool_service", mock_service)
    return mock_service


@pytest.fixture
def mock_employee_service(monkeypatch):
    """Mock employee service"""
    class MockEmployeeService:
        async def get_employee_by_id(self, employee_id):
            if employee_id == "TEST001":
                return {
                    "employee_id": "TEST001",
                    "first_name": "Test",
                    "last_name": "User",
                    "email": "test.user@company.com",
                    "department": "Engineering"
                }
            return None
        
        async def health_check(self):
            return {"healthy": True}
    
    mock_service = MockEmployeeService()
    monkeypatch.setattr("app.services.employee_service.employee_service", mock_service)
    return mock_service


# Test markers
pytest_plugins = ["pytest_asyncio"]

# Configure pytest
def pytest_configure(config):
    """Configure pytest with custom markers"""
    config.addinivalue_line(
        "markers", "unit: mark test as a unit test"
    )
    config.addinivalue_line(
        "markers", "integration: mark test as an integration test"
    )
    config.addinivalue_line(
        "markers", "slow: mark test as slow running"
    )
    config.addinivalue_line(
        "markers", "external: mark test as requiring external services"
    )


# Async test configuration
@pytest.fixture(scope="session")
def anyio_backend():
    """Configure anyio backend for async tests"""
    return "asyncio"
