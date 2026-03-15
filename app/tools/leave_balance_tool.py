"""
Leave balance tool for HR assistant
"""

from typing import Optional, Dict, Any
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, and_
from datetime import datetime

from app.tools.base_tool import BaseTool, ToolOutput, register_tool
from app.models import LeaveBalance, Employee, get_async_session
from app.configs.settings import settings


@register_tool
class LeaveBalanceTool(BaseTool):
    """
    Tool for checking employee leave balance
    """
    
    async def execute(self, employee_id: str, 
                     leave_type: Optional[str] = None,
                     year: Optional[int] = None) -> ToolOutput:
        """
        Get leave balance for an employee
        
        Args:
            employee_id: Employee ID to check balance for
            leave_type: Specific leave type to check (annual, sick, personal, maternity)
            year: Year to check balance for (defaults to current year)
            
        Returns:
            ToolOutput with leave balance data or error
        """
        try:
            # Validate employee exists
            async with get_async_session() as session:
                emp_stmt = select(Employee).where(Employee.employee_id == employee_id)
                emp_result = await session.execute(emp_stmt)
                employee = emp_result.scalar_one_or_none()
                
                if not employee:
                    return ToolOutput(
                        success=False,
                        error=f"Employee with ID '{employee_id}' not found"
                    )
                
                # Set default year
                if not year:
                    year = datetime.now().year
                
                # Build query for leave balances
                conditions = [
                    LeaveBalance.employee_id == employee_id,
                    LeaveBalance.year == year
                ]
                
                if leave_type:
                    conditions.append(LeaveBalance.leave_type == leave_type)
                
                stmt = select(LeaveBalance).where(and_(*conditions))
                result = await session.execute(stmt)
                leave_balances = result.scalars().all()
                
                if not leave_balances:
                    # Create default leave balances if none exist
                    leave_balances = await self._create_default_balances(
                        session, employee_id, year
                    )
                
                # Format leave balance data
                if leave_type:
                    # Single leave type
                    balance = leave_balances[0]
                    calculated_balance = balance.total_days - balance.used_days
                    balance_data = {
                        "employee_id": employee_id,
                        "employee_name": f"{employee.first_name} {employee.last_name}",
                        "leave_type": balance.leave_type,
                        "total_days": balance.total_days,
                        "used_days": balance.used_days,
                        "balance_days": calculated_balance,
                        "year": balance.year,
                        "usage_percentage": round((balance.used_days / balance.total_days * 100), 1) if balance.total_days > 0 else 0
                    }
                else:
                    # All leave types
                    balance_data = {
                        "employee_id": employee_id,
                        "employee_name": f"{employee.first_name} {employee.last_name}",
                        "year": year,
                        "leave_balances": []
                    }
                    
                    total_allocated = 0
                    total_used = 0
                    total_balance = 0
                    
                    for balance in leave_balances:
                        calculated_balance = balance.total_days - balance.used_days
                        leave_info = {
                            "leave_type": balance.leave_type,
                            "total_days": balance.total_days,
                            "used_days": balance.used_days,
                            "balance_days": calculated_balance,
                            "usage_percentage": round((balance.used_days / balance.total_days * 100), 1) if balance.total_days > 0 else 0
                        }
                        balance_data["leave_balances"].append(leave_info)
                        
                        total_allocated += balance.total_days
                        total_used += balance.used_days
                        total_balance += calculated_balance
                    
                    balance_data["summary"] = {
                        "total_allocated": total_allocated,
                        "total_used": total_used,
                        "total_balance": total_balance,
                        "overall_usage_percentage": round((total_used / total_allocated * 100), 1) if total_allocated > 0 else 0
                    }
                
                return ToolOutput(
                    success=True,
                    data=balance_data
                )
                
        except Exception as e:
            return ToolOutput(
                success=False,
                error=f"Database error: {str(e)}"
            )
    
    async def _create_default_balances(self, session: AsyncSession, 
                                    employee_id: str, 
                                    year: int) -> list:
        """
        Create default leave balances for an employee
        
        Args:
            session: Database session
            employee_id: Employee ID
            year: Year for balances
            
        Returns:
            List of created leave balances
        """
        default_balances = [
            {"leave_type": "annual", "total_days": 21, "used_days": 0},
            {"leave_type": "sick", "total_days": 10, "used_days": 0},
            {"leave_type": "personal", "total_days": 5, "used_days": 0},
            {"leave_type": "maternity", "total_days": 90, "used_days": 0}
        ]
        
        created_balances = []
        
        for balance_data in default_balances:
            balance = LeaveBalance(
                employee_id=employee_id,
                leave_type=balance_data["leave_type"],
                total_days=balance_data["total_days"],
                used_days=balance_data["used_days"],
                year=year
            )
            
            session.add(balance)
            created_balances.append(balance)
        
        await session.commit()
        
        # Refresh to get IDs
        for balance in created_balances:
            await session.refresh(balance)
        
        return created_balances
