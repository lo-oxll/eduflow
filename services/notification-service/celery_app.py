"""
EduFlow Notification Service
Celery-based task queue for handling notifications and background jobs
"""

from celery import Celery
from celery.schedules import crontab
import os

# Initialize Celery application
celery_app = Celery(
    'notification_service',
    broker=os.getenv('CELERY_BROKER_URL', 'redis://localhost:6379/0'),
    backend=os.getenv('CELERY_RESULT_BACKEND', 'redis://localhost:6379/0')
)

# Load configuration from celeryconfig.py
celery_app.config_from_object('celeryconfig')

# Import tasks to register them
from tasks import email_tasks, sms_tasks, push_tasks


# Scheduled tasks (Celery Beat)
celery_app.conf.beat_schedule = {
    'daily-attendance-summary': {
        'task': 'tasks.email_tasks.send_daily_attendance_summary',
        'schedule': crontab(hour=16, minute=0),
    },
    'weekly-grade-report': {
        'task': 'tasks.email_tasks.send_weekly_grade_report',
        'schedule': crontab(hour=18, minute=0, day_of_week=5),  # Friday
    },
    'assignment-reminders': {
        'task': 'tasks.email_tasks.send_assignment_reminders',
        'schedule': crontab(hour=8, minute=0),
    },
}

celery_app.conf.timezone = os.getenv('TZ', 'Asia/Baghdad')


@celery_app.task(bind=True)
def test_task(self):
    """Test task for verifying Celery setup"""
    return {'status': 'success', 'message': 'Notification service is working'}


if __name__ == '__main__':
    celery_app.start()
