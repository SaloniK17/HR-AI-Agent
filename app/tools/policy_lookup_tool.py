"""
HR policy lookup tool for HR assistant
"""

from typing import Optional, Dict, Any, List
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, and_, or_
from datetime import datetime

from app.tools.base_tool import BaseTool, ToolOutput, register_tool
from app.models import HRPolicy, get_async_session
from app.configs.settings import settings


@register_tool
class PolicyLookupTool(BaseTool):
    """
    Tool for looking up HR policies and procedures
    """
    
    async def execute(self, query: str, 
                     category: Optional[str] = None,
                     limit: int = 5) -> ToolOutput:
        """
        Search for HR policies based on query and optional category
        
        Args:
            query: Search query string
            category: Optional category filter (leave, benefits, payroll, attendance)
            limit: Maximum number of results to return
            
        Returns:
            ToolOutput with policy search results or error
        """
        try:
            if not query or len(query.strip()) < 2:
                return ToolOutput(
                    success=False,
                    error="Search query must be at least 2 characters long"
                )
            
            async with get_async_session() as session:
                # Build search conditions
                conditions = [
                    HRPolicy.is_active == True
                ]
                
                if category:
                    conditions.append(HRPolicy.category == category.lower())
                
                # Search in title, content, and keywords
                search_term = f"%{query.lower()}%"
                search_conditions = [
                    HRPolicy.title.ilike(search_term),
                    HRPolicy.content.ilike(search_term),
                    HRPolicy.keywords.ilike(search_term)
                ]
                
                conditions.append(or_(*search_conditions))
                
                # Execute search query
                stmt = select(HRPolicy).where(and_(*conditions)).limit(limit)
                result = await session.execute(stmt)
                policies = result.scalars().all()
                
                if not policies:
                    return ToolOutput(
                        success=False,
                        error=f"No policies found matching '{query}'" + 
                              (f" in category '{category}'" if category else "")
                    )
                
                # Format policy results
                policy_results = []
                for policy in policies:
                    # Extract relevant snippet from content
                    snippet = self._extract_snippet(policy.content, query)
                    
                    policy_data = {
                        "id": policy.id,
                        "category": policy.category,
                        "title": policy.title,
                        "content": policy.content,
                        "snippet": snippet,
                        "keywords": policy.keywords.split(",") if policy.keywords else [],
                        "created_at": policy.created_at.isoformat() if policy.created_at else None,
                        "updated_at": policy.updated_at.isoformat() if policy.updated_at else None
                    }
                    policy_results.append(policy_data)
                
                response_data = {
                    "query": query,
                    "category": category,
                    "policies": policy_results,
                    "count": len(policy_results),
                    "search_time": datetime.now().isoformat()
                }
                
                return ToolOutput(
                    success=True,
                    data=response_data
                )
                
        except Exception as e:
            return ToolOutput(
                success=False,
                error=f"Database error: {str(e)}"
            )
    
    async def get_policy_by_id(self, policy_id: int) -> ToolOutput:
        """
        Get specific policy by ID
        
        Args:
            policy_id: Policy ID
            
        Returns:
            ToolOutput with policy details or error
        """
        try:
            async with get_async_session() as session:
                stmt = select(HRPolicy).where(
                    and_(
                        HRPolicy.id == policy_id,
                        HRPolicy.is_active == True
                    )
                )
                result = await session.execute(stmt)
                policy = result.scalar_one_or_none()
                
                if not policy:
                    return ToolOutput(
                        success=False,
                        error=f"Policy with ID '{policy_id}' not found"
                    )
                
                policy_data = {
                    "id": policy.id,
                    "category": policy.category,
                    "title": policy.title,
                    "content": policy.content,
                    "keywords": policy.keywords.split(",") if policy.keywords else [],
                    "created_at": policy.created_at.isoformat() if policy.created_at else None,
                    "updated_at": policy.updated_at.isoformat() if policy.updated_at else None
                }
                
                return ToolOutput(
                    success=True,
                    data=policy_data
                )
                
        except Exception as e:
            return ToolOutput(
                success=False,
                error=f"Database error: {str(e)}"
            )
    
    async def get_policies_by_category(self, category: str, 
                                    limit: int = 10) -> ToolOutput:
        """
        Get all policies in a specific category
        
        Args:
            category: Policy category (leave, benefits, payroll, attendance)
            limit: Maximum number of results to return
            
        Returns:
            ToolOutput with category policies or error
        """
        try:
            async with get_async_session() as session:
                stmt = select(HRPolicy).where(
                    and_(
                        HRPolicy.category == category.lower(),
                        HRPolicy.is_active == True
                    )
                ).order_by(HRPolicy.title).limit(limit)
                
                result = await session.execute(stmt)
                policies = result.scalars().all()
                
                if not policies:
                    return ToolOutput(
                        success=False,
                        error=f"No policies found in category '{category}'"
                    )
                
                policy_results = []
                for policy in policies:
                    policy_data = {
                        "id": policy.id,
                        "title": policy.title,
                        "keywords": policy.keywords.split(",") if policy.keywords else [],
                        "created_at": policy.created_at.isoformat() if policy.created_at else None,
                        "updated_at": policy.updated_at.isoformat() if policy.updated_at else None
                    }
                    policy_results.append(policy_data)
                
                response_data = {
                    "category": category,
                    "policies": policy_results,
                    "count": len(policy_results)
                }
                
                return ToolOutput(
                    success=True,
                    data=response_data
                )
                
        except Exception as e:
            return ToolOutput(
                success=False,
                error=f"Database error: {str(e)}"
            )
    
    def _extract_snippet(self, content: str, query: str, 
                        max_length: int = 200) -> str:
        """
        Extract relevant snippet from content based on query
        
        Args:
            content: Full content text
            query: Search query
            max_length: Maximum snippet length
            
        Returns:
            Relevant text snippet
        """
        if not content or not query:
            return content[:max_length] + "..." if len(content) > max_length else content
        
        content_lower = content.lower()
        query_lower = query.lower()
        
        # Find first occurrence of query in content
        index = content_lower.find(query_lower)
        
        if index == -1:
            # Return first part of content if query not found
            return content[:max_length] + "..." if len(content) > max_length else content
        
        # Calculate snippet boundaries
        start = max(0, index - 50)
        end = min(len(content), index + len(query) + max_length - 100)
        
        snippet = content[start:end]
        
        # Add ellipsis if truncated
        if start > 0:
            snippet = "..." + snippet
        if end < len(content):
            snippet = snippet + "..."
        
        return snippet
