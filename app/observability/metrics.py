"""
OpenTelemetry metrics configuration
"""

import logging
import time
from typing import Dict, Any, Optional
from threading import Lock
from opentelemetry import metrics
from opentelemetry.exporter.otlp.proto.grpc.metric_exporter import OTLPMetricExporter
from opentelemetry.sdk.metrics import MeterProvider
from opentelemetry.sdk.metrics.export import PeriodicExportingMetricReader
from opentelemetry.metrics import Counter, Histogram, UpDownCounter, ObservableGauge

from app.configs.settings import settings

logger = logging.getLogger(__name__)


class MetricsService:
    """Service for managing OpenTelemetry metrics"""
    
    def __init__(self):
        self.meter = None
        self.is_enabled = bool(settings.otel_endpoint)
        self.service_name = settings.otel_service_name
        self._metrics = {}
        self._lock = Lock()
        
    def initialize_metrics(self):
        """Initialize OpenTelemetry metrics"""
        if not self.is_enabled:
            logger.info("OpenTelemetry metrics are disabled")
            return
        
        try:
            # Set up metric reader
            metric_reader = PeriodicExportingMetricReader(
                exporter=OTLPMetricExporter(
                    endpoint=settings.otel_endpoint,
                    headers=self._parse_headers(settings.otel_headers)
                ),
                export_interval_millis=30000  # 30 seconds
            )
            
            # Set up meter provider
            meter_provider = MeterProvider(metric_readers=[metric_reader])
            metrics.set_meter_provider(meter_provider)
            
            # Get meter
            self.meter = metrics.get_meter(__name__)
            
            # Initialize metrics
            self._initialize_metrics()
            
            logger.info(f"OpenTelemetry metrics initialized for {self.service_name}")
            
        except Exception as e:
            logger.error(f"Failed to initialize OpenTelemetry metrics: {e}")
            self.is_enabled = False
    
    def _parse_headers(self, headers_str: Optional[str]) -> Optional[Dict[str, str]]:
        """Parse headers string into dictionary"""
        if not headers_str:
            return None
        
        headers = {}
        for header in headers_str.split(','):
            if '=' in header:
                key, value = header.strip().split('=', 1)
                headers[key.strip()] = value.strip()
        
        return headers
    
    def _initialize_metrics(self):
        """Initialize all metrics"""
        if not self.meter:
            return
        
        with self._lock:
            # Request metrics
            self._metrics['requests_total'] = self.meter.create_counter(
                'http_requests_total',
                description='Total number of HTTP requests'
            )
            
            self._metrics['request_duration'] = self.meter.create_histogram(
                'http_request_duration_seconds',
                description='HTTP request duration in seconds',
                unit='s'
            )
            
            self._metrics['request_size'] = self.meter.create_histogram(
                'http_request_size_bytes',
                description='HTTP request size in bytes',
                unit='bytes'
            )
            
            self._metrics['response_size'] = self.meter.create_histogram(
                'http_response_size_bytes',
                description='HTTP response size in bytes',
                unit='bytes'
            )
            
            # Chat/Agent metrics
            self._metrics['chat_requests_total'] = self.meter.create_counter(
                'chat_requests_total',
                description='Total number of chat requests'
            )
            
            self._metrics['chat_duration'] = self.meter.create_histogram(
                'chat_duration_seconds',
                description='Chat processing duration in seconds',
                unit='s'
            )
            
            self._metrics['tool_executions_total'] = self.meter.create_counter(
                'tool_executions_total',
                description='Total number of tool executions'
            )
            
            self._metrics['tool_duration'] = self.meter.create_histogram(
                'tool_execution_duration_seconds',
                description='Tool execution duration in seconds',
                unit='s'
            )
            
            self._metrics['tool_errors_total'] = self.meter.create_counter(
                'tool_errors_total',
                description='Total number of tool execution errors'
            )
            
            # AI/Gemini metrics
            self._metrics['gemini_requests_total'] = self.meter.create_counter(
                'gemini_requests_total',
                description='Total number of Gemini API requests'
            )
            
            self._metrics['gemini_duration'] = self.meter.create_histogram(
                'gemini_request_duration_seconds',
                description='Gemini API request duration in seconds',
                unit='s'
            )
            
            self._metrics['gemini_tokens_total'] = self.meter.create_counter(
                'gemini_tokens_total',
                description='Total number of Gemini tokens processed'
            )
            
            # Database metrics
            self._metrics['db_queries_total'] = self.meter.create_counter(
                'db_queries_total',
                description='Total number of database queries'
            )
            
            self._metrics['db_query_duration'] = self.meter.create_histogram(
                'db_query_duration_seconds',
                description='Database query duration in seconds',
                unit='s'
            )
            
            self._metrics['db_connections_active'] = self.meter.create_up_down_counter(
                'db_connections_active',
                description='Number of active database connections'
            )
            
            # Session metrics
            self._metrics['active_sessions'] = self.meter.create_up_down_counter(
                'active_sessions',
                description='Number of active chat sessions'
            )
            
            self._metrics['session_duration'] = self.meter.create_histogram(
                'session_duration_seconds',
                description='Chat session duration in seconds',
                unit='s'
            )
            
            # Error metrics
            self._metrics['errors_total'] = self.meter.create_counter(
                'errors_total',
                description='Total number of errors'
            )
            
            self._metrics['error_rate'] = self.meter.create_histogram(
                'error_rate',
                description='Error rate as percentage',
                unit='%'
            )
    
    def record_request(self, method: str, endpoint: str, status_code: int, 
                     duration: float, request_size: int = 0, response_size: int = 0):
        """Record HTTP request metrics"""
        if not self.is_enabled:
            return
        
        attributes = {
            'method': method,
            'endpoint': endpoint,
            'status_code': str(status_code),
            'status_class': f"{status_code // 100}xx"
        }
        
        self._metrics['requests_total'].add(1, attributes)
        self._metrics['request_duration'].record(duration, attributes)
        
        if request_size > 0:
            self._metrics['request_size'].record(request_size, attributes)
        
        if response_size > 0:
            self._metrics['response_size'].record(response_size, attributes)
        
        # Record error if applicable
        if status_code >= 400:
            self._metrics['errors_total'].add(1, attributes)
    
    def record_chat_request(self, user_id: str, duration: float, 
                          tool_count: int = 0, success: bool = True):
        """Record chat request metrics"""
        if not self.is_enabled:
            return
        
        attributes = {
            'user_id': user_id,
            'success': str(success)
        }
        
        self._metrics['chat_requests_total'].add(1, attributes)
        self._metrics['chat_duration'].record(duration, attributes)
        
        if not success:
            self._metrics['errors_total'].add(1, attributes)
    
    def record_tool_execution(self, tool_name: str, duration: float, 
                           success: bool = True, error_type: str = None):
        """Record tool execution metrics"""
        if not self.is_enabled:
            return
        
        attributes = {
            'tool_name': tool_name,
            'success': str(success)
        }
        
        self._metrics['tool_executions_total'].add(1, attributes)
        self._metrics['tool_duration'].record(duration, attributes)
        
        if not success:
            self._metrics['tool_errors_total'].add(1, attributes)
            if error_type:
                attributes['error_type'] = error_type
                self._metrics['errors_total'].add(1, attributes)
    
    def record_gemini_request(self, duration: float, tokens: int = 0, 
                            success: bool = True, error_type: str = None):
        """Record Gemini API request metrics"""
        if not self.is_enabled:
            return
        
        attributes = {
            'success': str(success)
        }
        
        self._metrics['gemini_requests_total'].add(1, attributes)
        self._metrics['gemini_duration'].record(duration, attributes)
        
        if tokens > 0:
            self._metrics['gemini_tokens_total'].add(tokens, attributes)
        
        if not success:
            self._metrics['errors_total'].add(1, attributes)
            if error_type:
                attributes['error_type'] = error_type
                self._metrics['errors_total'].add(1, attributes)
    
    def record_db_query(self, operation: str, table: str, duration: float, 
                       success: bool = True):
        """Record database query metrics"""
        if not self.is_enabled:
            return
        
        attributes = {
            'operation': operation,
            'table': table,
            'success': str(success)
        }
        
        self._metrics['db_queries_total'].add(1, attributes)
        self._metrics['db_query_duration'].record(duration, attributes)
        
        if not success:
            self._metrics['errors_total'].add(1, attributes)
    
    def increment_active_sessions(self, user_id: str = None):
        """Increment active sessions counter"""
        if not self.is_enabled:
            return
        
        attributes = {}
        if user_id:
            attributes['user_id'] = user_id
        
        self._metrics['active_sessions'].add(1, attributes)
    
    def decrement_active_sessions(self, user_id: str = None):
        """Decrement active sessions counter"""
        if not self.is_enabled:
            return
        
        attributes = {}
        if user_id:
            attributes['user_id'] = user_id
        
        self._metrics['active_sessions'].add(-1, attributes)
    
    def record_session_duration(self, duration: float, user_id: str = None):
        """Record session duration"""
        if not self.is_enabled:
            return
        
        attributes = {}
        if user_id:
            attributes['user_id'] = user_id
        
        self._metrics['session_duration'].record(duration, attributes)
    
    def increment_db_connections(self):
        """Increment active database connections"""
        if not self.is_enabled:
            return
        
        self._metrics['db_connections_active'].add(1)
    
    def decrement_db_connections(self):
        """Decrement active database connections"""
        if not self.is_enabled:
            return
        
        self._metrics['db_connections_active'].add(-1)
    
    def get_metric(self, name: str):
        """Get a specific metric by name"""
        with self._lock:
            return self._metrics.get(name)
    
    def create_custom_counter(self, name: str, description: str, unit: str = ""):
        """Create a custom counter metric"""
        if not self.is_enabled or not self.meter:
            return None
        
        with self._lock:
            if name not in self._metrics:
                self._metrics[name] = self.meter.create_counter(
                    name, description=description, unit=unit
                )
        
        return self._metrics[name]
    
    def create_custom_histogram(self, name: str, description: str, unit: str = ""):
        """Create a custom histogram metric"""
        if not self.is_enabled or not self.meter:
            return None
        
        with self._lock:
            if name not in self._metrics:
                self._metrics[name] = self.meter.create_histogram(
                    name, description=description, unit=unit
                )
        
        return self._metrics[name]


