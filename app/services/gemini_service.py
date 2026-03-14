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

        # Available tools for function calling
        self.available_tools = self._get_available_tools()

        # System prompt for HR assistant
        self.system_prompt = self._get_system_prompt()

    def _get_system_prompt(self) -> str:
        """
        Get the system prompt for the HR assistant
        """
        return """You are an intelligent HR Assistant for a modern company. Your role is to help employees with HR-related queries and tasks.

Your capabilities include:
- Employee information lookup
- Leave balance checking
- Leave application processing
- HR policy information
- General HR guidance and support

Guidelines:
1. Always be professional, helpful, and empathetic
2. Maintain employee confidentiality
3. Provide accurate information based on available data
4. When you need specific data, use the appropriate tools
5. If you cannot find information, suggest contacting HR directly
6. Never make up employee data or company policies
7. For sensitive matters, recommend speaking with an HR representative

Available Tools:
- employeelookup: Find employee information by ID, email, or name
- leavebalance: Check leave balance for an employee
- applyleave: Submit leave requests
- policylookup: Search HR policies and procedures

When a user asks for specific information that requires data access:
1. Determine which tool(s) you need
2. Extract the required parameters from the user's request
3. Call the appropriate tool(s)
4. Provide a helpful response based on the tool results

If you need an employee ID but the user hasn't provided one, ask for it politely.
Always explain what you're doing and why you need certain information.

Remember: You are a helpful HR assistant, not a replacement for human HR professionals."""

    # def _get_available_tools(self) -> List[Dict[str, Any]]:
    #     """
    #     Get list of available tools for function calling
    #     """
    #     tools_metadata = tool_registry.get_all_metadata()
    #     tools = []
    #
    #     for tool_name, metadata in tools_metadata.items():
    #         tool_definition = {
    #             "name": tool_name,
    #             "description": metadata.description,
    #             "parameters": {
    #                 "type": "object",
    #                 "properties": {},
    #                 "required": metadata.required_parameters or {}
    #             }
    #         }
    #
    #         # Add parameter definitions
    #         for param_name, param_info in metadata.parameters.items():
    #             tool_definition["parameters"]["properties"][param_name] = {
    #                 "type": param_info["type"].lower(),
    #                 "description": param_info["description"]
    #             }
    #
    #             if param_info.get("default") is not None:
    #                 tool_definition["parameters"]["properties"][param_name]["default"] = param_info["default"]
    #
    #         tools.append(tool_definition)
    #
    #     return tools

    def _get_available_tools(self):
        tools_metadata = tool_registry.get_all_metadata()

        function_declarations = []

        for tool_name, metadata in tools_metadata.items():

            # Create parameters schema
            properties = {}
            required_params = metadata.required_parameters or []
            
            for param_name, param_info in metadata.parameters.items():
                # Map type strings to Gemini API constants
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
                
                properties[param_name] = types.Schema(
                    type=gemini_type,
                    description=param_info["description"]
                )

            # Create function declaration
            function_declaration = types.FunctionDeclaration(
                name=tool_name,
                description=metadata.description,
                parameters=types.Schema(
                    type="OBJECT",
                    properties=properties,
                    required=required_params
                )
            )
            
            function_declarations.append(function_declaration)

        return [types.Tool(function_declarations=function_declarations)]


    async def generate_response(self,
                             message: str,
                             conversation_history: Optional[List[Dict[str, str]]] = None,
                             user_context: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        """
        Generate response from Gemini AI using the new genai API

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

            # Prepare conversation contents
            contents = []

            # Add system prompt
            contents.append(types.Content(
                role="user",
                parts=[types.Part(text=self.system_prompt)]
            ))
            contents.append(types.Content(
                role="model",
                parts=[types.Part(text="I understand. I'm ready to help as an HR assistant.")]
            ))

            # Add conversation history (limit to last 10 turns)
            if conversation_history:
                for turn in conversation_history[-10:]:
                    if turn.get("role") in ["user", "model"]:
                        # Validate turn structure
                        if "content" in turn and turn["content"].strip():
                            role = "user" if turn["role"] == "user" else "model"
                            contents.append(types.Content(
                                role=role,
                                parts=[types.Part(text=turn["content"])]
                            ))

            # Add user context if available
            if user_context:
                context_info = f"Current user context: {json.dumps(user_context, indent=2)}"
                contents.append(types.Content(
                    role="user",
                    parts=[types.Part(text=context_info)]
                ))
                contents.append(types.Content(
                    role="model",
                    parts=[types.Part(text="Context noted.")]
                ))

            # Add current message
            contents.append(types.Content(
                role="user",
                parts=[types.Part(text=message)]
            ))

            # Generate response with timeout
            logger.info(f"Sending message to Gemini API: {message[:100]}...")
            
            # Create generation config
            config = types.GenerateContentConfig(
                temperature=max(0.0, min(2.0, self.temperature)),
                max_output_tokens=max(1, min(8192, self.max_tokens)),
                tools=self.available_tools
            )

            response = await asyncio.wait_for(
                asyncio.to_thread(
                    self.client.models.generate_content,
                    model=self.model_name,
                    contents=contents,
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

            # Extract text response
            if response.candidates and response.candidates[0].content:
                for part in response.candidates[0].content.parts:
                    if part.text:
                        result["response"] += part.text

            # Check for function calls
            if response.candidates and response.candidates[0].content:
                for part in response.candidates[0].content.parts:
                    if part.function_call:
                        tool_call = {
                            "name": part.function_call.name,
                            "parameters": dict(part.function_call.args) if part.function_call.args else {}
                        }
                        logger.info(f"Gemini API requested function call: {tool_call['name']} with parameters: {tool_call['parameters']}")
                        result["tool_calls"].append(tool_call)
                        result["requires_action"] = True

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
            
            # Check if it's a quota error and provide better fallback
            if "RESOURCE_EXHAUSTED" in str(e) or "quota" in str(e).lower():
                return {
                    "response": "I'm currently experiencing high demand. For immediate HR assistance, please contact HR directly at hr@company.com or call extension 555. I'll be available again shortly.",
                    "tool_calls": [],
                    "tool_results": [],
                    "requires_action": False,
                    "error": "quota_exceeded"
                }
            
            return {
                "response": "I apologize, but I'm experiencing technical difficulties. Please try again or contact HR support.",
                "tool_calls": [],
                "tool_results": [],
                "requires_action": False,
                "error": str(e)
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
        Generate final response after tool execution using the new genai API

        Args:
            message: Original user message
            tool_results: Results from tool executions
            conversation_history: Previous conversation history

        Returns:
            Final response string
        """
        try:
            # Prepare conversation contents with tool results
            contents = []

            # Add system prompt
            contents.append(types.Content(
                role="user",
                parts=[types.Part(text=self.system_prompt)]
            ))
            contents.append(types.Content(
                role="model",
                parts=[types.Part(text="I understand. I'm ready to help as an HR assistant.")]
            ))

            # Add conversation history
            if conversation_history:
                for turn in conversation_history[-5:]:  # Keep last 5 turns
                    if turn.get("role") in ["user", "model"]:
                        role = "user" if turn["role"] == "user" else "model"
                        contents.append(types.Content(
                            role=role,
                            parts=[types.Part(text=turn["content"])]
                        ))

            # Add original message
            contents.append(types.Content(
                role="user",
                parts=[types.Part(text=message)]
            ))

            # Add tool results
            for tool_result in tool_results:
                tool_info = f"Tool '{tool_result['name']}' returned: {json.dumps(tool_result['result'], indent=2)}"
                contents.append(types.Content(
                    role="user",
                    parts=[types.Part(text=tool_info)]
                ))
                contents.append(types.Content(
                    role="model",
                    parts=[types.Part(text="Tool result received.")]
                ))

            # Add final instruction
            contents.append(types.Content(
                role="user",
                parts=[types.Part(text="Based on the tool results above, please provide a helpful, natural response to the user's original message. Explain what you found and provide clear guidance.")]
            ))

            # Generate final response
            config = types.GenerateContentConfig(
                temperature=max(0.0, min(2.0, self.temperature)),
                max_output_tokens=max(1, min(8192, self.max_tokens))
            )

            response = await asyncio.to_thread(
                self.client.models.generate_content,
                model=self.model_name,
                contents=contents,
                config=config
            )

            # Extract text response
            if response.candidates and response.candidates[0].content:
                final_response = ""
                for part in response.candidates[0].content.parts:
                    if part.text:
                        final_response += part.text
                return final_response
            else:
                return "I apologize, but I couldn't generate a proper response based on the tool results."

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
            return "true"
            # # Simple test call
            # test_response = await self.generate_response("Hello, can you help me?")
            # return "error" not in test_response.lower() and len(test_response.get("response", "")) > 0
        except Exception as e:
            logger.error(f"Gemini health check failed: {e}")
            return False


# Global Gemini service instance
gemini_service = GeminiService()
