"""
OpenTelemetry tracing configuration
"""

import logging
import time
from typing import Dict, Any, Optional
from contextlib import asynccontextmanager
from opentelemetry import trace
from opentelemetry.exporter.otlp.proto.grpc.trace_exporter import OTLPSpanExporter
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import BatchSpanProcessor
from opentelemetry.instrumentation.fastapi import FastAPIInstrumentor
from opentelemetry.instrumentation.sqlalchemy import SQLAlchemyInstrumentor
from opentelemetry.instrumentation.redis import RedisInstrumentor
from opentelemetry.instrumentation.requests import RequestsInstrumentor
from opentelemetry.propagate import set_global_textmap
from opentelemetry.trace.propagation.tracecontext import TraceContextTextMapPropagator

from app.configs.settings import settings

logger = logging.getLogger(__name__)


class TracingService:
    """Service for managing OpenTelemetry tracing"""
    
    def __init__(self):
        self.tracer = None
        self.is_enabled = bool(settings.otel_endpoint)
        self.service_name = settings.otel_service_name
        self.service_version = settings.otel_service_version
        
    def initialize_tracing(self):
        """Initialize OpenTelemetry tracing"""
        if not self.is_enabled:
            logger.info("OpenTelemetry tracing is disabled")
            return
        
        try:
            # Set up tracer provider
            trace.set_tracer_provider(TracerProvider())
            tracer_provider = trace.get_tracer_provider()
            
            # Set up OTLP exporter
            otlp_exporter = OTLPSpanExporter(
                endpoint=settings.otel_endpoint,
                headers=self._parse_headers(settings.otel_headers)
            )
            
            # Add batch span processor
            span_processor = BatchSpanProcessor(otlp_exporter)
            tracer_provider.add_span_processor(span_processor)
            
            # Get tracer
            self.tracer = trace.get_tracer(__name__)
            
            # Set global propagator
            set_global_textmap(TraceContextTextMapPropagator())
            
            # Instrument libraries
            self._instrument_libraries()
            
            logger.info(f"OpenTelemetry tracing initialized for {self.service_name}")
            
        except Exception as e:
            logger.error(f"Failed to initialize OpenTelemetry tracing: {e}")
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
    
    def _instrument_libraries(self):
        """Instrument common libraries"""
        try:
            # FastAPI instrumentation will be handled separately
            # to avoid double instrumentation
            
            # SQLAlchemy
            SQLAlchemyInstrumentor().instrument(
                engine=None,  # Will instrument all engines
                enable_commenter=True,
                tracer_provider=trace.get_tracer_provider()
            )
            
            # Redis
            RedisInstrumentor().instrument(
                tracer_provider=trace.get_tracer_provider()
            )
            
            # HTTP requests
            RequestsInstrumentor().instrument(
                tracer_provider=trace.get_tracer_provider()
            )
            
            logger.info("Library instrumentation completed")
            
        except Exception as e:
            logger.error(f"Failed to instrument libraries: {e}")
    
    def instrument_fastapi(self, app):
        """Instrument FastAPI application"""
        if not self.is_enabled:
            return
        
        try:
            FastAPIInstrumentor.instrument_app(
                app,
                tracer_provider=trace.get_tracer_provider(),
                excluded_urls="/health,/metrics"
            )
            logger.info("FastAPI instrumentation completed")
            
        except Exception as e:
            logger.error(f"Failed to instrument FastAPI: {e}")
    
    @asynccontextmanager
    async def trace_span(self, name: str, **attributes):
        """Create a trace span with context manager"""
        if not self.is_enabled or not self.tracer:
            yield
            return
        
        with self.tracer.start_as_current_span(name) as span:
            # Add attributes
            for key, value in attributes.items():
                span.set_attribute(key, value)
            
            # Add service info
            span.set_attribute("service.name", self.service_name)
            span.set_attribute("service.version", self.service_version)
            
            yield span
    
    def add_span_attributes(self, **attributes):
        """Add attributes to current span"""
        if not self.is_enabled:
            return
        
        current_span = trace.get_current_span()
        if current_span:
            for key, value in attributes.items():
                current_span.set_attribute(key, value)
    
    def add_span_event(self, name: str, **attributes):
        """Add event to current span"""
        if not self.is_enabled:
            return
        
        current_span = trace.get_current_span()
        if current_span:
            current_span.add_event(name, attributes=attributes)
    
    def set_span_status(self, status_code: int, status_message: str = ""):
        """Set status for current span"""
        if not self.is_enabled:
            return
        
        current_span = trace.get_current_span()
        if current_span:
            if status_code >= 400:
                current_span.set_status(trace.Status(
                    trace.StatusCode.ERROR,
                    description=status_message
                ))
            else:
                current_span.set_status(trace.Status(
                    trace.StatusCode.OK
                ))
    
    def get_trace_id(self) -> Optional[str]:
        """Get current trace ID"""
        if not self.is_enabled:
            return None
        
        current_span = trace.get_current_span()
        if current_span:
            span_context = current_span.get_span_context()
            if span_context:
                return format(span_span.trace_id, "032x")
        return None


