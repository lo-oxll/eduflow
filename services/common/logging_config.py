"""
Centralized Logging Configuration for EduFlow Services
Provides consistent JSON logging across all microservices
"""

import logging
import json
import sys
from datetime import datetime
from typing import Optional


class JSONFormatter(logging.Formatter):
    """Custom JSON formatter for structured logging"""
    
    def format(self, record: logging.LogRecord) -> str:
        log_data = {
            'timestamp': datetime.utcnow().isoformat(),
            'service': getattr(record, 'service_name', 'unknown'),
            'level': record.levelname,
            'message': record.getMessage(),
            'module': record.module,
            'function': record.funcName,
            'line': record.lineno,
        }
        
        # Add exception info if present
        if record.exc_info:
            log_data['exception'] = self.formatException(record.exc_info)
        
        # Add extra fields
        if hasattr(record, 'extra_fields'):
            log_data.update(record.extra_fields)
        
        return json.dumps(log_data)


def setup_logging(service_name: str, level: int = logging.INFO) -> logging.Logger:
    """
    Setup centralized logging for a service
    
    Args:
        service_name: Name of the service (e.g., 'ai-service', 'notification-service')
        level: Logging level (default: INFO)
    
    Returns:
        Configured logger instance
    """
    logger = logging.getLogger(service_name)
    logger.setLevel(level)
    
    # Console handler
    console_handler = logging.StreamHandler(sys.stdout)
    console_handler.setLevel(level)
    console_handler.setFormatter(JSONFormatter())
    
    logger.addHandler(console_handler)
    
    # Prevent duplicate logging from root logger
    logger.propagate = False
    
    return logger


def get_logger(service_name: str) -> logging.Logger:
    """Get or create a logger for a specific service"""
    return setup_logging(service_name)


class ServiceLogger:
    """Helper class for service-specific logging with context"""
    
    def __init__(self, service_name: str, context: Optional[dict] = None):
        self.service_name = service_name
        self.context = context or {}
        self.logger = setup_logging(service_name)
    
    def _add_context(self, message: str, **kwargs) -> dict:
        """Add context to log message"""
        return {
            'message': message,
            **self.context,
            **kwargs
        }
    
    def info(self, message: str, **kwargs):
        """Log info message"""
        extra = self._add_context(message, **kwargs)
        record = self.logger.makeRecord(
            self.logger.name,
            logging.INFO,
            '',
            0,
            message,
            (),
            None
        )
        record.extra_fields = extra
        self.logger.info(record)
    
    def error(self, message: str, exc_info: bool = False, **kwargs):
        """Log error message"""
        extra = self._add_context(message, **kwargs)
        self.logger.error(message, extra={'extra_fields': extra}, exc_info=exc_info)
    
    def warning(self, message: str, **kwargs):
        """Log warning message"""
        extra = self._add_context(message, **kwargs)
        self.logger.warning(message, extra={'extra_fields': extra})
    
    def debug(self, message: str, **kwargs):
        """Log debug message"""
        extra = self._add_context(message, **kwargs)
        self.logger.debug(message, extra={'extra_fields': extra})
