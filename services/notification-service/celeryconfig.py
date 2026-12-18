"""
Celery Configuration
Settings for Celery worker and scheduler
"""

# Broker settings (Redis)
broker_url = 'redis://localhost:6379/0'

# Backend storage
result_backend = 'redis://localhost:6379/0'

# Task serialization
task_serializer = 'json'
result_serializer = 'json'
accept_content = ['json']

# Timezone
timezone = 'Asia/Baghdad'
enable_utc = True

# Task routing
task_routes = {
    'tasks.email_tasks.*': {'queue': 'email'},
    'tasks.sms_tasks.*': {'queue': 'sms'},
    'tasks.push_tasks.*': {'queue': 'push'},
}

# Worker settings
worker_prefetch_multiplier = 4
worker_max_tasks_per_child = 1000
task_acks_late = True
task_reject_on_worker_lost = True

# Rate limiting
task_annotations = {
    'tasks.email_tasks.send_email': {'rate_limit': '10/m'},
    'tasks.sms_tasks.send_sms': {'rate_limit': '5/m'},
}

# Retries
task_default_retry_delay = 60
task_max_retries = 3
