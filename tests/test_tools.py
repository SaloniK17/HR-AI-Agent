"""
Tests for AI tools
"""

import pytest
from unittest.mock import AsyncMock, patch

from app.tools import tool_registry, execute_tool
from app.tools.base_tool import BaseTool, ToolOutput
from app.tools.employee_lookup_tool import EmployeeLookupTool
from app.tools.leave_balance_tool import LeaveBalanceTool
from app.tools.apply_leave_tool import ApplyLeaveTool
from app.tools.policy_lookup_tool import PolicyLookupTool


class TestToolRegistry:
    """Test tool registry functionality"""

    def test_tool_registration(self):
        """Test tool registration"""
        # Get initial count
        initial_count = len(tool_registry.list_tools())
        
        # Register a test tool
        @tool_registry.register_tool
        class TestTool(BaseTool):
            async def execute(self, **kwargs):
                return ToolOutput(success=True, data={"test": True})
        
        # Check tool was registered
        assert "testtool" in tool_registry.list_tools()
        assert len(tool_registry.list_tools()) == initial_count + 1

    def test_get_tool(self):
        """Test getting a tool by name"""
        tool = tool_registry.get_tool("employee_lookup")
        assert tool is not None
        assert isinstance(tool, EmployeeLookupTool)

    def test_get_nonexistent_tool(self):
        """Test getting non-existent tool"""
        tool = tool_registry.get_tool("nonexistent_tool")
        assert tool is None

    def test_list_tools(self):
        """Test listing all tools"""
        tools = tool_registry.list_tools()
        assert isinstance(tools, list)
        assert len(tools) > 0
        assert "employee_lookup" in tools
        assert "leave_balance" in tools

    def test_get_tool_metadata(self):
        """Test getting tool metadata"""
        metadata = tool_registry.get_tool_metadata("employee_lookup")
        assert metadata is not None
        assert metadata.name == "employee_lookup"
        assert metadata.description is not None
        assert isinstance(metadata.parameters, dict)

    def test_get_all_metadata(self):
        """Test getting all tool metadata"""
        all_metadata = tool_registry.get_all_metadata()
        assert isinstance(all_metadata, dict)
        assert len(all_metadata) > 0
        assert "employee_lookup" in all_metadata

    def test_unregister_tool(self):
        """Test unregistering a tool"""
        # Register a test tool first
        @tool_registry.register_tool
        class TestTool(BaseTool):
            async def execute(self, **kwargs):
                return ToolOutput(success=True, data={"test": True})
        
        # Unregister it
        result = tool_registry.unregister("testtool")
        assert result is True
        
        # Check it's gone
        assert "testtool" not in tool_registry.list_tools()

    def test_unregister_nonexistent_tool(self):
        """Test unregistering non-existent tool"""
        result = tool_registry.unregister("nonexistent_tool")
        assert result is False


class TestEmployeeLookupTool:
    """Test employee lookup tool"""

    @pytest.mark.asyncio
    async def test_lookup_by_employee_id(self, test_session, sample_employee):
        """Test looking up employee by ID"""
        tool = EmployeeLookupTool()
        
        result = await tool.execute(employee_id="TEST001")
        
        assert result.success is True
        assert result.data is not None
        assert "employees" in result.data
        assert result.data["employees"]["employee_id"] == "TEST001"

    @pytest.mark.asyncio
    async def test_lookup_by_email(self, test_session, sample_employee):
        """Test looking up employee by email"""
        tool = EmployeeLookupTool()
        
        result = await tool.execute(email="test.user@company.com")
        
        assert result.success is True
        assert result.data is not None
        assert result.data["employees"]["employee_id"] == "TEST001"

    @pytest.mark.asyncio
    async def test_lookup_by_name(self, test_session, sample_employee):
        """Test looking up employee by name"""
        tool = EmployeeLookupTool()
        
        result = await tool.execute(name="Test")
        
        assert result.success is True
        assert result.data is not None
        assert isinstance(result.data["employees"], list)
        assert len(result.data["employees"]) > 0

    @pytest.mark.asyncio
    async def test_lookup_not_found(self, test_session):
        """Test looking up non-existent employee"""
        tool = EmployeeLookupTool()
        
        result = await tool.execute(employee_id="NONEXISTENT")
        
        assert result.success is False
        assert "not found" in result.error.lower()

    @pytest.mark.asyncio
    async def test_lookup_no_parameters(self, test_session):
        """Test lookup with no parameters"""
        tool = EmployeeLookupTool()
        
        result = await tool.execute()
        
        assert result.success is False
        assert "required" in result.error.lower()


