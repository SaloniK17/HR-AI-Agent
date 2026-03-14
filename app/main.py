"""
Main FastAPI application for HR Assistant
"""

import logging
import asyncio
from contextlib import asynccontextmanager
from fastapi import FastAPI, Request, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.trustedhost import TrustedHostMiddleware
from fastapi.responses import JSONResponse
from fastapi.openapi.docs import get_swagger_ui_html
from fastapi.openapi.utils import get_openapi
import time
from datetime import datetime

from app.configs.settings import settings
from app.models import init_db, close_db
from app.controllers import chat_router
from app.services import agent_service, gemini_service, tool_service, employee_service
from app.schemas.chat_request import ErrorResponse
from app.observability import tracing_service, metrics_service
# Import tools to trigger registration
from app.tools import tool_registry

# Configure logging
logging.basicConfig(
    level=getattr(logging, settings.log_level.upper()),
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.StreamHandler(),
    ]
)

logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Manage application lifecycle"""
    # Startup
    logger.info("Starting HR Assistant API...")
    
    try:
        # Initialize observability
        tracing_service.initialize_tracing()
        metrics_service.initialize_metrics()
        logger.info("Observability initialized successfully")
        
        # Initialize database
        await init_db()
        logger.info("Database initialized successfully")
        
        # Initialize services
        logger.info("Services initialized successfully")
        
        # Perform health check
        # health = await agent_service.health_check()
        # if health.get("healthy"):
        #     logger.info("All services are healthy")
        # else:
        #     logger.warning(f"Some services may not be healthy: {health}")
        
        logger.info("HR Assistant API started successfully")
        
    except Exception as e:
        logger.error(f"Failed to start application: {e}")
        raise
    
    yield
    
    # Shutdown
    logger.info("Shutting down HR Assistant API...")
    
    try:
        await close_db()
        logger.info("Database connections closed")
        logger.info("HR Assistant API shutdown complete")
        
    except Exception as e:
        logger.error(f"Error during shutdown: {e}")


# Create FastAPI application
app = FastAPI(
    title=settings.app_name,
    version=settings.app_version,
    description="Production-grade AI HR Assistant with Google Gemini integration",
    docs_url="/docs" if settings.debug else None,
    redoc_url="/redoc" if settings.debug else None,
    openapi_url="/openapi.json" if settings.debug else None,
    lifespan=lifespan
)

# Add middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # Configure appropriately for production
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.add_middleware(
    TrustedHostMiddleware,
    allowed_hosts=["*"]  # Configure appropriately for production
)


# Request timing middleware
@app.middleware("http")
async def add_process_time_header(request: Request, call_next):
    """Add processing time header to responses"""
    start_time = time.time()
    response = await call_next(request)
    process_time = time.time() - start_time
    response.headers["X-Process-Time"] = str(process_time)
    return response


# Include routers
app.include_router(chat_router)

# Add exception handler
@app.exception_handler(HTTPException)
async def http_exception_handler(request: Request, exc: HTTPException):
    """Handle HTTP exceptions"""
    return JSONResponse(
        status_code=exc.status_code,
        content=ErrorResponse(
            error=exc.detail,
            timestamp=datetime.now().isoformat()
        ).dict()
    )

# Instrument FastAPI for tracing
tracing_service.instrument_fastapi(app)


# Health check endpoint
@app.get("/health", tags=["health"])
async def health_check():
    """Simple health check endpoint"""
    return {"status": "healthy", "timestamp": datetime.now().isoformat()}


# Root endpoint
@app.get("/", tags=["root"])
async def root():
    """Root endpoint"""
    return {
        "message": "HR Assistant API",
        "version": settings.app_version,
        "status": "running",
        "timestamp": datetime.now().isoformat(),
        "endpoints": {
            "chat": "/chat/",
            "health": "/chat/health",
            "docs": "/docs" if settings.debug else "disabled"
        }
    }


# Health check endpoint
@app.get("/health", tags=["health"])
async def health_check():
    """Simple health check endpoint"""
    try:
        # Quick health check of all services
        gemini_healthy = await gemini_service.health_check()
        tool_healthy = await tool_service.health_check()
        employee_healthy = await employee_service.health_check()
        
        overall_healthy = all([
            gemini_healthy,
            tool_healthy.get("healthy", False),
            employee_healthy.get("healthy", False)
        ])
        
        return {
            "status": "healthy" if overall_healthy else "unhealthy",
            "timestamp": datetime.now().isoformat(),
            "services": {
                "gemini": gemini_healthy,
                "tool_service": tool_healthy,
                "employee_service": employee_healthy
            },
            "version": settings.app_version
        }
        
    except Exception as e:
        logger.error(f"Health check failed: {e}")
        return JSONResponse(
            status_code=503,
            content={
                "status": "unhealthy",
                "error": str(e),
                "timestamp": datetime.now().isoformat()
            }
        )


# Custom OpenAPI schema
def custom_openapi():
    """Generate custom OpenAPI schema"""
    if app.openapi_schema:
        return app.openapi_schema
    
    openapi_schema = get_openapi(
        title="HR Assistant API",
        version=settings.app_version,
        description="Production-grade AI HR Assistant with Google Gemini integration",
        routes=app.routes,
    )
    
    # Add security scheme if API key is required
    if settings.api_key:
        openapi_schema["components"]["securitySchemes"] = {
            "ApiKeyAuth": {
                "type": "apiKey",
                "in": "header",
                "name": "X-API-Key"
            }
        }
        openapi_schema["security"] = [{"ApiKeyAuth": []}]
    
    app.openapi_schema = openapi_schema
    return app.openapi_schema


app.openapi = custom_openapi


# Exception handlers
@app.exception_handler(HTTPException)
async def http_exception_handler(request: Request, exc: HTTPException):
    """Handle HTTP exceptions"""
    return JSONResponse(
        status_code=exc.status_code,
        content=ErrorResponse(
            error=exc.detail,
            timestamp=datetime.now().isoformat()
        ).dict()
    )


@app.exception_handler(Exception)
async def general_exception_handler(request: Request, exc: Exception):
    """Handle general exceptions"""
    logger.error(f"Unhandled exception: {exc}", exc_info=True)
    
    return JSONResponse(
        status_code=500,
        content=ErrorResponse(
            error="Internal server error",
            detail=str(exc) if settings.debug else None,
            timestamp=datetime.now().isoformat()
        ).dict()
    )


# Development endpoints
if settings.debug:
    @app.get("/debug/info", tags=["debug"])
    async def debug_info():
        """Debug information endpoint"""
        return {
            "settings": {
                "app_name": settings.app_name,
                "app_version": settings.app_version,
                "debug": settings.debug,
                "database_host": settings.database_host,
                "database_port": settings.database_port,
                "redis_host": settings.redis_host,
                "redis_port": settings.redis_port,
                "gemini_model": settings.gemini_model,
                "otel_enabled": bool(settings.otel_endpoint)
            },
            "services": {
                "tools_count": len(tool_service.get_all_tools_info()),
                "active_sessions": len(agent_service.active_sessions)
            },
            "timestamp": datetime.now().isoformat()
        }


if __name__ == "__main__":
    import uvicorn
    
    uvicorn.run(
        "app.main:app",
        host=settings.api_host,
        port=settings.api_port,
        reload=settings.debug,
        log_level=settings.log_level.lower(),
        access_log=True
    )