# Global metrics service instance
metrics_service = MetricsService()


class MetricsContext:
    """Helper class for metrics context"""
    
    @staticmethod
    def record_http_request(method: str, endpoint: str, status_code: int, 
                          duration: float, request_size: int = 0, response_size: int = 0):
        """Record HTTP request metrics"""
        metrics_service.record_request(method, endpoint, status_code, duration, 
                                   request_size, response_size)
    
    @staticmethod
    def record_chat_metrics(user_id: str, duration: float, tool_count: int = 0, 
                          success: bool = True):
        """Record chat-related metrics"""
        metrics_service.record_chat_request(user_id, duration, tool_count, success)
    
    @staticmethod
    def record_tool_metrics(tool_name: str, duration: float, success: bool = True, 
                          error_type: str = None):
        """Record tool execution metrics"""
        metrics_service.record_tool_execution(tool_name, duration, success, error_type)
    
    @staticmethod
    def record_ai_metrics(duration: float, tokens: int = 0, success: bool = True, 
                        error_type: str = None):
        """Record AI/Gemini metrics"""
        metrics_service.record_gemini_request(duration, tokens, success, error_type)
    
    @staticmethod
    def record_database_metrics(operation: str, table: str, duration: float, 
                             success: bool = True):
        """Record database metrics"""
        metrics_service.record_db_query(operation, table, duration, success)
