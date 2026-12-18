"""
Service Integration Examples
Demonstrates how to call other services from different services
"""

import os
from common.http_client import ServiceHTTPClient, CircuitBreaker
from common.auth import get_authenticator
from common.logging_config import get_logger

logger = get_logger('service-integration')


class EduFlowAPIClient:
    """
    Client for calling EduFlow API from other services
    Example usage from AI Service or Analytics Service
    """
    
    def __init__(self):
        self.client = ServiceHTTPClient(
            base_url=os.getenv('EDUFLO_API_URL', 'http://eduflo-api:8000'),
            service_token=os.getenv('EDUFLO_API_TOKEN', '')
        )
        self.authenticator = get_authenticator('ai-service')
        self.circuit_breaker = CircuitBreaker()
    
    def get_student_data(self, student_id: str) -> dict:
        """
        Fetch student data from EduFlow API
        
        Args:
            student_id: Student identifier
        
        Returns:
            Student data dictionary
        """
        try:
            # Generate auth token
            token = self.authenticator.generate_service_token('eduflo-api')
            
            # Make request with circuit breaker
            response = self.circuit_breaker.call(
                self.client.get,
                f'/api/students/{student_id}',
                headers={'X-Service-Token': token}
            )
            
            if response.status_code == 200:
                return response.json()
            else:
                logger.error(f"Failed to fetch student {student_id}: {response.status_code}")
                return {}
                
        except Exception as e:
            logger.error(f"Error fetching student data: {e}")
            return {}
    
    def get_student_grades(self, student_id: str) -> list:
        """Fetch student grades"""
        try:
            token = self.authenticator.generate_service_token('eduflo-api')
            response = self.client.get(
                f'/api/grades/{student_id}',
                headers={'X-Service-Token': token}
            )
            
            if response.status_code == 200:
                return response.json().get('grades', [])
            return []
        except Exception as e:
            logger.error(f"Error fetching grades: {e}")
            return []
    
    def publish_grade_notification(self, student_id: str, grade_data: dict):
        """Trigger grade notification via EduFlow API"""
        try:
            token = self.authenticator.generate_service_token('eduflo-api')
            self.client.post(
                '/api/notifications/grade-published',
                json={
                    'student_id': student_id,
                    **grade_data
                },
                headers={'X-Service-Token': token}
            )
        except Exception as e:
            logger.error(f"Error publishing notification: {e}")


class AIServiceClient:
    """
    Client for calling AI Service from other services
    Example usage from EduFlow API or Analytics Service
    """
    
    def __init__(self):
        self.client = ServiceHTTPClient(
            base_url=os.getenv('AI_SERVICE_URL', 'http://ai-service:8001'),
            service_token=os.getenv('AI_SERVICE_TOKEN', '')
        )
        self.authenticator = get_authenticator('eduflo-api')
    
    def predict_student_performance(self, student_data: dict) -> dict:
        """
        Get performance prediction from AI service
        
        Args:
            student_data: Student historical data
        
        Returns:
            Prediction results
        """
        try:
            token = self.authenticator.generate_service_token('ai-service')
            response = self.client.post(
                '/api/v1/predictions/student-performance',
                json=student_data,
                headers={'X-Service-Token': token}
            )
            
            if response.status_code == 200:
                return response.json()
            return {}
        except Exception as e:
            logger.error(f"Error getting prediction: {e}")
            return {}
    
    def get_learning_recommendations(self, student_id: str, 
                                     learning_style: str,
                                     performance: dict) -> dict:
        """Get personalized learning recommendations"""
        try:
            token = self.authenticator.generate_service_token('ai-service')
            response = self.client.post(
                '/api/v1/predictions/recommendations',
                json={
                    'student_id': student_id,
                    'learning_style': learning_style,
                    'current_performance': performance
                },
                headers={'X-Service-Token': token}
            )
            
            if response.status_code == 200:
                return response.json()
            return {}
        except Exception as e:
            logger.error(f"Error getting recommendations: {e}")
            return {}


