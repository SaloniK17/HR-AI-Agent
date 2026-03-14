-- HR Assistant Database Initialization Script

-- Create database if not exists
CREATE DATABASE IF NOT EXISTS hr_assistant CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;

-- Use the database
USE hr_assistant;

-- Create employees table
CREATE TABLE IF NOT EXISTS employees (
    id INT AUTO_INCREMENT PRIMARY KEY,
    employee_id VARCHAR(50) UNIQUE NOT NULL,
    first_name VARCHAR(100) NOT NULL,
    last_name VARCHAR(100) NOT NULL,
    email VARCHAR(255) UNIQUE NOT NULL,
    phone VARCHAR(20),
    department VARCHAR(100) NOT NULL,
    position VARCHAR(100) NOT NULL,
    manager_id VARCHAR(50),
    hire_date DATE NOT NULL,
    salary DECIMAL(10,2),
    status ENUM('active', 'inactive', 'terminated') DEFAULT 'active',
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP NULL ON UPDATE CURRENT_TIMESTAMP,
    INDEX idx_employee_id (employee_id),
    INDEX idx_email (email),
    INDEX idx_department (department),
    INDEX idx_status (status)
);

-- Create leave_balances table
CREATE TABLE IF NOT EXISTS leave_balances (
    id INT AUTO_INCREMENT PRIMARY KEY,
    employee_id VARCHAR(50) NOT NULL,
    leave_type ENUM('annual', 'sick', 'personal', 'maternity') NOT NULL,
    total_days INT DEFAULT 0 NOT NULL,
    used_days INT DEFAULT 0 NOT NULL,
    balance_days INT GENERATED ALWAYS AS (total_days - used_days) STORED,
    year INT NOT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP NULL ON UPDATE CURRENT_TIMESTAMP,
    INDEX idx_employee_year (employee_id, year),
    INDEX idx_leave_type (leave_type),
    FOREIGN KEY (employee_id) REFERENCES employees(employee_id) ON DELETE CASCADE
);

-- Create leave_requests table
CREATE TABLE IF NOT EXISTS leave_requests (
    id INT AUTO_INCREMENT PRIMARY KEY,
    employee_id VARCHAR(50) NOT NULL,
    leave_type ENUM('annual', 'sick', 'personal', 'maternity') NOT NULL,
    start_date DATE NOT NULL,
    end_date DATE NOT NULL,
    total_days INT NOT NULL,
    reason TEXT,
    status ENUM('pending', 'approved', 'rejected') DEFAULT 'pending',
    approved_by VARCHAR(50),
    approved_at TIMESTAMP NULL,
    rejection_reason TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP NULL ON UPDATE CURRENT_TIMESTAMP,
    INDEX idx_employee_status (employee_id, status),
    INDEX idx_dates (start_date, end_date),
    FOREIGN KEY (employee_id) REFERENCES employees(employee_id) ON DELETE CASCADE
);

-- Create hr_policies table
CREATE TABLE IF NOT EXISTS hr_policies (
    id INT AUTO_INCREMENT PRIMARY KEY,
    category ENUM('leave', 'benefits', 'payroll', 'attendance') NOT NULL,
    title VARCHAR(255) NOT NULL,
    content TEXT NOT NULL,
    keywords TEXT,
    is_active BOOLEAN DEFAULT TRUE,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP NULL ON UPDATE CURRENT_TIMESTAMP,
    INDEX idx_category (category),
    INDEX idx_active (is_active),
    FULLTEXT idx_content_search (title, content, keywords)
);

-- Insert sample data
INSERT IGNORE INTO employees (employee_id, first_name, last_name, email, phone, department, position, manager_id, hire_date, salary, status) VALUES
('EMP001', 'John', 'Smith', 'john.smith@company.com', '555-0101', 'Engineering', 'Senior Software Engineer', 'MGR001', '2020-01-15', 95000.00, 'active'),
('EMP002', 'Jane', 'Doe', 'jane.doe@company.com', '555-0102', 'Engineering', 'Software Engineer', 'EMP001', '2021-03-20', 85000.00, 'active'),
('EMP003', 'Bob', 'Johnson', 'bob.johnson@company.com', '555-0103', 'HR', 'HR Manager', 'MGR002', '2019-06-10', 75000.00, 'active'),
('EMP004', 'Alice', 'Brown', 'alice.brown@company.com', '555-0104', 'Finance', 'Financial Analyst', 'MGR003', '2022-01-05', 70000.00, 'active'),
('EMP005', 'Charlie', 'Wilson', 'charlie.wilson@company.com', '555-0105', 'Marketing', 'Marketing Manager', 'MGR004', '2018-09-12', 80000.00, 'active'),
('MGR001', 'David', 'Lee', 'david.lee@company.com', '555-0201', 'Engineering', 'Engineering Manager', NULL, '2017-03-15', 120000.00, 'active'),
('MGR002', 'Eva', 'Martinez', 'eva.martinez@company.com', '555-0202', 'HR', 'HR Director', NULL, '2016-11-20', 110000.00, 'active'),
('MGR003', 'Frank', 'Taylor', 'frank.taylor@company.com', '555-0203', 'Finance', 'Finance Director', NULL, '2015-07-08', 130000.00, 'active'),
('MGR004', 'Grace', 'Anderson', 'grace.anderson@company.com', '555-0204', 'Marketing', 'Marketing Director', NULL, '2016-02-14', 115000.00, 'active');

