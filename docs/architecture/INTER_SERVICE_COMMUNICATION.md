# Inter-Service Communication Guide

## Overview

This guide explains how the 5 EduFlow services communicate with each other using multiple patterns:

1. **Synchronous HTTP/REST** - Direct API calls
2. **Asynchronous Events** - Redis Pub/Sub messaging
3. **Circuit Breaker Pattern** - Fault tolerance
4. **Service Authentication** - Secure communication

---

## Architecture

```
┌─────────────────────────────────────────────────────┐
│              Nginx API Gateway                       │
│         Routes requests to services                 │
└──────────┬──────────────────────────────────────────┘
           │
    ┌──────▼────────┐
    │  Service Mesh │
    │  (Internal)   │
    └──────┬────────┘
           │
    ┌──────▼──────────────────────────────────┐
    │                                         │
┌───▼────┐  ┌────────┐  ┌──────────┐  ┌─────▼─────┐
│EduFlow │  │   AI   │  │ WhatsApp │  │Analytics  │
│  API   │◄─┤Service │  │   Bot    │  │  Service  │
│        │─►│        │◄─┤          │◄─┤           │
└───┬────┘  └────────┘  └──────────┘  └───────────┘
    │                                           
    │         ┌──────────────────┐              
    └────────►│  Notification    │
              │     Service      │
              │    (Celery)      │
              └──────────────────┘
                    
           ┌─────────────────┐
           │   Redis Pub/Sub │
           │   (Event Bus)   │
           └─────────────────┘
```

---

## Communication Patterns

### Pattern 1: Synchronous HTTP Calls

**Use Case**: When you need immediate response

#### Example: AI Service → EduFlow API

```python
# In AI Service
from common.http_client import ServiceHTTPClient

class StudentDataFetcher:
    def __init__(self):
        self.client = ServiceHTTPClient(
            base_url='http://eduflo-api:8000',
            service_token=os.getenv('EDUFLO_API_TOKEN')
        )
    
    def get_student_history(self, student_id: str):
        """Fetch student historical data"""
        response = self.client.get(f'/api/students/{student_id}/history')
        return response.json()
```

#### Implementation Details:

1. **Service Discovery**: Use environment variables
   ```bash
   EDUFLO_API_URL=http://eduflo-api:8000
   AI_SERVICE_URL=http://ai-service:8001
   ```

2. **Retry Logic**: Automatic retries on failure
   ```python
   # Built into ServiceHTTPClient
   # Retries: 3 times with exponential backoff
   ```

3. **Timeout**: Prevent hanging requests
   ```python
   timeout=30  # seconds
   ```

---

### Pattern 2: Asynchronous Event Messaging

**Use Case**: Fire-and-forget, event-driven architecture

#### Example: Publishing Events

```python
# In EduFlow API - when grade is published
from event_bus.pubsub import publish_event

def publish_grade(student_id: str, subject: str, grade: float):
    # ... save grade to database ...
    
    # Publish event
    publish_event('GRADE_PUBLISHED', {
        'student_id': student_id,
        'subject': subject,
        'grade': grade,
        'timestamp': datetime.utcnow().isoformat()
    })
```

#### Example: Subscribing to Events

```python
# In Notification Service
from event_bus.pubsub import subscribe_to_event

def handle_grade_published(data):
    """Send notification when grade is published"""
    student_id = data['student_id']
    
    # Fetch student email
    student_data = get_student_info(student_id)
    
    # Send email notification
    send_email.delay(
        recipient=student_data['email'],
        subject='New Grade Published',
        body=f"Your grade in {data['subject']} is {data['grade']}"
    )

# Subscribe to event
subscribe_to_event('GRADE_PUBLISHED', handle_grade_published)
```

#### Available Event Types:

```python
EVENTS = {
    'STUDENT_CREATED': 'student.created',
    'STUDENT_UPDATED': 'student.updated',
    'GRADE_PUBLISHED': 'grade.published',
    'ATTENDANCE_MARKED': 'attendance.marked',
    'TEACHER_ASSIGNED': 'teacher.assigned',
    'NOTIFICATION_SENT': 'notification.sent',
}
```

---

### Pattern 3: Circuit Breaker

**Use Case**: Prevent cascade failures when service is down

#### Example Usage:

```python
from common.http_client import CircuitBreaker

class SafeAPICaller:
    def __init__(self):
        self.circuit_breaker = CircuitBreaker(
            failure_threshold=5,      # Open after 5 failures
            recovery_timeout=60       # Try again after 60 seconds
        )
        self.client = ServiceHTTPClient('http://ai-service:8001')
    
    def get_prediction(self, data):
        """Call AI service with circuit breaker protection"""
        try:
            return self.circuit_breaker.call(
                self.client.post,
                '/api/v1/predictions/student-performance',
                json=data
            )
        except Exception as e:
            # Circuit is OPEN or request failed
            logger.error(f"AI service unavailable: {e}")
            
            # Fallback logic
            return self._fallback_prediction(data)
    
    def _fallback_prediction(self, data):
        """Return cached or default prediction"""
        return {'status': 'unavailable', 'message': 'Try again later'}
```

