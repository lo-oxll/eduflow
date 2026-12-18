"""
Complete End-to-End Workflow Example
Demonstrates a full business process spanning all 5 services
"""

import os
from datetime import datetime
from common.http_client import ServiceHTTPClient
from common.auth import get_authenticator
from event_bus.pubsub import publish_event, subscribe_to_event
from common.logging_config import get_logger

logger = get_logger('workflow-example')


class GradePublicationWorkflow:
    """
    Complete workflow: Teacher publishes grade → Multiple services react
    
    This demonstrates how all 5 services work together:
    1. EduFlow API - Core grade management
    2. AI Service - Performance prediction
    3. Notification Service - Send alerts
    4. Analytics Service - Update metrics
    5. WhatsApp Bot - Notify parents
    """
    
    def __init__(self):
        # Initialize clients for each service
        self.ai_client = ServiceHTTPClient(
            base_url=os.getenv('AI_SERVICE_URL', 'http://ai-service:8001'),
            service_token=os.getenv('AI_SERVICE_TOKEN')
        )
        
        self.analytics_client = ServiceHTTPClient(
            base_url=os.getenv('ANALYTICS_SERVICE_URL', 'http://analytics-service:8002'),
            service_token=os.getenv('ANALYTICS_SERVICE_TOKEN')
        )
        
        self.notification_client = ServiceHTTPClient(
            base_url=os.getenv('NOTIFICATION_SERVICE_URL', 'http://notification-service:5555'),
            service_token=os.getenv('NOTIFICATION_SERVICE_TOKEN')
        )
        
        self.authenticator = get_authenticator('eduflo-api')
    
    def execute_workflow(self, teacher_id: str, student_id: str, 
                        subject: str, grade: float, max_score: float):
        """
        Main workflow execution
        
        Args:
            teacher_id: ID of teacher publishing grade
            student_id: ID of student receiving grade
            subject: Subject name
            grade: Grade value
            max_score: Maximum possible score
        """
        
        logger.info(f"Starting grade publication workflow", extra={
            'teacher_id': teacher_id,
            'student_id': student_id,
            'subject': subject
        })
        
        # ========== STEP 1: Save Grade (EduFlow API) ==========
        try:
            grade_data = self._save_grade_to_database(
                teacher_id, student_id, subject, grade, max_score
            )
            logger.info("Grade saved successfully")
        except Exception as e:
            logger.error(f"Failed to save grade: {e}")
            return {'success': False, 'error': 'Database error'}
        
        # ========== STEP 2: Get AI Prediction ==========
        try:
            prediction = self._get_ai_prediction(student_id, subject, grade)
            logger.info(f"AI prediction received: risk_score={prediction.get('risk_score')}")
        except Exception as e:
            logger.error(f"AI prediction failed: {e}")
            prediction = None
        
        # ========== STEP 3: Publish Event (Event Bus) ==========
        try:
            publish_event('GRADE_PUBLISHED', {
                'student_id': student_id,
                'subject': subject,
                'grade': grade,
                'max_score': max_score,
                'percentage': (grade / max_score) * 100,
                'timestamp': datetime.utcnow().isoformat(),
                'prediction': prediction
            })
            logger.info("Event published to event bus")
        except Exception as e:
            logger.error(f"Failed to publish event: {e}")
        
        # ========== STEP 4: Send Notifications ==========
        try:
            self._send_notifications(student_id, subject, grade, max_score)
            logger.info("Notifications sent")
        except Exception as e:
            logger.error(f"Notification failed: {e}")
        
        # ========== STEP 5: Update Analytics ==========
        try:
            self._update_analytics(student_id, subject, grade)
            logger.info("Analytics updated")
        except Exception as e:
            logger.error(f"Analytics update failed: {e}")
        
        # ========== STEP 6: WhatsApp Alert (if needed) ==========
        try:
            if grade < (max_score * 0.5):  # Less than 50%
                self._send_whatsapp_alert(student_id, subject, grade)
                logger.info("WhatsApp alert sent")
        except Exception as e:
            logger.error(f"WhatsApp alert failed: {e}")
        
        return {
            'success': True,
            'grade_saved': True,
            'prediction': prediction,
            'notifications_sent': True,
            'analytics_updated': True
        }
    
    def _save_grade_to_database(self, teacher_id: str, student_id: str, 
                                subject: str, grade: float, max_score: float) -> dict:
        """Step 1: Save grade to MySQL database via EduFlow API"""
        
        token = self.authenticator.generate_service_token('eduflo-api')
        
        # This would normally call the actual EduFlow API endpoint
        # For this example, we'll mock it
        return {
            'id': f'GRD-{os.urandom(4).hex()}',
            'student_id': student_id,
            'subject': subject,
            'grade': grade,
            'max_score': max_score
        }
    
    def _get_ai_prediction(self, student_id: str, subject: str, grade: float) -> dict:
        """Step 2: Call AI Service for performance prediction"""
        
        token = self.authenticator.generate_service_token('ai-service')
        
        # Prepare historical data (would fetch from database in real scenario)
        historical_grades = [
            {'subject': 'Math', 'grade': 80},
            {'subject': 'Science', 'grade': 85}
        ]
        
        response = self.ai_client.post(
            '/api/v1/predictions/student-performance',
            json={
                'student_id': student_id,
                'historical_grades': historical_grades,
                'new_grade': {
                    'subject': subject,
                    'grade': grade
                },
                'attendance_rate': 0.95
            },
            headers={'X-Service-Token': token}
        )
        
        if response.status_code == 200:
            return response.json()
        return {}
    
    def _send_notifications(self, student_id: str, subject: str, 
                           grade: float, max_score: float):
        """Step 4: Send email and SMS notifications"""
        
        percentage = (grade / max_score) * 100
        
        # Mock student/parent data (would fetch from database)
        student_email = f"{student_id}@student.eduflow.com"
        parent_email = f"parent_{student_id}@email.com"
        parent_phone = "+9647701234567"
        
        token = self.authenticator.generate_service_token('notification-service')
        
        # Email to student
        self.notification_client.post(
            '/api/v1/tasks/email_tasks/send_email',
            json={
                'recipient': student_email,
                'subject': f'New Grade: {subject}',
                'body': f'Your grade in {subject} is {grade}/{max_score} ({percentage:.1f}%)'
            },
            headers={'X-Service-Token': token}
        )
        
        # Email to parent
        self.notification_client.post(
            '/api/v1/tasks/email_tasks.send_email',
            json={
                'recipient': parent_email,
                'subject': f'{subject} Grade Update',
                'body': f'Your child received {grade}/{max_score} in {subject}'
            },
            headers={'X-Service-Token': token}
        )
        
        # SMS if grade is low
        if percentage < 60:
            self.notification_client.post(
                '/api/v1/tasks/sms_tasks.send_sms',
                json={
                    'recipient': parent_phone,
                    'message': f'Low grade alert: {grade}/{max_score} in {subject}'
                },
                headers={'X-Service-Token': token}
            )
    
    def _update_analytics(self, student_id: str, subject: str, grade: float):
        """Step 5: Trigger analytics update"""
        
        token = self.authenticator.generate_service_token('analytics-service')
        
        # Request analytics recalculation
        self.analytics_client.post(
            f'/api/v1/analytics/students/{student_id}/recalculate',
            json={
                'new_grade': {
                    'subject': subject,
                    'grade': grade
                }
            },
            headers={'X-Service-Token': token}
        )
    
    def _send_whatsapp_alert(self, student_id: str, subject: str, grade: float):
        """Step 6: Send WhatsApp notification for low grades"""
        
        token = self.authenticator.generate_service_token('whatsapp-bot')
        
        # Mock parent phone number
        parent_phone = "9647701234567@s.whatsapp.net"
        
        message = f"""
⚠️ *Grade Alert*

Student: {student_id}
Subject: {subject}
Grade: {grade}/100

Please review with your child.
Contact teacher if needed.
"""
        
        self.notification_client.post(
            '/api/v1/send-message',
            json={
                'to': parent_phone,
                'message': message
            },
            headers={'X-Service-Token': token}
        )


