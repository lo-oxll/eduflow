"""
WhatsApp Service Integration Client
Handles communication between EduFlow and WhatsApp Bot service
"""

import os
import json
from typing import Dict, Optional, List
from datetime import datetime
import requests
from requests.adapters import HTTPAdapter, Retry


class WhatsAppServiceClient:
    """
    Client for interacting with WhatsApp Bot service
    Provides methods for sending messages and managing connections
    """
    
    def __init__(self):
        """Initialize WhatsApp service client"""
        self.base_url = os.getenv('WHATSAPP_BOT_URL', 'http://whatsapp-bot:3000')
        self.service_token = os.getenv('SERVICE_TOKEN', os.getenv('WHATSAPP_SERVICE_TOKEN', ''))
        self.timeout = int(os.getenv('WHATSAPP_TIMEOUT', '30'))
        
        self.session = self._create_session()
    
    def _create_session(self) -> requests.Session:
        """Create session with retry configuration"""
        session = requests.Session()
        
        retry_strategy = Retry(
            total=3,
            backoff_factor=0.1,
            status_forcelist=[429, 500, 502, 503, 504],
            allowed_methods=["HEAD", "GET", "OPTIONS", "POST"]
        )
        
        adapter = HTTPAdapter(max_retries=retry_strategy)
        session.mount("http://", adapter)
        session.mount("https://", adapter)
        
        return session
    
    def _get_headers(self) -> Dict[str, str]:
        """Get request headers"""
        return {
            'Content-Type': 'application/json',
            'Accept': 'application/json',
            'X-Service-Token': self.service_token,
            'X-Service-Request-Time': datetime.utcnow().isoformat(),
        }
    
    def check_health(self) -> Dict:
        """
        Check WhatsApp bot health status
        
        Returns:
            Health status dictionary
        """
        try:
            response = self.session.get(
                f"{self.base_url}/health",
                headers=self._get_headers(),
                timeout=self.timeout
            )
            response.raise_for_status()
            return response.json()
        except Exception as e:
            return {
                'status': 'error',
                'error': str(e),
                'service': 'whatsapp-bot'
            }
    
    def get_connection_status(self) -> Dict:
        """
        Get WhatsApp connection status
        
        Returns:
            Connection status dictionary
        """
        try:
            response = self.session.get(
                f"{self.base_url}/api/v1/connection-status",
                headers=self._get_headers(),
                timeout=self.timeout
            )
            response.raise_for_status()
            return response.json()
        except Exception as e:
            return {
                'state': 'error',
                'connected': False,
                'error': str(e)
            }
    
    def send_message(
        self,
        phone_number: str,
        message: str,
        priority: str = 'normal'
    ) -> Dict:
        """
        Send WhatsApp message
        
        Args:
            phone_number: Recipient phone number (with country code)
            message: Message text
            priority: Message priority ('high', 'normal', 'low')
        
        Returns:
            Response dictionary with success status and message ID
        """
        try:
            payload = {
                'to': phone_number,
                'message': message,
                'priority': priority
            }
            
            response = self.session.post(
                f"{self.base_url}/api/v1/send-message",
                headers=self._get_headers(),
                json=payload,
                timeout=self.timeout
            )
            response.raise_for_status()
            result = response.json()
            
            # Log successful send
            print(f"✓ WhatsApp sent to {phone_number}: {result.get('message_id')}")
            
            return {
                'success': True,
                'message_id': result.get('message_id'),
                'timestamp': result.get('timestamp'),
                'status': 'sent'
            }
            
        except requests.exceptions.HTTPError as e:
            error_msg = f"HTTP Error sending WhatsApp to {phone_number}: {str(e)}"
            print(f"✗ {error_msg}")
            return {
                'success': False,
                'error': str(e),
                'status_code': e.response.status_code if hasattr(e, 'response') else None
            }
        except Exception as e:
            error_msg = f"Error sending WhatsApp to {phone_number}: {str(e)}"
            print(f"✗ {error_msg}")
            return {
                'success': False,
                'error': str(e),
                'status': 'failed'
            }
    
    def send_bulk_messages(
        self,
        recipients: List[Dict[str, str]],
        batch_size: int = 10,
        delay_between_batches: float = 1.0
    ) -> Dict:
        """
        Send messages to multiple recipients
        
        Args:
            recipients: List of dicts with 'phone' and 'message' keys
            batch_size: Number of messages per batch
            delay_between_batches: Delay between batches in seconds
        
        Returns:
            Bulk send results
        """
        import time
        
        results = {
            'total': len(recipients),
            'successful': 0,
            'failed': 0,
            'details': []
        }
        
        # Process in batches
        for i in range(0, len(recipients), batch_size):
            batch = recipients[i:i + batch_size]
            
            for recipient in batch:
                phone = recipient.get('phone')
                message = recipient.get('message')
                
                if not phone or not message:
                    results['details'].append({
                        'phone': phone,
                        'success': False,
                        'error': 'Missing phone or message'
                    })
                    results['failed'] += 1
                    continue
                
                result = self.send_message(phone, message)
                
                if result['success']:
                    results['successful'] += 1
                else:
                    results['failed'] += 1
                
                results['details'].append({
                    'phone': phone,
                    'success': result['success'],
                    'message_id': result.get('message_id'),
                    'error': result.get('error')
                })
            
            # Delay between batches (except last batch)
            if i + batch_size < len(recipients):
                time.sleep(delay_between_batches)
        
        return results
    
    def format_phone_number(self, phone: str, country_code: str = '964') -> str:
        """
        Format phone number with country code
        
        Args:
            phone: Phone number
            country_code: Default country code (Iraq: 964)
        
        Returns:
            Formatted phone number
        """
        # Remove any non-digit characters
        cleaned = ''.join(filter(str.isdigit, phone))
        
        # Add country code if not present
        if not cleaned.startswith('+'):
            if cleaned.startswith(country_code):
                cleaned = '+' + cleaned
            else:
                cleaned = f'+{country_code}{cleaned}'
        
        return cleaned


# Singleton instance
_whatsapp_client = None


def get_whatsapp_client() -> WhatsAppServiceClient:
    """Get or create WhatsApp service client singleton"""
    global _whatsapp_client
    if _whatsapp_client is None:
        _whatsapp_client = WhatsAppServiceClient()
    return _whatsapp_client


# Convenience functions
def send_whatsapp_message(phone: str, message: str, priority: str = 'normal') -> Dict:
    """Send a WhatsApp message"""
    client = get_whatsapp_client()
    return client.send_message(phone, message, priority)


def send_whatsapp_bulk(recipients: List[Dict[str, str]]) -> Dict:
    """Send bulk WhatsApp messages"""
    client = get_whatsapp_client()
    return client.send_bulk_messages(recipients)


def check_whatsapp_health() -> Dict:
    """Check WhatsApp bot health"""
    client = get_whatsapp_client()
    return client.check_health()


def check_whatsapp_connection() -> Dict:
    """Check WhatsApp connection status"""
    client = get_whatsapp_client()
    return client.get_connection_status()