#### Circuit Breaker States:

1. **CLOSED** (Normal): Requests flow normally
2. **OPEN** (Failure): Requests blocked, return fallback
3. **HALF_OPEN** (Testing): Allow one test request

---

### Pattern 4: Service Authentication

**Use Case**: Secure inter-service communication

#### Setup:

All services share a secret key in `.env`:
```bash
SERVICE_SHARED_SECRET=your_32_character_random_string
```

#### Generating Token:

```python
from common.auth import get_authenticator

# In calling service
authenticator = get_authenticator('ai-service')

# Generate JWT token
token = authenticator.generate_service_token(
    target_service='eduflo-api',
    validity_hours=24
)
```

#### Verifying Token:

```python
# In receiving service (Flask route)
from common.auth import require_service_auth

@app.route('/api/internal/data', methods=['POST'])
@require_service_auth(service_name='eduflo-api')
def receive_data():
    # Token verified automatically by decorator
    data = request.json
    return jsonify({'status': 'success'})
```

#### Request Signing (HMAC):

```python
# Sign request
signature = authenticator.sign_request(
    method='POST',
    path='/api/v1/predictions',
    body=request_body
)

# Include in header
headers = {
    'X-Request-Signature': signature,
    'X-Service-Token': token
}
```

---

## Complete Integration Examples

### Example 1: WhatsApp Bot → Analytics Service → EduFlow API

```python
# WhatsApp Bot needs student analytics
from common.http_client import ServiceHTTPClient
from common.auth import get_authenticator

class WhatsAppAnalyticsHandler:
    def __init__(self):
        self.analytics_client = ServiceHTTPClient(
            base_url='http://analytics-service:8002',
            service_token=os.getenv('ANALYTICS_SERVICE_TOKEN')
        )
        self.authenticator = get_authenticator('whatsapp-bot')
    
    async def get_student_report(self, student_id: str, phone_number: str):
        """Get student analytics and send via WhatsApp"""
        
        # 1. Call Analytics Service
        token = self.authenticator.generate_service_token('analytics-service')
        response = self.analytics_client.get(
            f'/api/v1/analytics/students/{student_id}',
            headers={'X-Service-Token': token}
        )
        
        if response.status_code == 200:
            analytics = response.json()
            
            # 2. Format message
            message = self._format_analytics_message(analytics)
            
            # 3. Send via WhatsApp
            await send_whatsapp_message(phone_number, message)
            
            return {'success': True}
        
        return {'success': False, 'error': 'Analytics unavailable'}
    
    def _format_analytics_message(self, analytics: dict) -> str:
        """Format analytics as WhatsApp message"""
        return f"""
📊 *Student Report*

Name: {analytics.get('student_name')}
Average: {analytics.get('average_grade')}%
Trend: {analytics.get('trend')}

Strengths:
{', '.join(analytics.get('strengths', []))}

Keep up the good work! 💪
"""
```

### Example 2: EduFlow API → AI Service → Notification Service

```python
# After teacher publishes grade, trigger AI analysis and notifications
from common.integration_examples import AIServiceClient, NotificationClient

class GradePublishHandler:
    def __init__(self):
        self.ai_client = AIServiceClient()
        self.notification_client = NotificationClient()
    
    def publish_grade_and_notify(self, student_id: str, grade_data: dict):
        """
        1. Save grade
        2. Get AI prediction
        3. Send notifications
        4. Publish analytics event
        """
        
        # Step 1: Save grade to database
        self._save_grade(student_id, grade_data)
        
        # Step 2: Get AI performance prediction
        prediction = self.ai_client.predict_student_performance({
            'student_id': student_id,
            'historical_grades': self._get_student_grades(student_id),
            'new_grade': grade_data
        })
        
        # Step 3: Send email to parent
        parent_email = self._get_parent_email(student_id)
        self.notification_client.send_email(
            recipient=parent_email,
            subject='New Grade Published',
            body=f"Your child received {grade_data['grade']}/100 in {grade_data['subject']}"
        )
        
        # Step 4: Send SMS alert (if grade is low)
        if grade_data['grade'] < 50:
            self.notification_client.send_sms(
                phone_number=self._get_parent_phone(student_id),
                message=f"Alert: Low grade alert for {grade_data['subject']}"
            )
        
        # Step 5: Publish event for other services
        from event_bus.pubsub import publish_event
        publish_event('GRADE_PUBLISHED', {
            'student_id': student_id,
            'grade': grade_data['grade'],
            'prediction': prediction
        })
        
        return {'success': True, 'prediction': prediction}
```

### Example 3: Analytics Service Listening to Events