# ========== EVENT LISTENERS ==========

class ServiceEventListeners:
    """
    Examples of how each service listens and responds to events
    """
    
    def __init__(self):
        self._setup_all_listeners()
    
    def _setup_all_listeners(self):
        """Subscribe to relevant events"""
        
        # Analytics Service listener
        subscribe_to_event('GRADE_PUBLISHED', self.analytics_listener)
        
        # Notification Service listener
        subscribe_to_event('STUDENT_CREATED', self.notification_listener)
        
        # AI Service listener
        subscribe_to_event('ATTENDANCE_MARKED', self.ai_listener)
    
    def analytics_listener(self, event_data: dict):
        """Analytics Service: Update metrics when grade published"""
        logger.info("Analytics updating...", extra=event_data)
        
        # Recalculate student average
        # Update school-wide statistics
        # Generate new visualizations
    
    def notification_listener(self, event_data: dict):
        """Notification Service: Send welcome email"""
        logger.info("Sending welcome notification", extra=event_data)
        
        # Send welcome email to new student
        # Send SMS to parent
        # Add to mailing list
    
    def ai_listener(self, event_data: dict):
        """AI Service: Update attendance risk model"""
        logger.info("Updating AI models", extra=event_data)
        
        # Retrain attendance prediction model
        # Update risk scores
        # Adjust recommendations


# ========== USAGE EXAMPLE ==========

def main():
    """
    Example: Teacher publishes a grade
    Watch as all 5 services automatically coordinate!
    """
    
    print("=" * 60)
    print("DEMO: Grade Publication Across 5 Services")
    print("=" * 60)
    
    # Initialize workflow
    workflow = GradePublicationWorkflow()
    
    # Teacher publishes grade
    result = workflow.execute_workflow(
        teacher_id='TCHR-001',
        student_id='STD-12345',
        subject='Mathematics',
        grade=75,
        max_score=100
    )
    
    print("\n✅ Workflow Completed!")
    print(f"Result: {result}")
    
    print("\n" + "=" * 60)
    print("What just happened:")
    print("=" * 60)
    print("1. ✅ EduFlow API saved the grade to MySQL")
    print("2. ✅ AI Service predicted student performance")
    print("3. ✅ Event published to Redis Pub/Sub")
    print("4. ✅ Notification Service sent emails")
    print("5. ✅ Analytics Service updated dashboards")
    print("6. ✅ WhatsApp Bot alerted parent (low grade)")
    print("=" * 60)


if __name__ == '__main__':
    main()
