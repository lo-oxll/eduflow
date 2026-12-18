"""
WhatsApp Notification Service for EduFlow
Handles automatic message sending for various system events
"""

import os
from typing import Dict, List, Optional
from datetime import datetime, timedelta
from services.whatsapp_bot.src.integrations.eduflo_client import get_whatsapp_client
from services.whatsapp_bot.src.utils.message_templates import WhatsAppMessageTemplates


class WhatsAppNotificationService:
    """
    Service for sending automated WhatsApp notifications
    Integrates with EduFlow database and events
    """
    
    def __init__(self):
        """Initialize notification service"""
        self.client = get_whatsapp_client()
        self.templates = WhatsAppMessageTemplates()
        self.enabled = os.getenv('WHATSAPP_NOTIFICATIONS_ENABLED', 'true').lower() == 'true'
        self.default_language = os.getenv('DEFAULT_LANGUAGE', 'en')
    
    def send_grade_notification(
        self,
        student_phone: str,
        student_name: str,
        subject: str,
        grade: float,
        max_grade: float,
        teacher_name: str,
        language: Optional[str] = None
    ) -> Dict:
        """
        Send grade notification to student/parent
        
        Args:
            student_phone: Student/parent phone number
            student_name: Student's name
            subject: Subject name
            grade: Obtained grade
            max_grade: Maximum grade
            teacher_name: Teacher's name
            language: Language override
        
        Returns:
            Send result dictionary
        """
        if not self.enabled:
            return {'success': False, 'error': 'WhatsApp notifications disabled'}
        
        percentage = (grade / max_grade) * 100 if max_grade > 0 else 0
        lang = language or self.default_language
        
        template = self.templates.grade_notification(
            student_name=student_name,
            subject=subject,
            grade=grade,
            max_grade=max_grade,
            percentage=percentage,
            teacher_name=teacher_name,
            language=lang
        )
        
        message = f"{template['message']}\n\n_{template['footer']}_"
        
        return self.client.send_message(student_phone, message, priority='normal')
    
    def send_attendance_alert(
        self,
        parent_phone: str,
        student_name: str,
        absence_count: int,
        total_days: int,
        school_name: str,
        language: Optional[str] = None
    ) -> Dict:
        """
        Send attendance alert to parent
        
        Args:
            parent_phone: Parent's phone number
            student_name: Student's name
            absence_count: Number of absences
            total_days: Total school days
            school_name: School name
            language: Language override
        
        Returns:
            Send result dictionary
        """
        if not self.enabled:
            return {'success': False, 'error': 'WhatsApp notifications disabled'}
        
        attendance_rate = ((total_days - absence_count) / total_days) * 100 if total_days > 0 else 100
        lang = language or self.default_language
        
        template = self.templates.attendance_alert(
            student_name=student_name,
            absence_count=absence_count,
            total_days=total_days,
            attendance_rate=attendance_rate,
            school_name=school_name,
            language=lang
        )
        
        message = f"{template['message']}\n\n_{template['footer']}_"
        
        # High priority if attendance rate is low
        priority = 'high' if attendance_rate < 75 else 'normal'
        
        return self.client.send_message(parent_phone, message, priority=priority)
    
    def send_assignment_reminder(
        self,
        student_phone: str,
        student_name: str,
        assignment_title: str,
        subject: str,
        due_date: datetime,
        teacher_name: str,
        language: Optional[str] = None
    ) -> Dict:
        """
        Send assignment reminder
        
        Args:
            student_phone: Student's phone number
            student_name: Student's name
            assignment_title: Assignment title
            subject: Subject name
            due_date: Due date
            teacher_name: Teacher's name
            language: Language override
        
        Returns:
            Send result dictionary
        """
        if not self.enabled:
            return {'success': False, 'error': 'WhatsApp notifications disabled'}
        
        lang = language or self.default_language
        
        template = self.templates.assignment_reminder(
            student_name=student_name,
            assignment_title=assignment_title,
            subject=subject,
            due_date=due_date,
            teacher_name=teacher_name,
            language=lang
        )
        
        message = f"{template['message']}\n\n_{template['footer']}_"
        
        # Higher priority if due soon
        days_remaining = (due_date - datetime.now()).days
        priority = 'high' if days_remaining <= 2 else 'normal'
        
        return self.client.send_message(student_phone, message, priority=priority)
    
    def send_school_announcement(
        self,
        recipients: List[str],
        title: str,
        content: str,
        sender: str,
        priority: str = 'normal',
        language: Optional[str] = None
    ) -> Dict:
        """
        Send school announcement to multiple recipients
        
        Args:
            recipients: List of phone numbers
            title: Announcement title
            content: Announcement content
            sender: Sender name/title
            priority: Message priority
            language: Language override
        
        Returns:
            Bulk send results
        """
        if not self.enabled:
            return {'success': False, 'error': 'WhatsApp notifications disabled'}
        
        lang = language or self.default_language
        
        template = self.templates.school_announcement(
            title=title,
            content=content,
            sender=sender,
            priority=priority,
            language=lang
        )
        
        message = f"{template['message']}\n\n_{template['footer']}_"
        
        # Prepare batch
        batch = [{'phone': phone, 'message': message} for phone in recipients]
        
        return self.client.send_bulk_messages(batch, batch_size=10)
    
    def send_parent_teacher_meeting_invite(
        self,
        parent_phone: str,
        parent_name: str,
        student_name: str,
        meeting_date: datetime,
        meeting_time: str,
        location: str,
        teacher_name: str,
        language: Optional[str] = None
    ) -> Dict:
        """
        Send parent-teacher meeting invitation
        
        Args:
            parent_phone: Parent's phone number
            parent_name: Parent's name
            student_name: Student's name
            meeting_date: Meeting date
            meeting_time: Meeting time
            location: Meeting location
            teacher_name: Teacher's name
            language: Language override
        
        Returns:
            Send result dictionary
        """
        if not self.enabled:
            return {'success': False, 'error': 'WhatsApp notifications disabled'}
        
        lang = language or self.default_language
        
        template = self.templates.parent_teacher_meeting(
            parent_name=parent_name,
            student_name=student_name,
            meeting_date=meeting_date,
            meeting_time=meeting_time,
            location=location,
            teacher_name=teacher_name,
            language=lang
        )
        
        message = f"{template['message']}\n\n_{template['footer']}_"
        
        return self.client.send_message(parent_phone, message, priority='high')
    
    def send_exam_schedule(
        self,
        student_phone: str,
        student_name: str,
        exam_subject: str,
        exam_date: datetime,
        exam_time: str,
        duration: str,
        location: str,
        language: Optional[str] = None
    ) -> Dict:
        """
        Send exam schedule notification
        
        Args:
            student_phone: Student's phone number
            student_name: Student's name
            exam_subject: Exam subject
            exam_date: Exam date
            exam_time: Exam time
            duration: Exam duration
            location: Exam location
            language: Language override
        
        Returns:
            Send result dictionary
        """
        if not self.enabled:
            return {'success': False, 'error': 'WhatsApp notifications disabled'}
        
        lang = language or self.default_language
        
        template = self.templates.exam_schedule(
            student_name=student_name,
            exam_subject=exam_subject,
            exam_date=exam_date,
            exam_time=exam_time,
            duration=duration,
            location=location,
            language=lang
        )
        
        message = f"{template['message']}\n\n_{template['footer']}_"
        
        return self.client.send_message(student_phone, message, priority='normal')
    
    def check_service_status(self) -> Dict:
        """
        Check WhatsApp service status
        
        Returns:
            Status dictionary
        """
        health = self.client.check_health()
        connection = self.client.get_connection_status()
        
        return {
            'enabled': self.enabled,
            'health': health,
            'connection': connection,
            'default_language': self.default_language,
            'timestamp': datetime.utcnow().isoformat()
        }


# Singleton instance
_notification_service = None


def get_whatsapp_notification_service() -> WhatsAppNotificationService:
    """Get or create notification service singleton"""
    global _notification_service
    if _notification_service is None:
        _notification_service = WhatsAppNotificationService()
    return _notification_service


# Convenience functions
def notify_grade_update(*args, **kwargs) -> Dict:
    """Send grade update notification"""
    service = get_whatsapp_notification_service()
    return service.send_grade_notification(*args, **kwargs)


def notify_attendance_alert(*args, **kwargs) -> Dict:
    """Send attendance alert"""
    service = get_whatsapp_notification_service()
    return service.send_attendance_alert(*args, **kwargs)


def notify_assignment_due(*args, **kwargs) -> Dict:
    """Send assignment reminder"""
    service = get_whatsapp_notification_service()
    return service.send_assignment_reminder(*args, **kwargs)


def notify_school_announcement(*args, **kwargs) -> Dict:
    """Send school announcement"""
    service = get_whatsapp_notification_service()
    return service.send_school_announcement(*args, **kwargs)


def check_whatsapp_status() -> Dict:
    """Check WhatsApp service status"""
    service = get_whatsapp_notification_service()
    return service.check_service_status()