class TestLeaveBalanceTool:
    """Test leave balance tool"""

    @pytest.mark.asyncio
    async def test_get_leave_balance(self, test_session, sample_employee, sample_leave_balance):
        """Test getting leave balance"""
        tool = LeaveBalanceTool()
        
        result = await tool.execute(employee_id="TEST001")
        
        assert result.success is True
        assert result.data is not None
        assert "employee_id" in result.data
        assert "leave_balances" in result.data
        assert result.data["employee_id"] == "TEST001"

    @pytest.mark.asyncio
    async def test_get_specific_leave_type(self, test_session, sample_employee, sample_leave_balance):
        """Test getting specific leave type balance"""
        tool = LeaveBalanceTool()
        
        result = await tool.execute(employee_id="TEST001", leave_type="annual")
        
        assert result.success is True
        assert result.data is not None
        assert result.data["leave_type"] == "annual"
        assert "balance_days" in result.data

    @pytest.mark.asyncio
    async def test_get_leave_balance_not_found(self, test_session):
        """Test getting leave balance for non-existent employee"""
        tool = LeaveBalanceTool()
        
        result = await tool.execute(employee_id="NONEXISTENT")
        
        assert result.success is False
        assert "not found" in result.error.lower()

    @pytest.mark.asyncio
    async def test_create_default_balances(self, test_session, sample_employee):
        """Test creating default leave balances"""
        tool = LeaveBalanceTool()
        
        # This should create default balances
        result = await tool.execute(employee_id="TEST001")
        
        assert result.success is True
        assert result.data is not None
        assert "summary" in result.data


class TestApplyLeaveTool:
    """Test apply leave tool"""

    @pytest.mark.asyncio
    async def test_apply_leave_success(self, test_session, sample_employee, sample_leave_balance):
        """Test successful leave application"""
        tool = ApplyLeaveTool()
        
        result = await tool.execute(
            employee_id="TEST001",
            leave_type="annual",
            start_date="2024-12-01",
            end_date="2024-12-03",
            reason="Vacation"
        )
        
        assert result.success is True
        assert result.data is not None
        assert "request_id" in result.data
        assert result.data["status"] == "pending"
        assert result.data["total_days"] == 3

    @pytest.mark.asyncio
    async def test_apply_leave_insufficient_balance(self, test_session, sample_employee):
        """Test applying leave with insufficient balance"""
        tool = ApplyLeaveTool()
        
        result = await tool.execute(
            employee_id="TEST001",
            leave_type="annual",
            start_date="2024-12-01",
            end_date="2024-12-30",  # 30 days, more than available
            reason="Long vacation"
        )
        
        assert result.success is False
        assert "insufficient" in result.error.lower()

    @pytest.mark.asyncio
    async def test_apply_leave_invalid_dates(self, test_session, sample_employee):
        """Test applying leave with invalid dates"""
        tool = ApplyLeaveTool()
        
        # End date before start date
        result = await tool.execute(
            employee_id="TEST001",
            leave_type="annual",
            start_date="2024-12-10",
            end_date="2024-12-05",
            reason="Invalid dates"
        )
        
        assert result.success is False
        assert "after" in result.error.lower()

    @pytest.mark.asyncio
    async def test_apply_leave_past_date(self, test_session, sample_employee):
        """Test applying leave for past date"""
        tool = ApplyLeaveTool()
        
        result = await tool.execute(
            employee_id="TEST001",
            leave_type="annual",
            start_date="2020-01-01",  # Past date
            end_date="2020-01-02",
            reason="Past leave"
        )
        
        assert result.success is False
        assert "past" in result.error.lower()


