"""
Employee model definitions
"""

from datetime import datetime, date
from typing import Optional
from sqlalchemy import Column, Integer, String, Date, DateTime, Float, Text, Boolean
from sqlalchemy.sql import func
from pydantic import BaseModel, Field, validator

from app.models.database import Base


class Employee(Base):
    """Employee database model"""
    __tablename__ = "employees"
    
    id = Column(Integer, primary_key=True, index=True)
    employee_id = Column(String(50), unique=True, index=True, nullable=False)
    first_name = Column(String(100), nullable=False)
    last_name = Column(String(100), nullable=False)
    email = Column(String(255), unique=True, index=True, nullable=False)
    phone = Column(String(20), nullable=True)
    department = Column(String(100), nullable=False)
    position = Column(String(100), nullable=False)
    manager_id = Column(String(50), nullable=True)
    hire_date = Column(Date, nullable=False)
    salary = Column(Float, nullable=True)
    status = Column(String(20), default="active", nullable=False)  # active, inactive, terminated
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())


class LeaveBalance(Base):
    """Leave balance database model"""
    __tablename__ = "leave_balances"
    
    id = Column(Integer, primary_key=True, index=True)
    employee_id = Column(String(50), index=True, nullable=False)
    leave_type = Column(String(50), nullable=False)  # annual, sick, personal, maternity
    total_days = Column(Integer, default=0, nullable=False)
    used_days = Column(Integer, default=0, nullable=False)
    balance_days = Column(Integer, default=0, nullable=False)
    year = Column(Integer, nullable=False)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())


class LeaveRequest(Base):
    """Leave request database model"""
    __tablename__ = "leave_requests"
    
    id = Column(Integer, primary_key=True, index=True)
    employee_id = Column(String(50), index=True, nullable=False)
    leave_type = Column(String(50), nullable=False)
    start_date = Column(Date, nullable=False)
    end_date = Column(Date, nullable=False)
    total_days = Column(Integer, nullable=False)
    reason = Column(Text, nullable=True)
    status = Column(String(20), default="pending", nullable=False)  # pending, approved, rejected
    approved_by = Column(String(50), nullable=True)
    approved_at = Column(DateTime(timezone=True), nullable=True)
    rejection_reason = Column(Text, nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())


class HRPolicy(Base):
    """HR policy database model"""
    __tablename__ = "hr_policies"
    
    id = Column(Integer, primary_key=True, index=True)
    category = Column(String(100), nullable=False)  # leave, benefits, payroll, attendance
    title = Column(String(255), nullable=False)
    content = Column(Text, nullable=False)
    keywords = Column(Text, nullable=True)  # Comma-separated keywords for search
    is_active = Column(Boolean, default=True, nullable=False)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())


# Pydantic schemas for API
class EmployeeBase(BaseModel):
    """Base employee schema"""
    employee_id: str = Field(..., min_length=1, max_length=50)
    first_name: str = Field(..., min_length=1, max_length=100)
    last_name: str = Field(..., min_length=1, max_length=100)
    email: str = Field(..., pattern=r'^[^@]+@[^@]+\.[^@]+$')
    phone: Optional[str] = Field(None, max_length=20)
    department: str = Field(..., min_length=1, max_length=100)
    position: str = Field(..., min_length=1, max_length=100)
    manager_id: Optional[str] = Field(None, max_length=50)
    hire_date: date
    salary: Optional[float] = Field(None, ge=0)
    status: str = Field(default="active", pattern=r'^(active|inactive|terminated)$')
    
    @validator('email')
    def validate_email(cls, v):
        if not v or '@' not in v:
            raise ValueError('Invalid email format')
        return v.lower()


class EmployeeCreate(EmployeeBase):
    """Employee creation schema"""
    pass


class EmployeeUpdate(BaseModel):
    """Employee update schema"""
    first_name: Optional[str] = Field(None, min_length=1, max_length=100)
    last_name: Optional[str] = Field(None, min_length=1, max_length=100)
    email: Optional[str] = Field(None, pattern=r'^[^@]+@[^@]+\.[^@]+$')
    phone: Optional[str] = Field(None, max_length=20)
    department: Optional[str] = Field(None, min_length=1, max_length=100)
    position: Optional[str] = Field(None, min_length=1, max_length=100)
    manager_id: Optional[str] = Field(None, max_length=50)
    salary: Optional[float] = Field(None, ge=0)
    status: Optional[str] = Field(None, pattern=r'^(active|inactive|terminated)$')


class EmployeeResponse(EmployeeBase):
    """Employee response schema"""
    id: int
    created_at: datetime
    updated_at: Optional[datetime]
    
    class Config:
        from_attributes = True


class LeaveBalanceBase(BaseModel):
    """Base leave balance schema"""
    employee_id: str = Field(..., min_length=1, max_length=50)
    leave_type: str = Field(..., pattern=r'^(annual|sick|personal|maternity)$')
    total_days: int = Field(..., ge=0)
    used_days: int = Field(..., ge=0)
    balance_days: int = Field(..., ge=0)
    year: int = Field(..., ge=2020, le=2030)
    
    @validator('balance_days')
    def validate_balance(cls, v, values):
        if 'total_days' in values and 'used_days' in values:
            expected = values['total_days'] - values['used_days']
            if v != expected:
                raise ValueError('Balance must equal total minus used')
        return v


class LeaveBalanceResponse(LeaveBalanceBase):
    """Leave balance response schema"""
    id: int
    created_at: datetime
    updated_at: Optional[datetime]
    
    class Config:
        from_attributes = True


class LeaveRequestBase(BaseModel):
    """Base leave request schema"""
    employee_id: str = Field(..., min_length=1, max_length=50)
    leave_type: str = Field(..., pattern=r'^(annual|sick|personal|maternity)$')
    start_date: date
    end_date: date
    total_days: int = Field(..., ge=1)
    reason: Optional[str] = Field(None, max_length=1000)
    
    @validator('end_date')
    def validate_dates(cls, v, values):
        if 'start_date' in values and v < values['start_date']:
            raise ValueError('End date must be after start date')
        return v
    
    @validator('total_days')
    def validate_total_days(cls, v, values):
        if 'start_date' in values and 'end_date' in values:
            expected = (values['end_date'] - values['start_date']).days + 1
            if v != expected:
                raise ValueError(f'Total days must equal date range ({expected})')
        return v


class LeaveRequestCreate(LeaveRequestBase):
    """Leave request creation schema"""
    pass


class LeaveRequestResponse(LeaveRequestBase):
    """Leave request response schema"""
    id: int
    status: str
    approved_by: Optional[str]
    approved_at: Optional[datetime]
    rejection_reason: Optional[str]
    created_at: datetime
    updated_at: Optional[datetime]
    
    class Config:
        from_attributes = True


class HRPolicyBase(BaseModel):
    """Base HR policy schema"""
    category: str = Field(..., pattern=r'^(leave|benefits|payroll|attendance)$')
    title: str = Field(..., min_length=1, max_length=255)
    content: str = Field(..., min_length=1)
    keywords: Optional[str] = Field(None, max_length=500)
    is_active: bool = True


class HRPolicyResponse(HRPolicyBase):
    """HR policy response schema"""
    id: int
    created_at: datetime
    updated_at: Optional[datetime]
    
    class Config:
        from_attributes = True