class NotificationClient:
    """
    Client for triggering notifications via Celery tasks
    Can be used from any service
    """
    
    def __init__(self):
        self.client = ServiceHTTPClient(
            base_url=os.getenv('NOTIFICATION_SERVICE_URL', 'http://notification-service:5555'),
            service_token=os.getenv('NOTIFICATION_SERVICE_TOKEN', '')
        )
        self.authenticator = get_authenticator('eduflo-api')
    
    def send_email(self, recipient: str, subject: str, body: str, html: str = None):
        """Send email notification"""
        try:
            token = self.authenticator.generate_service_token('notification-service')
            self.client.post(
                '/api/v1/notifications/email',
                json={
                    'recipient': recipient,
                    'subject': subject,
                    'body': body,
                    'html': html
                },
                headers={'X-Service-Token': token}
            )
            logger.info(f"Email notification queued for {recipient}")
        except Exception as e:
            logger.error(f"Error sending email: {e}")
    
    def send_sms(self, phone_number: str, message: str):
        """Send SMS notification"""
        try:
            token = self.authenticator.generate_service_token('notification-service')
            self.client.post(
                '/api/v1/notifications/sms',
                json={
                    'phone_number': phone_number,
                    'message': message
                },
                headers={'X-Service-Token': token}
            )
            logger.info(f"SMS notification queued for {phone_number}")
        except Exception as e:
            logger.error(f"Error sending SMS: {e}")
    
    def send_push_notification(self, device_token: str, title: str, body: str):
        """Send push notification"""
        try:
            token = self.authenticator.generate_service_token('notification-service')
            self.client.post(
                '/api/v1/notifications/push',
                json={
                    'device_token': device_token,
                    'title': title,
                    'body': body
                },
                headers={'X-Service-Token': token}
            )
            logger.info(f"Push notification queued for {device_token[:20]}...")
        except Exception as e:
            logger.error(f"Error sending push: {e}")


class AnalyticsClient:
    """
    Client for calling Analytics Service
    Example usage from EduFlow API or WhatsApp Bot
    """
    
    def __init__(self):
        self.client = ServiceHTTPClient(
            base_url=os.getenv('ANALYTICS_SERVICE_URL', 'http://analytics-service:8002'),
            service_token=os.getenv('ANALYTICS_SERVICE_TOKEN', '')
        )
        self.authenticator = get_authenticator('eduflo-api')
    
    def get_student_analytics(self, student_id: str) -> dict:
        """Get comprehensive student analytics"""
        try:
            token = self.authenticator.generate_service_token('analytics-service')
            response = self.client.get(
                f'/api/v1/analytics/students/{student_id}',
                headers={'X-Service-Token': token}
            )
            
            if response.status_code == 200:
                return response.json()
            return {}
        except Exception as e:
            logger.error(f"Error fetching analytics: {e}")
            return {}
    
    def get_dashboard_overview(self) -> dict:
        """Get dashboard overview"""
        try:
            token = self.authenticator.generate_service_token('analytics-service')
            response = self.client.get(
                '/api/v1/analytics/dashboard/overview',
                headers={'X-Service-Token': token}
            )
            
            if response.status_code == 200:
                return response.json()
            return {}
        except Exception as e:
            logger.error(f"Error fetching dashboard: {e}")
            return {}


# Example usage in a Flask route
def example_usage():
    """
    Example of how to use these clients in actual code
    """
    
    # Example 1: EduFlow API calling AI Service
    ai_client = AIServiceClient()
    prediction = ai_client.predict_student_performance({
        'student_id': 'STD-12345',
        'historical_grades': [...],
        'attendance_rate': 0.95
    })
    
    # Example 2: Any service sending notifications
    notification_client = NotificationClient()
    notification_client.send_email(
        recipient='student@example.com',
        subject='New Grade Published',
        body='Your grade in Mathematics is 85/100'
    )
    
    # Example 3: WhatsApp Bot calling Analytics
    analytics_client = AnalyticsClient()
    student_analytics = analytics_client.get_student_analytics('STD-12345')
    
    # Example 4: EduFlow API triggering notification after grade update
    eduflo_client = EduFlowAPIClient()
    grades = eduflo_client.get_student_grades('STD-12345')
    
    # After updating grade, send notification
    notification_client.send_email(
        recipient='parent@example.com',
        subject='Grade Update',
        body=f"New grade: {grades[-1] if grades else 'N/A'}"
    )
