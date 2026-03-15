"""
Google Gemini AI service integration
"""

import json
import logging
import asyncio
from typing import Dict, List, Optional, Any, Union
from google import genai
from google.genai import types
import re
from pydantic import BaseModel, Field, validator

from app.configs.settings import settings
from app.tools import tool_registry

logger = logging.getLogger(__name__)


class GeminiRequest(BaseModel):
    """Request model for Gemini service"""
    message: str = Field(..., min_length=1, max_length=2000, description="User message")
    conversation_history: Optional[List[Dict[str, str]]] = Field(default=None, description="Conversation history")
    user_context: Optional[Dict[str, Any]] = Field(default=None, description="User context")

    @validator('message')
    def validate_message(cls, v):
        if not v or not v.strip():
            raise ValueError('Message cannot be empty')
        # Basic sanitization
        v = re.sub(r'<[^>]+>', '', v)  # Remove HTML tags
        if len(v.strip()) > 2000:
            raise ValueError('Message too long (max 2000 characters)')
        return v.strip()


class GeminiService:
    """
    Service for interacting with Google Gemini AI
    """

    def __init__(self):
        # Validate required settings
        if not settings.gemini_api_key:
            raise ValueError("GEMINI_API_KEY is required")

        self.api_key = settings.gemini_api_key
        self.model_name = settings.gemini_model
        self.temperature = settings.gemini_temperature
        self.max_tokens = settings.gemini_max_tokens

        # Configure Gemini API with new client
        self.client = genai.Client(api_key=self.api_key)

        # System prompt for HR assistant
        self.system_prompt = self._get_system_prompt()
        
        # Available tools for function calling
        self.available_tools = self._get_available_tools()

    def _get_system_prompt(self) -> str:
        """
        Get the system prompt for the HR assistant
        """
        return """You are an HR Assistant. Help employees with:
- Employee information lookup
- Leave balance checking
- Leave application processing  
- HR policy information
- General HR guidance

Guidelines:
1. Be professional and helpful
2. Maintain confidentiality
3. Use tools when specific data is needed
4. Don't make up employee data or policies
5. For sensitive matters, recommend contacting HR

Available Tools:
- employeelookup: Find employee info
- leavebalance: Check leave balance
- applyleave: Submit leave requests
- policylookup: Search HR policies

Always ask for employee ID if needed for specific data."""

    def _get_available_tools(self):
        """
        Get list of available tools for function calling using google-genai format
        """
        tools_metadata = tool_registry.get_all_metadata()
        
        # Convert to function declarations
        function_declarations = []
        
        for tool_name, metadata in tools_metadata.items():
            # Create parameter schema
            properties = {}
            required_params = metadata.required_parameters or []
            
            for param_name, param_info in metadata.parameters.items():
                # Simple type mapping using correct enum values
                type_mapping = {
                    'str': 'STRING',
                    'string': 'STRING',
                    'int': 'INTEGER',
                    'integer': 'INTEGER',
                    'float': 'NUMBER',
                    'number': 'NUMBER',
                    'bool': 'BOOLEAN',
                    'boolean': 'BOOLEAN',
                    'array': 'ARRAY',
                    'object': 'OBJECT',
                    'any': 'STRING'  # Default to STRING for any type
                }
                gemini_type = type_mapping.get(param_info["type"].lower(), 'STRING')
                
                properties[param_name] = {
                    "type": gemini_type,
                    "description": param_info["description"]
                }

            # Create function declaration
            function_declaration = {
                "name": tool_name,
                "description": metadata.description,
                "parameters": {
                    "type": "OBJECT",
                    "properties": properties,
                    "required": required_params
                }
            }
            
            function_declarations.append(function_declaration)

        # Create tools using types.Tool
        tools = types.Tool(function_declarations=function_declarations)
        return [tools]

    async def generate_response(self,
                             message: str,
                             conversation_history: Optional[List[Dict[str, str]]] = None,
                             user_context: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        """
        Generate response from Gemini AI using google-genai with function calling

        Args:
            message: User message
            conversation_history: Previous conversation history
            user_context: User context information (employee_id, etc.)

        Returns:
            Dictionary containing response and tool calls if any
        """
        try:
            # Validate inputs
            if not message or not message.strip():
                raise ValueError("Message is required")

            logger.info(f"Sending message to Gemini API: {message[:100]}...")
            
            # Prepare the conversation with system prompt
            full_prompt = f"{self.system_prompt}\n\n"
            
            # Add user context if available
            if user_context:
                full_prompt += f"User Context: {json.dumps(user_context, indent=2)}\n\n"
            
            # Add conversation history if available
            if conversation_history:
                full_prompt += "Recent conversation:\n"
                for turn in conversation_history[-5:]:  # Keep last 5 turns
                    if turn.get("role") in ["user", "model"]:
                        role = turn["role"].upper()
                        full_prompt += f"{role}: {turn['content']}\n"
                full_prompt += "\n"
            
            # Add current message
            full_prompt += f"USER: {message}\n\nASSISTANT:"

            # Create config with tools
            config = types.GenerateContentConfig(
                tools=self.available_tools,
                temperature=max(0.0, min(2.0, self.temperature)),
                max_output_tokens=max(1, min(8192, self.max_tokens))
            )

            # Generate response
            response = await asyncio.wait_for(
                asyncio.to_thread(
                    self.client.models.generate_content,
                    model=self.model_name,
                    contents=full_prompt,
                    config=config
                ),
                timeout=settings.request_timeout
            )
            
            logger.info("Received response from Gemini API")
            logger.debug(f"Raw Gemini response: {response}")

            # Process response
            result = {
                "response": "",
                "tool_calls": [],
                "tool_results": [],
                "requires_action": False
            }

            # Extract text response or handle function calls
            if hasattr(response, 'candidates') and response.candidates:
                candidate = response.candidates[0]
                if hasattr(candidate, 'content') and candidate.content:
                    # Check if there are any function calls in the content parts
                    function_calls_found = False
                    for part in candidate.content.parts:
                        if hasattr(part, 'function_call') and part.function_call:
                            tool_call = {
                                "name": part.function_call.name,
                                "parameters": dict(part.function_call.args) if part.function_call.args else {}
                            }
                            logger.info(f"Gemini API requested function call: {tool_call['name']} with parameters: {tool_call['parameters']}")
                            result["tool_calls"].append(tool_call)
                            result["requires_action"] = True
                            function_calls_found = True
                    
                    # If no function calls, try to get text response
                    if not function_calls_found:
                        # Try to get text from the response
                        if hasattr(response, 'text') and response.text:
                            result["response"] = response.text.strip()
                        elif hasattr(candidate, 'content') and hasattr(candidate.content, 'parts'):
                            # Extract text from parts
                            text_parts = []
                            for part in candidate.content.parts:
                                if hasattr(part, 'text') and part.text:
                                    text_parts.append(part.text)
                            if text_parts:
                                result["response"] = "".join(text_parts).strip()
            else:
                # Fallback: try to get text directly
                if hasattr(response, 'text') and response.text:
                    result["response"] = response.text.strip()

            logger.info(f"Found {len(result['tool_calls'])} function calls in Gemini response")
            return result

        except asyncio.TimeoutError:
            logger.error("Gemini API timeout")
            return {
                "response": "I apologize, but the request timed out. Please try again.",
                "tool_calls": [],
                "tool_results": [],
                "requires_action": False,
                "error": "timeout"
            }
        except ValueError as e:
            logger.error(f"Validation error in Gemini response: {e}")
            return {
                "response": f"Invalid input: {str(e)}",
                "tool_calls": [],
                "tool_results": [],
                "requires_action": False,
                "error": "validation_error"
            }
        except Exception as e:
            logger.error(f"Error generating Gemini response: {e}")
            logger.error(f"Full error details: {type(e).__name__}: {str(e)}")
            logger.error(f"Error args: {e.args}")
            
            # Check specific error types and provide appropriate responses
            error_str = str(e).lower()
            logger.debug(f"Error string for analysis: {error_str}")
            
            if "resource_exhausted" in error_str or "quota" in error_str:
                logger.warning("Detected quota/resource exhausted error")
                return {
                    "response": "I'm currently experiencing high demand. For immediate HR assistance, please contact HR directly at hr@company.com or call extension 555. I'll be available again shortly.",
                    "tool_calls": [],
                    "tool_results": [],
                    "requires_action": False,
                    "error": "quota_exceeded"
                }
            elif "permission_denied" in error_str or "forbidden" in error_str or "api_key" in error_str:
                logger.warning("Detected authentication error")
                return {
                    "response": "I'm having authentication issues. Please try again later or contact HR support for assistance.",
                    "tool_calls": [],
                    "tool_results": [],
                    "requires_action": False,
                    "error": "authentication_error"
                }
            elif "not_found" in error_str or "model" in error_str:
                logger.warning("Detected model not found error")
                return {
                    "response": "I'm having configuration issues. Please try again later or contact HR support.",
                    "tool_calls": [],
                    "tool_results": [],
                    "requires_action": False,
                    "error": "model_not_found"
                }
            elif "timeout" in error_str or "deadline" in error_str:
                logger.warning("Detected timeout error")
                return {
                    "response": "The request took too long to process. Please try again with a shorter message.",
                    "tool_calls": [],
                    "tool_results": [],
                    "requires_action": False,
                    "error": "timeout"
                }
            elif "invalid_argument" in error_str or "validation" in error_str:
                logger.warning("Detected validation error")
                return {
                    "response": "I received an invalid request. Please rephrase your question and try again.",
                    "tool_calls": [],
                    "tool_results": [],
                    "requires_action": False,
                    "error": "invalid_request"
                }
            else:
                logger.error(f"Unhandled error type: {type(e).__name__}, message: {str(e)}")
                return {
                    "response": f"I encountered a technical error: {str(e)}. Please try again or contact HR support.",
                    "tool_calls": [],
                    "tool_results": [],
                    "requires_action": False,
                    "error": "technical_error"
                }

    async def execute_tool_calls(self, tool_calls: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """
        Execute tool calls and return results

        Args:
            tool_calls: List of tool calls to execute

        Returns:
            List of tool execution results
        """
        results = []

        for tool_call in tool_calls:
            tool_name = tool_call["name"]
            parameters = tool_call["parameters"]

            try:
                # Execute tool
                from app.tools import execute_tool
                tool_result = await execute_tool(tool_name, **parameters)

                result = {
                    "name": tool_name,
                    "parameters": parameters,
                    "result": tool_result.dict(),
                    "success": tool_result.success
                }
                results.append(result)

            except Exception as e:
                logger.error(f"Error executing tool {tool_name}: {e}")
                result = {
                    "name": tool_name,
                    "parameters": parameters,
                    "result": {
                        "success": False,
                        "error": f"Tool execution failed: {str(e)}"
                    },
                    "success": False
                }
                results.append(result)

        return results

    async def generate_final_response(self,
                                    message: str,
                                    tool_results: List[Dict[str, Any]],
                                    conversation_history: Optional[List[Dict[str, str]]] = None) -> str:
        """
        Generate final response after tool execution using simple text format

        Args:
            message: Original user message
            tool_results: Results from tool executions
            conversation_history: Previous conversation history

        Returns:
            Final response string
        """
        try:
            # Build prompt with tool results
            full_prompt = f"{self.system_prompt}\n\n"
            
            # Add conversation history if available
            if conversation_history:
                full_prompt += "Recent conversation:\n"
                for turn in conversation_history[-5:]:  # Keep last 5 turns
                    if turn.get("role") in ["user", "model"]:
                        role = turn["role"].upper()
                        full_prompt += f"{role}: {turn['content']}\n"
                full_prompt += "\n"
            
            # Add tool results
            if tool_results:
                full_prompt += "Tool results:\n"
                for tool_result in tool_results:
                    if tool_result.get("success"):
                        tool_info = f"Tool '{tool_result['name']}' returned: {json.dumps(tool_result['result'], indent=2)}"
                        full_prompt += f"{tool_info}\n"
                    else:
                        full_prompt += f"Tool '{tool_result['name']}' failed: {tool_result.get('error', 'Unknown error')}\n"
                full_prompt += "\n"
            
            # Add final instruction
            full_prompt += f"Based on the tool results above, please provide a helpful, natural response to the user's original message: '{message}'. Explain what you found and provide clear guidance."

            # Generate response
            config = types.GenerateContentConfig(
                temperature=max(0.0, min(2.0, self.temperature)),
                max_output_tokens=max(1, min(8192, self.max_tokens))
            )

            response = await asyncio.wait_for(
                asyncio.to_thread(
                    self.client.models.generate_content,
                    model=self.model_name,
                    contents=full_prompt,
                    config=config
                ),
                timeout=settings.request_timeout
            )

            # Extract text response
            if hasattr(response, 'candidates') and response.candidates:
                candidate = response.candidates[0]
                if hasattr(candidate, 'content') and candidate.content:
                    # Try to get text from response
                    if hasattr(response, 'text') and response.text:
                        return response.text.strip()
                    elif hasattr(candidate, 'content') and hasattr(candidate.content, 'parts'):
                        # Extract text from parts
                        text_parts = []
                        for part in candidate.content.parts:
                            if hasattr(part, 'text') and part.text:
                                text_parts.append(part.text)
                        if text_parts:
                            return "".join(text_parts).strip()
            
            return "I apologize, but I couldn't generate a proper response based on tool results."

        except Exception as e:
            logger.error(f"Error generating final response: {e}")
            return "I apologize, but I encountered an error while processing your request. Please try again or contact HR support for assistance."

    async def health_check(self) -> bool:
        """
        Check if Gemini service is healthy

        Returns:
            True if service is healthy, False otherwise
        """
        try:
            # Simple test call with minimal tokens
            test_response = await self.generate_response("Hello")
            return test_response.get("error") is None and len(test_response.get("response", "")) > 0
        except Exception as e:
            logger.error(f"Gemini health check failed: {e}")
            return False


# Global Gemini service instance
gemini_service = GeminiService()
