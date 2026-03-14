"""
Base tool class and tool registry system
"""

import asyncio
import logging
from abc import ABC, abstractmethod
from typing import Any, Dict, List, Optional, Callable, Union
from pydantic import BaseModel, Field
import inspect

logger = logging.getLogger(__name__)


class ToolInput(BaseModel):
    """Base tool input schema"""
    pass


class ToolOutput(BaseModel):
    """Base tool output schema"""
    success: bool = Field(default=True)
    data: Optional[Dict[str, Any]] = Field(default=None)
    error: Optional[str] = Field(default=None)


class ToolMetadata(BaseModel):
    """Tool metadata for registration"""
    name: str
    description: str
    parameters: Dict[str, Any]
    required_parameters: List[str]
    examples: List[str] = Field(default_factory=list)
    category: str = Field(default="general")


class BaseTool(ABC):
    """
    Abstract base class for all tools
    """
    
    def __init__(self):
        self.name = self.__class__.__name__.lower().replace('tool', '')
        self.description = self.__doc__ or "No description available"
        self.metadata = self._get_metadata()
    
    @abstractmethod
    async def execute(self, **kwargs) -> ToolOutput:
        """
        Execute the tool with given parameters
        
        Args:
            **kwargs: Tool-specific parameters
            
        Returns:
            ToolOutput: Result of tool execution
        """
        pass
    
    def _get_metadata(self) -> ToolMetadata:
        """
        Extract tool metadata from method signature and docstring
        """
        try:
            # Get execute method signature
            sig = inspect.signature(self.execute)
            parameters = {}
            required_parameters = []
            
            for param_name, param in sig.parameters.items():
                if param_name == 'self':
                    continue
                
                # Handle type annotation properly
                param_type = self._get_type_string(param.annotation)
                param_default = param.default if param.default != inspect.Parameter.empty else None
                
                param_info = {
                    'type': param_type,
                    'default': param_default,
                    'description': f"Parameter {param_name}"
                }
                parameters[param_name] = param_info
                
                if param.default == inspect.Parameter.empty:
                    required_parameters.append(param_name)
            
            return ToolMetadata(
                name=self.name,
                description=self.description,
                parameters=parameters,
                required_parameters=required_parameters
            )
        except Exception as e:
            logger.error(f"Error extracting metadata for {self.name}: {e}")
            return ToolMetadata(
                name=self.name,
                description=self.description,
                parameters={},
                required_parameters=[]
            )
    
    def _get_type_string(self, annotation) -> str:
        """
        Convert type annotation to string representation
        """
        if annotation == inspect.Parameter.empty:
            return 'any'
        
        # Handle Optional types (Union[X, None])
        if hasattr(annotation, '__origin__') and annotation.__origin__ is Union:
            args = annotation.__args__
            if len(args) == 2 and type(None) in args:
                # Optional[X] case
                non_none_type = args[0] if args[1] is type(None) else args[1]
                return self._get_simple_type_string(non_none_type)
            return 'union'
        
        # Handle Dict types
        if hasattr(annotation, '__origin__') and annotation.__origin__ is dict:
            return 'object'
        
        # Handle List types
        if hasattr(annotation, '__origin__') and annotation.__origin__ is list:
            return 'array'
        
        return self._get_simple_type_string(annotation)
    
    def _get_simple_type_string(self, annotation) -> str:
        """
        Convert simple type to string
        """
        if hasattr(annotation, '__name__'):
            return annotation.__name__.lower()
        elif annotation is str:
            return 'string'
        elif annotation is int:
            return 'integer'
        elif annotation is float:
            return 'number'
        elif annotation is bool:
            return 'boolean'
        else:
            return 'any'
    
    def validate_parameters(self, **kwargs) -> bool:
        """
        Validate input parameters against required parameters
        """
        for param in self.metadata.required_parameters:
            if param not in kwargs:
                raise ValueError(f"Missing required parameter: {param}")
        return True
    
    async def safe_execute(self, **kwargs) -> ToolOutput:
        """
        Safely execute tool with error handling
        """
        try:
            # Validate parameters
            self.validate_parameters(**kwargs)
            
            # Execute tool
            result = await self.execute(**kwargs)
            
            if not isinstance(result, ToolOutput):
                logger.warning(f"Tool {self.name} returned invalid output type")
                return ToolOutput(
                    success=False,
                    error="Tool returned invalid output format"
                )
            
            return result
            
        except ValueError as e:
            logger.warning(f"Validation error in {self.name}: {e}")
            return ToolOutput(
                success=False,
                error=f"Validation error: {str(e)}"
            )
        except Exception as e:
            logger.error(f"Unexpected error in {self.name}: {e}")
            return ToolOutput(
                success=False,
                error=f"Tool execution failed: {str(e)}"
            )