# Global tracing service instance
tracing_service = TracingService()


def trace_function(span_name: Optional[str] = None):
    """Decorator for tracing functions"""
    def decorator(func):
        async def async_wrapper(*args, **kwargs):
            name = span_name or f"{func.__module__}.{func.__name__}"
            
            async with tracing_service.trace_span(name) as span:
                try:
                    # Add function arguments as attributes (excluding sensitive data)
                    if args:
                        span.set_attribute("function.args_count", len(args))
                    if kwargs:
                        span.set_attribute("function.kwargs_count", len(kwargs))
                    
                    result = await func(*args, **kwargs)
                    
                    # Add success attribute
                    tracing_service.add_span_attributes(
                        function_success=True,
                        function_name=func.__name__
                    )
                    
                    return result
                    
                except Exception as e:
                    # Add error attributes
                    tracing_service.add_span_attributes(
                        function_success=False,
                        function_name=func.__name__,
                        error_type=type(e).__name__,
                        error_message=str(e)
                    )
                    tracing_service.set_span_status(500, str(e))
                    raise
        
        def sync_wrapper(*args, **kwargs):
            name = span_name or f"{func.__module__}.{func.__name__}"
            
            with tracing_service.tracer.start_as_current_span(name) as span:
                try:
                    # Add function arguments as attributes
                    if args:
                        span.set_attribute("function.args_count", len(args))
                    if kwargs:
                        span.set_attribute("function.kwargs_count", len(kwargs))
                    
                    result = func(*args, **kwargs)
                    
                    # Add success attribute
                    span.set_attribute("function_success", True)
                    span.set_attribute("function_name", func.__name__)
                    
                    return result
                    
                except Exception as e:
                    # Add error attributes
                    span.set_attribute("function_success", False)
                    span.set_attribute("function_name", func.__name__)
                    span.set_attribute("error_type", type(e).__name__)
                    span.set_attribute("error_message", str(e))
                    span.set_status(trace.Status(trace.StatusCode.ERROR, str(e)))
                    raise
        
        # Return appropriate wrapper based on function type
        import asyncio
        if asyncio.iscoroutinefunction(func):
            return async_wrapper
        else:
            return sync_wrapper
    
    return decorator


class TraceContext:
    """Helper class for managing trace context"""
    
    @staticmethod
    def get_current_trace_id() -> Optional[str]:
        """Get current trace ID"""
        return tracing_service.get_trace_id()
    
    @staticmethod
    def get_current_span_id() -> Optional[str]:
        """Get current span ID"""
        if not tracing_service.is_enabled:
            return None
        
        current_span = trace.get_current_span()
        if current_span:
            span_context = current_span.get_span_context()
            if span_context:
                return format(span_context.span_id, "016x")
        return None
    
    @staticmethod
    def add_user_context(user_id: str, **kwargs):
        """Add user context to current span"""
        tracing_service.add_span_attributes(
            user_id=user_id,
            **kwargs
        )
    
    @staticmethod
    def add_business_context(operation: str, **kwargs):
        """Add business context to current span"""
        tracing_service.add_span_attributes(
            business_operation=operation,
            **kwargs
        )
