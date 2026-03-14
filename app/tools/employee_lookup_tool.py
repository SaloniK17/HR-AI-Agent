"""
Employee lookup tool for HR assistant
"""

from typing import Optional, Dict, Any
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, and_
from datetime import datetime

from app.tools.base_tool import BaseTool, ToolOutput, register_tool
from app.models import Employee, get_async_session
from app.configs.settings import settings


@register_tool
class EmployeeLookupTool(BaseTool):
    """
    Tool for looking up employee information by employee ID, email, or name
    """
    
    async def execute(self, employee_id: Optional[str] = None, 
                     email: Optional[str] = None, 
                     name: Optional[str] = None) -> ToolOutput:
        """
        Look up employee information
        
        Args:
            employee_id: Employee ID to search for
            email: Email address to search for
            name: Name to search for (partial match)
            
        Returns:
            ToolOutput with employee data or error
        """
        try:
            async with get_async_session() as session:
                if employee_id:
                    # Search by employee ID
                    stmt = select(Employee).where(Employee.employee_id == employee_id)
                elif email:
                    # Search by email
                    stmt = select(Employee).where(Employee.email == email.lower())
                elif name:
                    # Search by name (partial match)
                    stmt = select(Employee).where(
                        and_(
                            Employee.status == "active",
                            (Employee.first_name.ilike(f"%{name}%") | 
                             Employee.last_name.ilike(f"%{name}%"))
                        )
                    )
                else:
                    return ToolOutput(
                        success=False,
                        error="At least one search parameter (employee_id, email, or name) is required"
                    )
                
                result = await session.execute(stmt)
                employees = result.scalars().all()
                
                if not employees:
                    return ToolOutput(
                        success=False,
                        error="No employee found matching the search criteria"
                    )
                
                # Format employee data
                if employee_id or email:
                    # Single employee result
                    employee = employees[0]
                    employee_data = {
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
                else:
                    # Multiple employees for name search
                    employee_data = []
                    for employee in employees:
                        employee_data.append({
                            "employee_id": employee.employee_id,
                            "full_name": f"{employee.first_name} {employee.last_name}",
                            "email": employee.email,
                            "department": employee.department,
                            "position": employee.position,
                            "status": employee.status
                        })
                
                return ToolOutput(
                    success=True,
                    data={
                        "employees": employee_data,
                        "count": len(employees) if isinstance(employee_data, list) else 1
                    }
                )
                
        except Exception as e:
            return ToolOutput(
                success=False,
                error=f"Database error: {str(e)}"
            )
    
    def _calculate_years_of_service(self, hire_date) -> float:
        """Calculate years of service from hire date"""
        if not hire_date:
            return 0.0
        
        today = datetime.now().date()
        years = (today - hire_date).days / 365.25
        return round(years, 1)
