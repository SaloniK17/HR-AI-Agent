"""
Employee service for managing employee-related operations
"""

import logging
from typing import Dict, List, Any, Optional
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, and_, or_, func
from datetime import datetime, date
from pydantic import BaseModel, Field, validator
import re

from app.models import Employee, LeaveBalance, LeaveRequest, get_async_session
from app.configs.settings import settings

logger = logging.getLogger(__name__)


class EmployeeSearchRequest(BaseModel):
    """Request model for employee search"""
    query: str = Field(..., min_length=1, max_length=100, description="Search query")
    department: Optional[str] = Field(None, max_length=100, description="Department filter")
    status: str = Field(default="active", description="Employee status filter")
    limit: int = Field(default=20, ge=1, le=100, description="Maximum results")
    
    @validator('query')
    def validate_query(cls, v):
        if not v or not v.strip():
            raise ValueError('Search query is required')
        # Basic sanitization
        v = re.sub(r'[<>"\']', '', v)  # Remove potentially harmful characters
        return v.strip()
    
    @validator('status')
    def validate_status(cls, v):
        allowed_statuses = ['active', 'inactive', 'terminated']
        if v not in allowed_statuses:
            raise ValueError(f'Status must be one of: {", ".join(allowed_statuses)}')
        return v


class EmployeeService:
    """
    Service for managing employee-related operations
    """
    
    async def get_employee_by_id(self, employee_id: str) -> Optional[Dict[str, Any]]:
        """
        Get employee by ID
        
        Args:
            employee_id: Employee ID
            
        Returns:
            Employee data or None if not found
        """
        try:
            # Validate input
            if not employee_id or not employee_id.strip():
                return None
            
            async with get_async_session() as session:
                stmt = select(Employee).where(Employee.employee_id == employee_id.strip())
                result = await session.execute(stmt)
                employee = result.scalar_one_or_none()
                
                if not employee:
                    return None
                
                return {
                    "employee_id": employee.employee_id,
                    "first_name": employee.first_name,
                    "last_name": employee.last_name,
                    "full_name": f"{employee.first_name} {employee.last_name}",
                    "email": employee.email,
                    "phone": employee.phone,
                    "department": employee.department,
                    "position": employee.position,
                    "manager_id": employee.manager_id,
                    "hire_date": employee.hire_date.isoformat() if employee.hire_date else None,
                    "salary": employee.salary,
                    "status": employee.status,
                    "years_of_service": self._calculate_years_of_service(employee.hire_date),
                    "created_at": employee.created_at.isoformat() if employee.created_at else None,
                    "updated_at": employee.updated_at.isoformat() if employee.updated_at else None
                }
                
        except Exception as e:
            logger.error(f"Error getting employee {employee_id}: {e}")
            return None
    
    async def get_employee_by_email(self, email: str) -> Optional[Dict[str, Any]]:
        """
        Get employee by email
        
        Args:
            email: Employee email
            
        Returns:
            Employee data or None if not found
        """
        try:
            # Validate input
            if not email or not email.strip():
                return None
            
            # Basic email validation
            email = email.strip().lower()
            if '@' not in email or '.' not in email:
                return None
            
            async with get_async_session() as session:
                stmt = select(Employee).where(Employee.email == email)
                result = await session.execute(stmt)
                employee = result.scalar_one_or_none()
                
                if not employee:
                    return None
                
                return {
                    "employee_id": employee.employee_id,
                    "first_name": employee.first_name,
                    "last_name": employee.last_name,
                    "full_name": f"{employee.first_name} {employee.last_name}",
                    "email": employee.email,
                    "phone": employee.phone,
                    "department": employee.department,
                    "position": employee.position,
                    "manager_id": employee.manager_id,
                    "hire_date": employee.hire_date.isoformat() if employee.hire_date else None,
                    "salary": employee.salary,
                    "status": employee.status,
                    "years_of_service": self._calculate_years_of_service(employee.hire_date)
                }
                
        except Exception as e:
            logger.error(f"Error getting employee by email {email}: {e}")
            return None
    
    async def search_employees(self, 
                              query: str,
                              department: Optional[str] = None,
                              status: str = "active",
                              limit: int = 20) -> List[Dict[str, Any]]:
        """
        Search employees by name, department, etc.
        
        Args:
            query: Search query
            department: Optional department filter
            status: Employee status filter
            limit: Maximum results to return
            
        Returns:
            List of matching employees
        """
        try:
            async with get_async_session() as session:
                conditions = []
                
                # Add status filter
                if status:
                    conditions.append(Employee.status == status)
                
                # Add department filter
                if department:
                    conditions.append(Employee.department == department)
                
                # Add search query
                if query:
                    search_term = f"%{query.lower()}%"
                    search_conditions = [
                        Employee.first_name.ilike(search_term),
                        Employee.last_name.ilike(search_term),
                        Employee.email.ilike(search_term),
                        Employee.employee_id.ilike(search_term)
                    ]
                    conditions.append(or_(*search_conditions))
                
                stmt = select(Employee).where(and_(*conditions)).limit(limit)
                result = await session.execute(stmt)
                employees = result.scalars().all()
                
                employee_list = []
                for employee in employees:
                    employee_list.append({
                        "employee_id": employee.employee_id,
                        "full_name": f"{employee.first_name} {employee.last_name}",
                        "email": employee.email,
                        "department": employee.department,
                        "position": employee.position,
                        "status": employee.status,
                        "years_of_service": self._calculate_years_of_service(employee.hire_date)
                    })
                
                return employee_list
                
        except Exception as e:
            logger.error(f"Error searching employees: {e}")
            return []
    
    async def get_employee_leave_summary(self, employee_id: str, 
                                      year: Optional[int] = None) -> Optional[Dict[str, Any]]:
        """
        Get comprehensive leave summary for an employee
        
        Args:
            employee_id: Employee ID
            year: Year for summary (defaults to current year)
            
        Returns:
            Leave summary or None if employee not found
        """
        try:
            # Get employee info
            employee = await self.get_employee_by_id(employee_id)
            if not employee:
                return None
            
            if not year:
                year = datetime.now().year
            
            async with get_async_session() as session:
                # Get leave balances
                balance_stmt = select(LeaveBalance).where(
                    and_(
                        LeaveBalance.employee_id == employee_id,
                        LeaveBalance.year == year
                    )
                )
                balance_result = await session.execute(balance_stmt)
                leave_balances = balance_result.scalars().all()
                
                # Get leave requests for the year
                request_stmt = select(LeaveRequest).where(
                    and_(
                        LeaveRequest.employee_id == employee_id,
                        func.year(LeaveRequest.start_date) == year
                    )
                ).order_by(LeaveRequest.start_date.desc())
                request_result = await session.execute(request_stmt)
                leave_requests = request_result.scalars().all()
                
                # Calculate summary statistics
                total_allocated = sum(balance.total_days for balance in leave_balances)
                total_used = sum(balance.used_days for balance in leave_balances)
                total_balance = sum(balance.balance_days for balance in leave_balances)
                
                # Categorize leave requests
                pending_requests = [r for r in leave_requests if r.status == "pending"]
                approved_requests = [r for r in leave_requests if r.status == "approved"]
                rejected_requests = [r for r in leave_requests if r.status == "rejected"]
                
                # Format leave balances
                balances_by_type = {}
                for balance in leave_balances:
                    balances_by_type[balance.leave_type] = {
                        "total_days": balance.total_days,
                        "used_days": balance.used_days,
                        "balance_days": balance.balance_days,
                        "usage_percentage": round((balance.used_days / balance.total_days * 100), 1) if balance.total_days > 0 else 0
                    }
                
                # Format recent requests
                recent_requests = []
                for request in leave_requests[:10]:  # Last 10 requests
                    recent_requests.append({
                        "id": request.id,
                        "leave_type": request.leave_type,
                        "start_date": request.start_date.isoformat() if request.start_date else None,
                        "end_date": request.end_date.isoformat() if request.end_date else None,
                        "total_days": request.total_days,
                        "status": request.status,
                        "reason": request.reason,
                        "created_at": request.created_at.isoformat() if request.created_at else None
                    })
                
                return {
                    "employee": employee,
                    "year": year,
                    "summary": {
                        "total_allocated": total_allocated,
                        "total_used": total_used,
                        "total_balance": total_balance,
                        "overall_usage_percentage": round((total_used / total_allocated * 100), 1) if total_allocated > 0 else 0
                    },
                    "balances_by_type": balances_by_type,
                    "requests_summary": {
                        "pending_count": len(pending_requests),
                        "approved_count": len(approved_requests),
                        "rejected_count": len(rejected_requests),
                        "total_requests": len(leave_requests)
                    },
                    "recent_requests": recent_requests
                }
                
        except Exception as e:
            logger.error(f"Error getting leave summary for {employee_id}: {e}")
            return None
    
    async def get_team_members(self, manager_id: str) -> List[Dict[str, Any]]:
        """
        Get team members for a manager
        
        Args:
            manager_id: Manager's employee ID
            
        Returns:
            List of team members
        """
        try:
            async with get_async_session() as session:
                stmt = select(Employee).where(
                    and_(
                        Employee.manager_id == manager_id,
                        Employee.status == "active"
                    )
                ).order_by(Employee.first_name, Employee.last_name)
                
                result = await session.execute(stmt)
                employees = result.scalars().all()
                
                team_members = []
                for employee in employees:
                    team_members.append({
                        "employee_id": employee.employee_id,
                        "full_name": f"{employee.first_name} {employee.last_name}",
                        "email": employee.email,
                        "department": employee.department,
                        "position": employee.position,
                        "hire_date": employee.hire_date.isoformat() if employee.hire_date else None,
                        "years_of_service": self._calculate_years_of_service(employee.hire_date)
                    })
                
                return team_members
                
        except Exception as e:
            logger.error(f"Error getting team members for manager {manager_id}: {e}")
            return []
    
    async def validate_employee_access(self, employee_id: str, 
                                    requesting_user_id: str) -> Dict[str, Any]:
        """
        Validate if a user can access another employee's information
        
        Args:
            employee_id: Target employee ID
            requesting_user_id: Requesting user's employee ID
            
        Returns:
            Access validation result
        """
        try:
            # Users can always access their own information
            if employee_id == requesting_user_id:
                return {"allowed": True, "reason": "self_access"}
            
            # Get requesting user info
            requester = await self.get_employee_by_id(requesting_user_id)
            if not requester:
                return {"allowed": False, "reason": "requester_not_found"}
            
            # Get target employee info
            target = await self.get_employee_by_id(employee_id)
            if not target:
                return {"allowed": False, "reason": "target_not_found"}
            
            # Check if requester is manager of target
            if target.get("manager_id") == requesting_user_id:
                return {"allowed": True, "reason": "manager_access"}
            
            # Check if requester and target are in the same department
            # and requester has a managerial position
            if (requester.get("department") == target.get("department") and 
                "manager" in requester.get("position", "").lower()):
                return {"allowed": True, "reason": "department_manager_access"}
            
            # Default: no access
            return {"allowed": False, "reason": "insufficient_privileges"}
            
        except Exception as e:
            logger.error(f"Error validating employee access: {e}")
            return {"allowed": False, "reason": "validation_error"}
    
    def _calculate_years_of_service(self, hire_date) -> float:
        """Calculate years of service from hire date"""
        if not hire_date:
            return 0.0
        
        today = datetime.now().date()
        years = (today - hire_date).days / 365.25
        return round(years, 1)
    
    async def health_check(self) -> Dict[str, Any]:
        """
        Perform health check on employee service
        
        Returns:
            Health check results
        """
        try:
            # Test database connection and basic query
            async with get_async_session() as session:
                stmt = select(func.count(Employee.id))
                result = await session.execute(stmt)
                employee_count = result.scalar()
            
            return {
                "healthy": True,
                "employee_count": employee_count,
                "timestamp": datetime.now().isoformat()
            }
            
        except Exception as e:
            logger.error(f"Employee service health check failed: {e}")
            return {
                "healthy": False,
                "error": str(e),
                "timestamp": datetime.now().isoformat()
            }


# Global employee service instance
employee_service = EmployeeService()