```python
# Analytics Service subscribes to events for real-time updates
from event_bus.pubsub import get_event_bus

class AnalyticsEventListener:
    def __init__(self):
        self.event_bus = get_event_bus()
        self._setup_listeners()
    
    def _setup_listeners(self):
        """Subscribe to relevant events"""
        
        # Listen to grade events
        self.event_bus.subscribe('grade.events', self._handle_grade_event)
        
        # Listen to attendance events
        self.event_bus.subscribe('attendance.events', self._handle_attendance_event)
    
    def _handle_grade_event(self, event_data: dict):
        """Update analytics when grade is published"""
        student_id = event_data['student_id']
        grade = event_data['grade']
        
        # Update student analytics cache
        self._update_student_analytics(student_id, grade)
        
        # Recalculate school-wide metrics
        self._update_school_metrics()
        
        logger.info(f"Analytics updated for student {student_id}")
    
    def _handle_attendance_event(self, event_data: dict):
        """Update analytics when attendance is marked"""
        # Similar implementation
        pass
    
    def start_listening(self):
        """Start event listener (run in background thread)"""
        self.event_bus.start_listening(blocking=False)
```

---

## Best Practices

### 1. Error Handling

```python
try:
    response = client.post('/api/endpoint', json=data)
    response.raise_for_status()
    return response.json()
except requests.exceptions.Timeout:
    logger.error("Request timed out")
    return fallback_value()
except requests.exceptions.ConnectionError:
    logger.error("Service unreachable")
    return cached_value()
except Exception as e:
    logger.error(f"Unexpected error: {e}")
    return error_response()
```

### 2. Logging

```python
from common.logging_config import get_logger

logger = get_logger('my-service')

# Log all inter-service calls
logger.info('Calling AI service', extra={
    'endpoint': '/predictions',
    'student_id': student_id,
    'correlation_id': request_id
})
```

### 3. Rate Limiting

```python
# Prevent overwhelming other services
from common.http_client import ServiceHTTPClient

client = ServiceHTTPClient(
    base_url='http://ai-service:8001',
    max_requests_per_second=10  # Custom parameter
)
```

### 4. Caching

```python
# Cache frequently accessed data
from functools import lru_cache

@lru_cache(maxsize=100)
def get_student_data_cached(student_id: str):
    return eduflo_client.get_student_data(student_id)
```

---

## Testing Inter-Service Communication

### Unit Test with Mocks

```python
import unittest
from unittest.mock import Mock, patch

class TestAIServiceClient(unittest.TestCase):
    
    @patch('common.http_client.ServiceHTTPClient')
    def test_get_prediction(self, mock_client):
        # Mock response
        mock_response = Mock()
        mock_response.status_code = 200
        mock_response.json.return_value = {'risk_score': 0.25}
        
        mock_client.return_value.post.return_value = mock_response
        
        # Test
        client = AIServiceClient()
        result = client.predict_student_performance({...})
        
        assert result['risk_score'] == 0.25
```

### Integration Test

```python
def test_full_workflow():
    """Test complete workflow across services"""
    
    # 1. Create student via EduFlow API
    student = create_test_student()
    
    # 2. Get AI prediction
    prediction = ai_client.predict_student_performance(student)
    assert 'risk_score' in prediction
    
    # 3. Verify notification queued
    assert notification_sent()
    
    # 4. Check analytics updated
    analytics = analytics_client.get_student_analytics(student['id'])
    assert analytics is not None
```

---

## Troubleshooting

### Issue: Service Not Reachable

```bash
# Check if service is running
docker-compose ps

# Check network connectivity
docker-compose exec ai-service ping eduflo-api

# Check logs
docker-compose logs ai-service
```

### Issue: Authentication Failed

```bash
# Verify tokens match in .env
# EDUFLO_API_TOKEN should be same in all services

# Regenerate tokens
python -c "import secrets; print(secrets.token_hex(32))"
```

### Issue: High Latency

```python
# Add timing logs
import time

start = time.time()
response = client.post('/api/endpoint')
elapsed = time.time() - start

logger.info(f"Request took {elapsed:.2f}s")
```

---

## Performance Optimization

### 1. Connection Pooling

```python
# Already implemented in ServiceHTTPClient
session = requests.Session()
session.mount('http://', HTTPAdapter(pool_connections=10, pool_maxsize=20))
```

### 2. Async Calls

```python
# For non-blocking execution
import asyncio
import aiohttp

async def call_multiple_services():
    async with aiohttp.ClientSession() as session:
        tasks = [
            fetch_ai_prediction(session),
            fetch_analytics(session),
            fetch_student_data(session)
        ]
        results = await asyncio.gather(*tasks)
    return results
```

### 3. Batch Requests

```python
# Instead of multiple calls, batch them
response = client.post('/api/v1/batch-predictions', json={
    'students': [student1, student2, student3]
})
```

---

## Security Considerations

1. ✅ Always use HTTPS in production
2. ✅ Rotate service tokens regularly
3. ✅ Implement request signing
4. ✅ Validate incoming requests
5. ✅ Rate limit external APIs
6. ✅ Log all authentication failures
7. ✅ Use circuit breakers for fault tolerance
8. ✅ Encrypt sensitive data in transit

---

## Next Steps

1. ✅ Review integration examples
2. ✅ Implement service clients in your code
3. ✅ Set up event listeners
4. ✅ Test inter-service communication
5. ✅ Monitor performance and errors

---

*For more details, see:*
- `services/common/http_client.py` - HTTP client implementation
- `services/common/auth.py` - Authentication module
- `services/event-bus/pubsub.py` - Event bus implementation
- `MULTISERVICE_DEPLOYMENT.md` - Full deployment guide