class TestPolicyLookupTool:
    """Test policy lookup tool"""

    @pytest.mark.asyncio
    async def test_search_policy_by_keyword(self, test_session):
        """Test searching policy by keyword"""
        # First create a test policy
        from app.models import HRPolicy
        
        policy = HRPolicy(
            category="leave",
            title="Annual Leave Policy",
            content="Full-time employees get 21 days of annual leave per year.",
            keywords="annual, leave, vacation"
        )
        
        test_session.add(policy)
        await test_session.commit()
        
        tool = PolicyLookupTool()
        
        result = await tool.execute(query="annual leave")
        
        assert result.success is True
        assert result.data is not None
        assert "policies" in result.data
        assert len(result.data["policies"]) > 0

    @pytest.mark.asyncio
    async def test_search_policy_by_category(self, test_session):
        """Test searching policy by category"""
        # First create a test policy
        from app.models import HRPolicy
        
        policy = HRPolicy(
            category="benefits",
            title="Health Insurance",
            content="All employees get health insurance coverage.",
            keywords="health, insurance, benefits"
        )
        
        test_session.add(policy)
        await test_session.commit()
        
        tool = PolicyLookupTool()
        
        result = await tool.execute(query="insurance", category="benefits")
        
        assert result.success is True
        assert result.data is not None
        assert "policies" in result.data
        assert len(result.data["policies"]) > 0

    @pytest.mark.asyncio
    async def test_search_policy_not_found(self, test_session):
        """Test searching for non-existent policy"""
        tool = PolicyLookupTool()
        
        result = await tool.execute(query="nonexistent policy")
        
        assert result.success is False
        assert "not found" in result.error.lower()

    @pytest.mark.asyncio
    async def test_search_policy_empty_query(self, test_session):
        """Test searching with empty query"""
        tool = PolicyLookupTool()
        
        result = await tool.execute(query="")
        
        assert result.success is False
        assert "required" in result.error.lower()


class TestToolExecution:
    """Test tool execution framework"""

    @pytest.mark.asyncio
    async def test_execute_tool_success(self, test_session, sample_employee):
        """Test successful tool execution"""
        result = await execute_tool("employee_lookup", employee_id="TEST001")
        
        assert result.success is True
        assert result.data is not None

    @pytest.mark.asyncio
    async def test_execute_tool_not_found(self):
        """Test executing non-existent tool"""
        result = await execute_tool("nonexistent_tool", param="value")
        
        assert result.success is False
        assert "not found" in result.error.lower()

    @pytest.mark.asyncio
    async def test_execute_tool_validation_error(self):
        """Test tool execution with validation error"""
        result = await execute_tool("employee_lookup")  # Missing required parameter
        
        assert result.success is False
        assert "required" in result.error.lower()


class TestToolErrorHandling:
    """Test tool error handling"""

    @pytest.mark.asyncio
    async def test_tool_database_error(self):
        """Test tool behavior with database error"""
        tool = EmployeeLookupTool()
        
        # Mock database session to raise an error
        with patch('app.models.get_async_session') as mock_session:
            mock_session.return_value.__aenter__.side_effect = Exception("Database error")
            
            result = await tool.execute(employee_id="TEST001")
            
            assert result.success is False
            assert "error" in result.error.lower()

    @pytest.mark.asyncio
    async def test_tool_timeout_handling(self):
        """Test tool timeout handling"""
        tool = EmployeeLookupTool()
        
        # Mock slow operation
        with patch('app.models.get_async_session') as mock_session:
            import asyncio
            mock_session.return_value.__aenter__.side_effect = asyncio.TimeoutError("Timeout")
            
            result = await tool.execute(employee_id="TEST001")
            
            assert result.success is False