-- Insert sample leave balances
INSERT IGNORE INTO leave_balances (employee_id, leave_type, total_days, used_days, year) VALUES
('EMP001', 'annual', 21, 5, 2024),
('EMP001', 'sick', 10, 2, 2024),
('EMP001', 'personal', 5, 1, 2024),
('EMP001', 'maternity', 90, 0, 2024),
('EMP002', 'annual', 21, 3, 2024),
('EMP002', 'sick', 10, 0, 2024),
('EMP002', 'personal', 5, 0, 2024),
('EMP002', 'maternity', 90, 0, 2024),
('EMP003', 'annual', 21, 8, 2024),
('EMP003', 'sick', 10, 1, 2024),
('EMP003', 'personal', 5, 2, 2024),
('EMP003', 'maternity', 90, 0, 2024);

-- Insert sample HR policies
INSERT IGNORE INTO hr_policies (category, title, content, keywords, is_active) VALUES
('leave', 'Annual Leave Policy', 'Full-time employees are entitled to 21 days of annual leave per year. Leave must be requested at least 2 weeks in advance and approved by the direct manager. Leave accrues monthly and can be carried over for up to 5 days into the next year.', 'annual leave, vacation, time off, PTO', TRUE),
('leave', 'Sick Leave Policy', 'Employees are entitled to 10 days of sick leave per year. Sick leave can be used for personal illness or to care for immediate family members. For absences longer than 3 days, a medical certificate is required.', 'sick leave, illness, medical, family care', TRUE),
('leave', 'Parental Leave Policy', 'The company provides 90 days of maternity leave and 14 days of paternity leave. Parental leave is available to employees with at least 12 months of service. Leave should be requested at least 1 month in advance when possible.', 'maternity leave, paternity leave, parental leave, childbirth', TRUE),
('benefits', 'Health Insurance', 'All full-time employees are eligible for comprehensive health insurance coverage starting from their first day of employment. The plan includes medical, dental, and vision coverage with competitive premiums.', 'health insurance, medical, dental, vision, benefits', TRUE),
('benefits', 'Retirement Plan', 'The company offers a 401(k) retirement plan with matching contributions up to 6% of salary. Employees are eligible to participate after 90 days of employment. Vesting occurs over 4 years.', 'retirement, 401k, pension, savings', TRUE),
('payroll', 'Pay Schedule', 'Employees are paid bi-weekly on Fridays. Direct deposit is mandatory for all employees. Pay stubs are available electronically through the employee portal. Overtime is paid at 1.5x the regular rate for hours worked over 40 per week.', 'payroll, salary, payment, direct deposit, overtime', TRUE),
('payroll', 'Bonus Structure', 'Annual performance bonuses are based on individual and company performance. Bonuses are typically paid in December and range from 5% to 15% of annual salary based on performance ratings.', 'bonus, performance, compensation, incentive', TRUE),
('attendance', 'Working Hours', 'Standard working hours are Monday through Friday, 9:00 AM to 6:00 PM with a 1-hour lunch break. Flexible hours are available with manager approval. Remote work options are available for eligible positions.', 'working hours, schedule, remote work, flexible hours', TRUE),
('attendance', 'Time Off Requests', 'All time off requests must be submitted through the HR system at least 48 hours in advance. Emergency requests should be communicated to the direct manager and HR department as soon as possible.', 'time off, absence, notification, emergency', TRUE);

-- Create indexes for better performance
CREATE INDEX idx_employees_name ON employees(first_name, last_name);
CREATE INDEX idx_leave_requests_employee_dates ON leave_requests(employee_id, start_date, end_date);
CREATE INDEX idx_policies_category_active ON hr_policies(category, is_active);

-- Show created tables
SHOW TABLES;