class ToolRegistry:
    """
    Registry for managing tools
    """
    
    def __init__(self):
        self._tools: Dict[str, BaseTool] = {}
        self._categories: Dict[str, List[str]] = {}
    
    def register(self, tool: BaseTool) -> None:
        """
        Register a tool in the registry
        
        Args:
            tool: Tool instance to register
        """
        if not isinstance(tool, BaseTool):
            raise ValueError("Tool must inherit from BaseTool")
        
        if tool.name in self._tools:
            logger.warning(f"Tool {tool.name} already registered, overwriting")
        
        self._tools[tool.name] = tool
        
        # Update category mapping
        category = tool.metadata.category
        if category not in self._categories:
            self._categories[category] = []
        if tool.name not in self._categories[category]:
            self._categories[category].append(tool.name)
        
        logger.info(f"Registered tool: {tool.name}")
    
    def get_tool(self, name: str) -> Optional[BaseTool]:
        """
        Get tool by name
        
        Args:
            name: Tool name
            
        Returns:
            Tool instance or None if not found
        """
        return self._tools.get(name)
    
    def get_all_tools(self) -> Dict[str, BaseTool]:
        """
        Get all registered tools
        
        Returns:
            Dictionary of all tools
        """
        return self._tools.copy()
    
    def get_tools_by_category(self, category: str) -> List[BaseTool]:
        """
        Get tools by category
        
        Args:
            category: Tool category
            
        Returns:
            List of tools in category
        """
        tool_names = self._categories.get(category, [])
        return [self._tools[name] for name in tool_names if name in self._tools]
    
    def get_tool_metadata(self, name: str) -> Optional[ToolMetadata]:
        """
        Get tool metadata
        
        Args:
            name: Tool name
            
        Returns:
            Tool metadata or None if not found
        """
        tool = self._tools.get(name)
        return tool.metadata if tool else None
    
    def get_all_metadata(self) -> Dict[str, ToolMetadata]:
        """
        Get metadata for all tools
        
        Returns:
            Dictionary of tool metadata
        """
        return {name: tool.metadata for name, tool in self._tools.items()}
    
    def list_tools(self) -> List[str]:
        """
        List all registered tool names
        
        Returns:
            List of tool names
        """
        return list(self._tools.keys())
    
    def list_categories(self) -> List[str]:
        """
        List all tool categories
        
        Returns:
            List of categories
        """
        return list(self._categories.keys())
    
    def unregister(self, name: str) -> bool:
        """
        Unregister a tool
        
        Args:
            name: Tool name
            
        Returns:
            True if tool was removed, False if not found
        """
        if name in self._tools:
            tool = self._tools[name]
            category = tool.metadata.category
            
            # Remove from tools
            del self._tools[name]
            
            # Remove from category
            if category in self._categories and name in self._categories[category]:
                self._categories[category].remove(name)
                
                # Remove empty category
                if not self._categories[category]:
                    del self._categories[category]
            
            logger.info(f"Unregistered tool: {name}")
            return True
        
        return False
    
    def clear(self) -> None:
        """
        Clear all registered tools
        """
        self._tools.clear()
        self._categories.clear()
        logger.info("Cleared all tools from registry")


# Global tool registry instance
tool_registry = ToolRegistry()


def register_tool(tool_class: type) -> Callable:
    """
    Decorator for registering tools
    
    Args:
        tool_class: Tool class to register
        
    Returns:
        Decorator function
    """
    def decorator(cls):
        if not issubclass(cls, BaseTool):
            raise ValueError(f"{cls.__name__} must inherit from BaseTool")
        
        tool_instance = cls()
        tool_registry.register(tool_instance)
        return cls
    
    return decorator


async def execute_tool(name: str, **kwargs) -> ToolOutput:
    """
    Execute a tool by name
    
    Args:
        name: Tool name
        **kwargs: Tool parameters
        
    Returns:
        Tool execution result
    """
    tool = tool_registry.get_tool(name)
    if not tool:
        return ToolOutput(
            success=False,
            error=f"Tool '{name}' not found"
        )
    
    return await tool.safe_execute(**kwargs)
