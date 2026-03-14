"""
Tool service for managing tool execution and orchestration
"""

import logging
import asyncio
from typing import Dict, List, Any, Optional
from datetime import datetime
from pydantic import BaseModel, Field, validator

from app.tools import tool_registry, execute_tool, ToolOutput
from app.configs.settings import settings

logger = logging.getLogger(__name__)


class ToolExecutionRequest(BaseModel):
    """Request model for tool execution"""
    tool_name: str = Field(..., min_length=1, max_length=100, description="Name of the tool to execute")
    parameters: Dict[str, Any] = Field(default_factory=dict, description="Parameters for the tool")
    user_id: Optional[str] = Field(None, description="User ID for tracking")
    
    @validator('tool_name')
    def validate_tool_name(cls, v):
        if not v or not v.strip():
            raise ValueError('Tool name is required')
        if not v.replace('_', '').isalnum():
            raise ValueError('Tool name must be alphanumeric with underscores')
        return v.strip()
    
    @validator('parameters')
    def validate_parameters(cls, v):
        if not isinstance(v, dict):
            raise ValueError('Parameters must be a dictionary')
        return v


class ToolService:
    """
    Service for managing tool execution and orchestration
    """
    
    def __init__(self):
        self.registry = tool_registry
        self.execution_history: List[Dict[str, Any]] = []
        self.max_history_size = 1000
    
    async def execute_tool_call(self, 
                              tool_name: str, 
                              parameters: Dict[str, Any],
                              user_id: Optional[str] = None) -> Dict[str, Any]:
        """
        Execute a single tool call with logging and error handling
        
        Args:
            tool_name: Name of the tool to execute
            parameters: Parameters for the tool
            user_id: Optional user ID for tracking
            
        Returns:
            Dictionary containing execution result
        """
        start_time = datetime.now()
        
        try:
            # Validate inputs
            if not tool_name or not tool_name.strip():
                raise ValueError("Tool name is required")
            
            if not isinstance(parameters, dict):
                raise ValueError("Parameters must be a dictionary")
            
            # Check if tool exists
            tool = self.registry.get_tool(tool_name)
            if not tool:
                raise ValueError(f"Tool '{tool_name}' not found")
            
            # Log execution start
            logger.info(f"Executing tool: {tool_name} with parameters: {parameters}")
            
            # Execute tool with timeout
            result = await asyncio.wait_for(
                execute_tool(tool_name, **parameters),
                timeout=settings.request_timeout
            )
            
            # Calculate execution time
            execution_time = (datetime.now() - start_time).total_seconds()
            
            # Prepare execution record
            execution_record = {
                "tool_name": tool_name,
                "parameters": parameters,
                "result": result.dict(),
                "success": result.success,
                "execution_time": execution_time,
                "timestamp": start_time.isoformat(),
                "user_id": user_id
            }
            
            # Add to history
            self._add_to_history(execution_record)
            
            # Log execution result
            if result.success:
                logger.info(f"Tool {tool_name} executed successfully in {execution_time:.2f}s")
            else:
                logger.warning(f"Tool {tool_name} failed: {result.error}")
            
            return {
                "success": result.success,
                "data": result.data,
                "error": result.error,
                "execution_time": execution_time,
                "tool_name": tool_name
            }
            
        except asyncio.TimeoutError:
            execution_time = (datetime.now() - start_time).total_seconds()
            error_msg = f"Tool execution timeout: {tool_name}"
            
            logger.error(error_msg)
            
            execution_record = {
                "tool_name": tool_name,
                "parameters": parameters,
                "result": {"success": False, "error": error_msg},
                "success": False,
                "execution_time": execution_time,
                "timestamp": start_time.isoformat(),
                "user_id": user_id
            }
            self._add_to_history(execution_record)
            
            return {
                "success": False,
                "data": None,
                "error": error_msg,
                "execution_time": execution_time,
                "tool_name": tool_name
            }
            
        except ValueError as e:
            execution_time = (datetime.now() - start_time).total_seconds()
            error_msg = f"Validation error: {str(e)}"
            
            logger.warning(error_msg)
            
            execution_record = {
                "tool_name": tool_name,
                "parameters": parameters,
                "result": {"success": False, "error": error_msg},
                "success": False,
                "execution_time": execution_time,
                "timestamp": start_time.isoformat(),
                "user_id": user_id
            }
            self._add_to_history(execution_record)
            
            return {
                "success": False,
                "data": None,
                "error": error_msg,
                "execution_time": execution_time,
                "tool_name": tool_name
            }
            
        except Exception as e:
            execution_time = (datetime.now() - start_time).total_seconds()
            error_msg = f"Unexpected error executing tool {tool_name}: {str(e)}"
            
            logger.error(error_msg)
            
            # Record failed execution
            execution_record = {
                "tool_name": tool_name,
                "parameters": parameters,
                "result": {"success": False, "error": error_msg},
                "success": False,
                "execution_time": execution_time,
                "timestamp": start_time.isoformat(),
                "user_id": user_id
            }
            self._add_to_history(execution_record)
            
            return {
                "success": False,
                "data": None,
                "error": error_msg,
                "execution_time": execution_time,
                "tool_name": tool_name
            }
    
    async def execute_multiple_tools(self, 
                                    tool_calls: List[Dict[str, Any]],
                                    user_id: Optional[str] = None,
                                    parallel: bool = True) -> List[Dict[str, Any]]:
        """
        Execute multiple tool calls
        
        Args:
            tool_calls: List of tool calls with name and parameters
            user_id: Optional user ID for tracking
            parallel: Whether to execute tools in parallel
            
        Returns:
            List of execution results
        """
        if parallel:
            # Execute tools in parallel
            tasks = []
            for tool_call in tool_calls:
                task = self.execute_tool_call(
                    tool_call["name"],
                    tool_call["parameters"],
                    user_id
                )
                tasks.append(task)
            
            results = await asyncio.gather(*tasks, return_exceptions=True)
            
            # Handle exceptions
            processed_results = []
            for i, result in enumerate(results):
                if isinstance(result, Exception):
                    processed_results.append({
                        "success": False,
                        "data": None,
                        "error": f"Parallel execution error: {str(result)}",
                        "execution_time": 0,
                        "tool_name": tool_calls[i]["name"]
                    })
                else:
                    processed_results.append(result)
            
            return processed_results
        else:
            # Execute tools sequentially
            results = []
            for tool_call in tool_calls:
                result = await self.execute_tool_call(
                    tool_call["name"],
                    tool_call["parameters"],
                    user_id
                )
                results.append(result)
            
            return results
    
    def get_tool_info(self, tool_name: str) -> Optional[Dict[str, Any]]:
        """
        Get information about a specific tool
        
        Args:
            tool_name: Name of the tool
            
        Returns:
            Tool metadata or None if not found
        """
        metadata = self.registry.get_tool_metadata(tool_name)
        if metadata:
            return metadata.dict()
        return None
    
    def get_all_tools_info(self) -> Dict[str, Dict[str, Any]]:
        """
        Get information about all available tools
        
        Returns:
            Dictionary of all tool metadata
        """
        return self.registry.get_all_metadata()
    
    def get_tools_by_category(self, category: str) -> List[Dict[str, Any]]:
        """
        Get tools by category
        
        Args:
            category: Tool category
            
        Returns:
            List of tools in the category
        """
        tools = self.registry.get_tools_by_category(category)
        return [tool.metadata.dict() for tool in tools]
    
    def get_execution_history(self, 
                            user_id: Optional[str] = None,
                            tool_name: Optional[str] = None,
                            limit: int = 50) -> List[Dict[str, Any]]:
        """
        Get tool execution history
        
        Args:
            user_id: Filter by user ID
            tool_name: Filter by tool name
            limit: Maximum number of records to return
            
        Returns:
            List of execution records
        """
        history = self.execution_history.copy()
        
        # Apply filters
        if user_id:
            history = [record for record in history if record.get("user_id") == user_id]
        
        if tool_name:
            history = [record for record in history if record.get("tool_name") == tool_name]
        
        # Sort by timestamp (most recent first)
        history.sort(key=lambda x: x["timestamp"], reverse=True)
        
        return history[:limit]
    
    def get_execution_stats(self) -> Dict[str, Any]:
        """
        Get execution statistics
        
        Returns:
            Dictionary with execution statistics
        """
        total_executions = len(self.execution_history)
        successful_executions = sum(1 for record in self.execution_history if record["success"])
        failed_executions = total_executions - successful_executions
        
        # Calculate average execution time
        execution_times = [record["execution_time"] for record in self.execution_history]
        avg_execution_time = sum(execution_times) / len(execution_times) if execution_times else 0
        
        # Tool usage stats
        tool_usage = {}
        for record in self.execution_history:
            tool_name = record["tool_name"]
            if tool_name not in tool_usage:
                tool_usage[tool_name] = {"total": 0, "success": 0}
            tool_usage[tool_name]["total"] += 1
            if record["success"]:
                tool_usage[tool_name]["success"] += 1
        
        return {
            "total_executions": total_executions,
            "successful_executions": successful_executions,
            "failed_executions": failed_executions,
            "success_rate": (successful_executions / total_executions * 100) if total_executions > 0 else 0,
            "average_execution_time": round(avg_execution_time, 3),
            "tool_usage": tool_usage
        }
    
    def _add_to_history(self, record: Dict[str, Any]) -> None:
        """
        Add execution record to history
        
        Args:
            record: Execution record to add
        """
        self.execution_history.append(record)
        
        # Maintain history size limit
        if len(self.execution_history) > self.max_history_size:
            self.execution_history = self.execution_history[-self.max_history_size:]
    
    def clear_history(self) -> None:
        """Clear execution history"""
        self.execution_history.clear()
        logger.info("Tool execution history cleared")
    
    async def health_check(self) -> Dict[str, Any]:
        """
        Perform health check on tool service
        
        Returns:
            Health check results
        """
        try:
            # Test tool registry
            tools_count = len(self.registry.list_tools())
            
            # Test a simple tool execution (if any tools are available)
            test_result = None
            if tools_count > 0:
                # Try to get employee lookup tool for testing
                tool = self.registry.get_tool("employee_lookup")
                if tool:
                    # Test with invalid parameters to check validation
                    test_result = await tool.safe_execute()
            
            return {
                "healthy": True,
                "tools_available": tools_count,
                "history_size": len(self.execution_history),
                "test_execution": test_result.success if test_result else None,
                "timestamp": datetime.now().isoformat()
            }
            
        except Exception as e:
            logger.error(f"Tool service health check failed: {e}")
            return {
                "healthy": False,
                "error": str(e),
                "timestamp": datetime.now().isoformat()
            }


# Global tool service instance
tool_service = ToolService()
