"""
Apply leave tool for HR assistant
"""

from typing import Optional, Dict, Any
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, and_, func
from datetime import datetime, date, timedelta

from app.tools.base_tool import BaseTool, ToolOutput, register_tool
from app.models import LeaveRequest, LeaveBalance, Employee, get_async_session
from app.configs.settings import settings


@register_tool
class ApplyLeaveTool(BaseTool):
    """
    Tool for applying for leave
    """
    
    async def execute(self, employee_id: str, 
                     leave_type: str,
                     start_date: str,
                     end_date: str,
                     reason: Optional[str] = None) -> ToolOutput:
        """
        Apply for leave
        
        Args:
            employee_id: Employee ID applying for leave
            leave_type: Type of leave (annual, sick, personal, maternity)
            start_date: Start date in YYYY-MM-DD format
            end_date: End date in YYYY-MM-DD format
            reason: Reason for leave (optional)
            
        Returns:
            ToolOutput with leave request result or error
        """
        try:
            # Parse and validate dates
            try:
                start_dt = datetime.strptime(start_date, "%Y-%m-%d").date()
                end_dt = datetime.strptime(end_date, "%Y-%m-%d").date()
            except ValueError:
                return ToolOutput(
                    success=False,
                    error="Invalid date format. Use YYYY-MM-DD format."
                )
            
            # Validate date logic
            if start_dt > end_dt:
                return ToolOutput(
                    success=False,
                    error="Start date cannot be after end date"
                )
            
            if start_dt < date.today():
                return ToolOutput(
                    success=False,
                    error="Cannot apply for leave in the past"
                )
            
            # Calculate total days
            total_days = (end_dt - start_dt).days + 1
            
            async with get_async_session() as session:
                # Validate employee exists
                emp_stmt = select(Employee).where(Employee.employee_id == employee_id)
                emp_result = await session.execute(emp_stmt)
                employee = emp_result.scalar_one_or_none()
                
                if not employee:
                    return ToolOutput(
                        success=False,
                        error=f"Employee with ID '{employee_id}' not found"
                    )
                
                # Check leave balance
                current_year = datetime.now().year
                balance_stmt = select(LeaveBalance).where(
                    and_(
                        LeaveBalance.employee_id == employee_id,
                        LeaveBalance.leave_type == leave_type,
                        LeaveBalance.year == current_year
                    )
                )
                balance_result = await session.execute(balance_stmt)
                leave_balance = balance_result.scalar_one_or_none()
                
                if not leave_balance:
                    return ToolOutput(
                        success=False,
                        error=f"No leave balance found for {leave_type} leave"
                    )
                
                if leave_balance.balance_days < total_days:
                    return ToolOutput(
                        success=False,
                        error=f"Insufficient leave balance. Available: {leave_balance.balance_days} days, Requested: {total_days} days"
                    )
                
                # Check for overlapping leave requests
                overlap_stmt = select(LeaveRequest).where(
                    and_(
                        LeaveRequest.employee_id == employee_id,
                        LeaveRequest.status.in_(["pending", "approved"]),
                        LeaveRequest.start_date <= end_dt,
                        LeaveRequest.end_date >= start_dt
                    )
                )
                overlap_result = await session.execute(overlap_stmt)
                existing_requests = overlap_result.scalars().all()
                
                if existing_requests:
                    return ToolOutput(
                        success=False,
                        error="You already have a leave request that overlaps with these dates"
                    )
                
                # Create leave request
                leave_request = LeaveRequest(
                    employee_id=employee_id,
                    leave_type=leave_type,
                    start_date=start_dt,
                    end_date=end_dt,
                    total_days=total_days,
                    reason=reason or f"{leave_type.title()} leave request",
                    status="pending"
                )
                
                session.add(leave_request)
                await session.commit()
                await session.refresh(leave_request)
                
                # Update leave balance (reserve the days)
                leave_balance.used_days += total_days
                leave_balance.balance_days -= total_days
                await session.commit()
                
                # Prepare response data
                response_data = {
                    "request_id": leave_request.id,
                    "employee_id": employee_id,
                    "employee_name": f"{employee.first_name} {employee.last_name}",
                    "leave_type": leave_type,
                    "start_date": start_date,
                    "end_date": end_date,
                    "total_days": total_days,
                    "reason": reason,
                    "status": "pending",
                    "remaining_balance": leave_balance.balance_days,
                    "submitted_at": leave_request.created_at.isoformat() if leave_request.created_at else None
                }
                
                return ToolOutput(
                    success=True,
                    data=response_data,
                    error=None
                )
                
        except Exception as e:
            await session.rollback()
            return ToolOutput(
                success=False,
                error=f"Database error: {str(e)}"
            )
    
    async def get_leave_history(self, employee_id: str, 
                              limit: int = 10) -> ToolOutput:
        """
        Get leave history for an employee
        
        Args:
            employee_id: Employee ID
            limit: Maximum number of records to return
            
        Returns:
            ToolOutput with leave history
        """
        try:
            async with get_async_session() as session:
                stmt = select(LeaveRequest).where(
                    LeaveRequest.employee_id == employee_id
                ).order_by(LeaveRequest.created_at.desc()).limit(limit)
                
                result = await session.execute(stmt)
                leave_requests = result.scalars().all()
                
                history = []
                for request in leave_requests:
                    history.append({
                        "request_id": request.id,
                        "leave_type": request.leave_type,
                        "start_date": request.start_date.isoformat() if request.start_date else None,
                        "end_date": request.end_date.isoformat() if request.end_date else None,
                        "total_days": request.total_days,
                        "reason": request.reason,
                        "status": request.status,
                        "approved_by": request.approved_by,
                        "approved_at": request.approved_at.isoformat() if request.approved_at else None,
                        "rejection_reason": request.rejection_reason,
                        "created_at": request.created_at.isoformat() if request.created_at else None
                    })
                
                return ToolOutput(
                    success=True,
                    data={
                        "employee_id": employee_id,
                        "leave_history": history,
                        "count": len(history)
                    }
                )
                
        except Exception as e:
            return ToolOutput(
                success=False,
                error=f"Database error: {str(e)}"
            )
