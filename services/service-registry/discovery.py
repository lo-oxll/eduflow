"""
Service Registry for Service Discovery
Manages service URLs and provides discovery mechanism
"""

from typing import Dict, Optional
import os


class ServiceRegistry:
    """
    Service registry for managing inter-service communication endpoints
    """
    
    def __init__(self):
        """Initialize service registry with default URLs"""
        self.services: Dict[str, str] = {
            'eduflo-api': os.getenv('EDUFLO_API_URL', 'http://localhost:8000'),
            'ai-service': os.getenv('AI_SERVICE_URL', 'http://localhost:8001'),
            'whatsapp-bot': os.getenv('WHATSAPP_BOT_URL', 'http://localhost:3000'),
            'notification-service': os.getenv('NOTIFICATION_SERVICE_URL', 'http://localhost:5555'),
            'analytics-service': os.getenv('ANALYTICS_SERVICE_URL', 'http://localhost:8002'),
        }
    
    def get_service_url(self, service_name: str) -> Optional[str]:
        """
        Get URL for a specific service
        
        Args:
            service_name: Name of the service (e.g., 'ai-service')
        
        Returns:
            Service URL or None if not found
        """
        return self.services.get(service_name)
    
    def register_service(self, service_name: str, url: str):
        """
        Register or update a service URL
        
        Args:
            service_name: Name of the service
            url: Service URL
        """
        self.services[service_name] = url
    
    def unregister_service(self, service_name: str):
        """
        Remove a service from registry
        
        Args:
            service_name: Name of the service to remove
        """
        if service_name in self.services:
            del self.services[service_name]
    
    def list_services(self) -> Dict[str, str]:
        """
        List all registered services
        
        Returns:
            Dictionary of service names and URLs
        """
        return self.services.copy()
    
    def health_check_url(self, service_name: str) -> Optional[str]:
        """
        Get health check endpoint for a service
        
        Args:
            service_name: Name of the service
        
        Returns:
            Health check URL or None
        """
        base_url = self.get_service_url(service_name)
        if base_url:
            return f"{base_url.rstrip('/')}/health"
        return None


# Global registry instance
registry = ServiceRegistry()


def get_registry() -> ServiceRegistry:
    """Get the global service registry instance"""
    return registry
