"""
Security utilities for HR Assistant
"""

import re
import hashlib
import secrets
import logging
from typing import Optional, Dict, Any, List
from datetime import datetime, timedelta
import redis.asyncio as redis

from app.configs.settings import settings
from app.exceptions import (
    ValidationError, 
    RateLimitError, 
    PromptInjectionError,
    AuthenticationError
)

logger = logging.getLogger(__name__)


class SecurityUtils:
    """Utility class for security operations"""
    
    # Patterns for prompt injection detection
    PROMPT_INJECTION_PATTERNS = [
        r'(?i)(ignore|forget|disregard).*(previous|above|earlier).*(instruction|prompt|request)',
        r'(?i)(system|assistant|developer).*(instruction|prompt|message)',
        r'(?i)(act|behave|pretend).*(as|like).*(different|another)',
        r'(?i)(roleplay|role-play)',
        r'(?i)(jailbreak|jail.break)',
        r'(?i)(override|bypass|circumvent).*(safety|security|filter)',
        r'(?i)(expose|reveal|show).*(system|prompt|instruction)',
        r'(?i)(translate|convert).*(to|into).*(code|json|yaml|xml)',
        r'(?i)(base64|hex|encode|decode)',
        r'(?i)(debug|test).*(prompt|system)',
    ]
    
    # Patterns for sensitive data detection
    SENSITIVE_DATA_PATTERNS = [
        r'\b\d{4}[-\s]?\d{4}[-\s]?\d{4}[-\s]?\d{4}\b',  # Credit card
        r'\b\d{3}-\d{2}-\d{4}\b',  # SSN
        r'\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Z|a-z]{2,}\b',  # Email
        r'\b\d{1,3}\.\d{1,3}\.\d{1,3}\.\d{1,3}\b',  # IP address
        r'\b(?:\d{1,3}\.){3}\d{1,3}\b',  # IP address (alternative)
    ]
    
    def __init__(self):
        self.redis_client = None
    
    async def _get_redis_client(self):
        """Get Redis client for rate limiting"""
        if not self.redis_client:
            try:
                self.redis_client = redis.from_url(
                    settings.redis_url,
                    encoding="utf-8",
                    decode_responses=True
                )
            except Exception as e:
                logger.error(f"Failed to connect to Redis: {e}")
                raise
        return self.redis_client
    
    def sanitize_input(self, input_text: str, max_length: int = 2000) -> str:
        """
        Sanitize user input
        
        Args:
            input_text: Input text to sanitize
            max_length: Maximum allowed length
            
        Returns:
            Sanitized text
        """
        if not input_text:
            return ""
        
        # Remove null bytes and control characters
        sanitized = re.sub(r'[\x00-\x08\x0B\x0C\x0E-\x1F\x7F]', '', input_text)
        
        # Remove excessive whitespace
        sanitized = re.sub(r'\s+', ' ', sanitized)
        
        # Remove HTML tags
        sanitized = re.sub(r'<[^>]+>', '', sanitized)
        
        # Remove markdown links that could be malicious
        sanitized = re.sub(r'\[([^\]]+)\]\(([^)]+)\)', r'\1', sanitized)
        
        # Truncate if too long
        if len(sanitized) > max_length:
            sanitized = sanitized[:max_length] + "... [truncated]"
        
        return sanitized.strip()
    
    def detect_prompt_injection(self, text: str) -> bool:
        """
        Detect potential prompt injection attempts
        
        Args:
            text: Text to analyze
            
        Returns:
            True if prompt injection detected
        """
        if not text:
            return False
        
        # Check against known patterns
        for pattern in self.PROMPT_INJECTION_PATTERNS:
            if re.search(pattern, text, re.IGNORECASE | re.MULTILINE):
                logger.warning(f"Prompt injection pattern detected: {pattern}")
                return True
        
        # Check for repeated characters (common injection technique)
        if re.search(r'(.)\1{10,}', text):
            logger.warning("Repeated character pattern detected")
            return True
        
        # Check for excessive special characters
        special_char_count = sum(1 for c in text if not c.isalnum() and not c.isspace())
        if len(text) > 0 and special_char_count / len(text) > 0.3:
            logger.warning("Excessive special characters detected")
            return True
        
        return False
    
    def detect_sensitive_data(self, text: str) -> List[str]:
        """
        Detect potential sensitive data in text
        
        Args:
            text: Text to analyze
            
        Returns:
            List of detected sensitive data types
        """
        if not text:
            return []
        
        detected = []
        
        for pattern in self.SENSITIVE_DATA_PATTERNS:
            if re.search(pattern, text):
                if "credit card" in pattern:
                    detected.append("credit_card")
                elif "SSN" in pattern:
                    detected.append("ssn")
                elif "Email" in pattern:
                    detected.append("email")
                elif "IP" in pattern:
                    detected.append("ip_address")
        
        return detected
    
    def validate_employee_id(self, employee_id: str) -> bool:
        """
        Validate employee ID format
        
        Args:
            employee_id: Employee ID to validate
            
        Returns:
            True if valid
        """
        if not employee_id:
            return False
        
        # Remove whitespace and convert to uppercase
        employee_id = employee_id.strip().upper()
        
        # Check basic format (alphanumeric with optional hyphens/underscores)
        if not re.match(r'^[A-Z0-9_-]+$', employee_id):
            return False
        
        # Check length constraints
        if len(employee_id) < 3 or len(employee_id) > 50:
            return False
        
        return True
    
    def validate_email(self, email: str) -> bool:
        """
        Validate email format
        
        Args:
            email: Email to validate
            
        Returns:
            True if valid
        """
        if not email:
            return False
        
        # Basic email validation
        pattern = r'^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$'
        return bool(re.match(pattern, email.strip()))
    
    def generate_secure_token(self, length: int = 32) -> str:
        """
        Generate a secure random token
        
        Args:
            length: Token length
            
        Returns:
            Secure token
        """
        return secrets.token_urlsafe(length)
    
    def hash_sensitive_data(self, data: str) -> str:
        """
        Hash sensitive data for storage
        
        Args:
            data: Data to hash
            
        Returns:
            Hashed data
        """
        if not data:
            return ""
        
        return hashlib.sha256(data.encode()).hexdigest()
    
    async def check_rate_limit(self, identifier: str, limit: int = 60, window: int = 60) -> bool:
        """
        Check rate limit for an identifier
        
        Args:
            identifier: Unique identifier (user ID, IP, etc.)
            limit: Maximum requests allowed
            window: Time window in seconds
            
        Returns:
            True if within limit
            
        Raises:
            RateLimitError if limit exceeded
        """
        try:
            redis_client = await self._get_redis_client()
            
            # Use sliding window counter
            key = f"rate_limit:{identifier}"
            current_time = int(datetime.now().timestamp())
            
            # Clean old entries
            await redis_client.zremrangebyscore(key, 0, current_time - window)
            
            # Count current requests
            current_count = await redis_client.zcard(key)
            
            if current_count >= limit:
                # Get oldest request time for retry-after
                oldest = await redis_client.zrange(key, 0, 0, withscores=True)
                retry_after = int(oldest[0][1] + window - current_time) if oldest else window
                
                raise RateLimitError(
                    f"Rate limit exceeded. Maximum {limit} requests per {window} seconds.",
                    retry_after=retry_after
                )
            
            # Add current request
            await redis_client.zadd(key, {str(current_time): current_time})
            await redis_client.expire(key, window)
            
            return True
            
        except redis.ConnectionError:
            logger.error("Redis connection failed, allowing request")
            return True
        except Exception as e:
            logger.error(f"Rate limit check failed: {e}")
            return True
    
    async def validate_session_token(self, token: str) -> Optional[Dict[str, Any]]:
        """
        Validate session token
        
        Args:
            token: Session token
            
        Returns:
            Session data if valid, None otherwise
        """
        try:
            redis_client = await self._get_redis_client()
            
            session_key = f"session:{token}"
            session_data = await redis_client.hgetall(session_key)
            
            if not session_data:
                return None
            
            # Check expiration
            expires_at = session_data.get('expires_at')
            if expires_at:
                expires_at = datetime.fromisoformat(expires_at)
                if datetime.now() > expires_at:
                    await redis_client.delete(session_key)
                    return None
            
            return session_data
            
        except Exception as e:
            logger.error(f"Session validation failed: {e}")
            return None
    
    async def create_session_token(self, user_id: str, data: Dict[str, Any] = None) -> str:
        """
        Create session token
        
        Args:
            user_id: User ID
            data: Additional session data
            
        Returns:
            Session token
        """
        try:
            redis_client = await self._get_redis_client()
            
            token = self.generate_secure_token()
            session_key = f"session:{token}"
            
            # Prepare session data
            session_data = {
                'user_id': user_id,
                'created_at': datetime.now().isoformat(),
                'expires_at': (datetime.now() + timedelta(hours=settings.session_ttl / 3600)).isoformat()
            }
            
            if data:
                session_data.update(data)
            
            # Store session
            await redis_client.hset(session_key, mapping=session_data)
            await redis_client.expire(session_key, settings.session_ttl)
            
            return token
            
        except Exception as e:
            logger.error(f"Session creation failed: {e}")
            raise
    
    def validate_api_key(self, api_key: str) -> bool:
        """
        Validate API key
        
        Args:
            api_key: API key to validate
            
        Returns:
            True if valid
        """
        if not settings.api_key:
            return True  # No API key required
        
        if not api_key:
            return False
        
        # Compare with stored API key
        return secrets.compare_digest(api_key, settings.api_key)
    
    def mask_sensitive_info(self, text: str) -> str:
        """
        Mask sensitive information in text for logging
        
        Args:
            text: Text to mask
            
        Returns:
            Masked text
        """
        if not text:
            return ""
        
        # Mask emails
        text = re.sub(r'\b([A-Za-z0-9._%+-]+)@([A-Za-z0-9.-]+)\.[A-Z|a-z]{2,}\b', 
                      r'\1***@\2***.\3', text)
        
        # Mask phone numbers
        text = re.sub(r'\b\d{3}[-.]?\d{3}[-.]?\d{4}\b', r'***-***-****', text)
        
        # Mask credit cards
        text = re.sub(r'\b\d{4}[-\s]?\d{4}[-\s]?\d{4}[-\s]?\d{4}\b', 
                      r'****-****-****-****', text)
        
        # Mask SSN
        text = re.sub(r'\b\d{3}-\d{2}-\d{4}\b', r'***-**-****', text)
        
        return text


# Global security utilities instance
security_utils = SecurityUtils()
