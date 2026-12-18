"""
SMS Notification Tasks
Celery tasks for sending SMS notifications
"""

from celery_app import celery_app


@celery_app.task(bind=True, max_retries=3)
def send_sms(self, recipient: str, message: str):
    """
    Send SMS notification
    
    Args:
        recipient: Phone number
        message: SMS text
    
    Returns:
        Task result with status
    """
    try:
        # TODO: Integrate with Twilio or SMS provider
        print(f"Sending SMS to {recipient}")
        print(f"Message: {message[:100]}...")
        
        return {
            'status': 'success',
            'recipient': recipient,
            'message_id': f'sms_{id(recipient)}'
        }
    
    except Exception as e:
        raise self.retry(exc=e, countdown=60)


@celery_app.task(bind=True, max_retries=3)
def send_attendance_alert(self, parent_phone: str, student_name: str):
    """Send attendance alert to parent"""
    message = f"Alert: {student_name} was absent from school today."
    return send_sms.delay(parent_phone, message)
