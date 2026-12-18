"""
Service-to-Service Authentication Module
Handles authentication and authorization between microservices
"""

import os
import jwt
import hmac
import hashlib
from datetime import datetime, timedelta
from typing import Optional, Dict, Any
from functools import wraps


class ServiceAuthenticator:
    """
    Handles service-to-service authentication using JWT tokens and HMAC signatures
    """
    
    def __init__(self, service_name: str, shared_secret: Optional[str] = None):
        """
        Initialize service authenticator
        
        Args:
            service_name: Name of this service (e.g., 'ai-service')
            shared_secret: Shared secret for HMAC (auto-generated if not provided)
        """
        self.service_name = service_name
        self.shared_secret = shared_secret or os.getenv('SERVICE_SHARED_SECRET', 
                                                        os.urandom(32).hex())
        self.service_tokens = self._load_service_tokens()
    
    def _load_service_tokens(self) -> Dict[str, str]:
        """Load trusted service tokens from environment"""
        return {
            'eduflo-api': os.getenv('EDUFLO_API_TOKEN', ''),
            'ai-service': os.getenv('AI_SERVICE_TOKEN', ''),
            'whatsapp-bot': os.getenv('WHATSAPP_SERVICE_TOKEN', ''),
            'notification-service': os.getenv('NOTIFICATION_SERVICE_TOKEN', ''),
            'analytics-service': os.getenv('ANALYTICS_SERVICE_TOKEN', ''),
        }
    
    def generate_service_token(self, target_service: str, validity_hours: int = 24) -> str:
        """
        Generate JWT token for calling another service
        
        Args:
            target_service: Service being called
            validity_hours: Token validity period
        
        Returns:
            JWT token string
        """
        payload = {
            'iss': self.service_name,
            'sub': f'{self.service_name}_to_{target_service}',
            'aud': target_service,
            'iat': datetime.utcnow(),
            'exp': datetime.utcnow() + timedelta(hours=validity_hours),
            'jti': os.urandom(16).hex()
        }
        
        token = jwt.encode(
            payload,
            self.shared_secret,
            algorithm='HS256'
        )
        
        return token
    
    def verify_service_token(self, token: str, expected_audience: str) -> bool:
        """
        Verify incoming service token
        
        Args:
            token: JWT token to verify
            expected_audience: Expected audience (this service)
        
        Returns:
            True if valid, False otherwise
        """
        try:
            payload = jwt.decode(
                token,
                self.shared_secret,
                algorithms=['HS256'],
                audience=expected_audience
            )
            
            # Verify issuer is a trusted service
            issuer = payload.get('iss')
            if issuer not in self.service_tokens:
                return False
            
            return True
            
        except jwt.ExpiredSignatureError:
            return False
        except jwt.InvalidTokenError:
            return False
    
    def sign_request(self, method: str, path: str, body: Optional[bytes] = None) -> str:
        """
        Create HMAC signature for request
        
        Args:
            method: HTTP method
            path: Request path
            body: Request body (optional)
        
        Returns:
            HMAC signature string
        """
        timestamp = str(int(datetime.utcnow().timestamp()))
        
        message = f"{method}:{path}:{timestamp}"
        if body:
            body_hash = hashlib.sha256(body).hexdigest()
            message += f":{body_hash}"
        
        signature = hmac.new(
            self.shared_secret.encode(),
            message.encode(),
            hashlib.sha256
        ).hexdigest()
        
        return f"{timestamp}:{signature}"
    
    def verify_request_signature(self, method: str, path: str, 
                                  signature_header: str, body: Optional[bytes] = None) -> bool:
        """
        Verify HMAC signature of incoming request
        
        Args:
            method: HTTP method
            path: Request path
            signature_header: Signature header value (format: "timestamp:signature")
            body: Request body
        
        Returns:
            True if valid, False otherwise
        """
        try:
            timestamp_str, signature = signature_header.split(':')
            timestamp = int(timestamp_str)
            
            # Check timestamp is recent (within 5 minutes)
            now = int(datetime.utcnow().timestamp())
            if abs(now - timestamp) > 300:
                return False
            
            # Reconstruct message
            message = f"{method}:{path}:{timestamp_str}"
            if body:
                body_hash = hashlib.sha256(body).hexdigest()
                message += f":{body_hash}"
            
            # Verify signature
            expected_signature = hmac.new(
                self.shared_secret.encode(),
                message.encode(),
                hashlib.sha256
            ).hexdigest()
            
            return hmac.compare_digest(signature, expected_signature)
            
        except Exception as e:
            return False


def require_service_auth(service_name: str):
    """
    Decorator for requiring service authentication on endpoints
    
    Args:
        service_name: Name of this service
    """
    def decorator(f):
        @wraps(f)
        def decorated_function(*args, **kwargs):
            from flask import request, jsonify
            
            authenticator = ServiceAuthenticator(service_name)
            
            # Get token from header
            token = request.headers.get('X-Service-Token')
            if not token:
                return jsonify({'error': 'Missing service token'}), 401
            
            # Verify token
            if not authenticator.verify_service_token(token, service_name):
                return jsonify({'error': 'Invalid service token'}), 401
            
            return f(*args, **kwargs)
        
        return decorated_function
    return decorator


# Global authenticator instance
_authenticator: Optional[ServiceAuthenticator] = None


def get_authenticator(service_name: str) -> ServiceAuthenticator:
    """Get or create global authenticator instance"""
    global _authenticator
    if _authenticator is None:
        _authenticator = ServiceAuthenticator(service_name)
    return _authenticator
