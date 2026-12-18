"""
Event Bus using Redis Pub/Sub
Enables asynchronous event-driven communication between services
"""

import redis
import json
from typing import Callable, Dict, Any, Optional
from datetime import datetime
import threading
import os


class EventBus:
    """
    Event bus implementation using Redis Pub/Sub for inter-service messaging
    """
    
    def __init__(self, redis_url: Optional[str] = None):
        """
        Initialize event bus
        
        Args:
            redis_url: Redis connection URL (default: from environment)
        """
        redis_url = redis_url or os.getenv('REDIS_URL', 'redis://localhost:6379')
        
        # Parse password from URL if present
        self.redis = redis.from_url(redis_url)
        self.pubsub = self.redis.pubsub()
        self._listeners: Dict[str, list] = {}
        self._running = False
        self._listener_thread: Optional[threading.Thread] = None
    
    def publish(self, channel: str, event_type: str, data: Dict[str, Any]):
        """
        Publish an event to a channel
        
        Args:
            channel: Channel name (e.g., 'student.events')
            event_type: Type of event (e.g., 'STUDENT_CREATED')
            data: Event payload
        """
        message = {
            'event_type': event_type,
            'timestamp': datetime.utcnow().isoformat(),
            'data': data
        }
        
        self.redis.publish(channel, json.dumps(message))
    
    def subscribe(self, channel: str, callback: Callable[[Dict[str, Any]], None]):
        """
        Subscribe to events on a channel
        
        Args:
            channel: Channel name
            callback: Function to call when event received
        """
        if channel not in self._listeners:
            self._listeners[channel] = []
        
        self._listeners[channel].append(callback)
        self.pubsub.subscribe(channel)
    
    def unsubscribe(self, channel: str, callback: Optional[Callable] = None):
        """
        Unsubscribe from channel events
        
        Args:
            channel: Channel name
            callback: Specific callback to remove (or all if None)
        """
        if channel in self._listeners:
            if callback:
                self._listeners[channel].remove(callback)
            else:
                del self._listeners[channel]
            
            if not self._listeners[channel]:
                self.pubsub.unsubscribe(channel)
    
    def start_listening(self, blocking: bool = False):
        """
        Start listening for events
        
        Args:
            blocking: If True, block current thread (for single-threaded apps)
        """
        if blocking:
            self._listen_blocking()
        else:
            self._start_listener_thread()
    
    def _listen_blocking(self):
        """Blocking listener for single-threaded applications"""
        self._running = True
        
        while self._running:
            message = self.pubsub.get_message(timeout=1.0)
            if message and message['type'] == 'message':
                self._process_message(message)
    
    def _start_listener_thread(self):
        """Start listener in background thread"""
        self._running = True
        self._listener_thread = threading.Thread(target=self._listen_blocking, daemon=True)
        self._listener_thread.start()
    
    def stop_listening(self):
        """Stop listening for events"""
        self._running = False
        if self._listener_thread:
            self._listener_thread.join(timeout=2.0)
        self.pubsub.close()
    
    def _process_message(self, message: dict):
        """
        Process incoming message
        
        Args:
            message: Redis pub/sub message
        """
        try:
            channel = message['channel']
            if isinstance(channel, bytes):
                channel = channel.decode('utf-8')
            
            data = json.loads(message['data'])
            
            # Call registered callbacks
            if channel in self._listeners:
                for callback in self._listeners[channel]:
                    callback(data)
        
        except Exception as e:
            print(f"Error processing message: {str(e)}")
    
    def close(self):
        """Close event bus connections"""
        self.stop_listening()
        self.redis.close()


# Event type constants
EVENTS = {
    'STUDENT_CREATED': 'student.created',
    'STUDENT_UPDATED': 'student.updated',
    'STUDENT_DELETED': 'student.deleted',
    'GRADE_PUBLISHED': 'grade.published',
    'GRADE_UPDATED': 'grade.updated',
    'ATTENDANCE_MARKED': 'attendance.marked',
    'TEACHER_ASSIGNED': 'teacher.assigned',
    'NOTIFICATION_SENT': 'notification.sent',
    'AI_PREDICTION_COMPLETED': 'ai.prediction.completed',
    'ANALYTICS_REPORT_GENERATED': 'analytics.report.generated',
}


# Global event bus instance
event_bus: Optional[EventBus] = None


def get_event_bus(redis_url: Optional[str] = None) -> EventBus:
    """Get or create global event bus instance"""
    global event_bus
    if event_bus is None:
        event_bus = EventBus(redis_url)
    return event_bus


def publish_event(event_type: str, data: Dict[str, Any], channel: str = 'eduflo.events'):
    """
    Convenience function to publish events
    
    Args:
        event_type: Type of event
        data: Event data
        channel: Channel name (default: 'eduflo.events')
    """
    bus = get_event_bus()
    bus.publish(channel, event_type, data)


def subscribe_to_event(
    event_type: str,
    callback: Callable[[Dict[str, Any]], None],
    channel: str = 'eduflo.events'
):
    """
    Convenience function to subscribe to specific event types
    
    Args:
        event_type: Event type to listen for
        callback: Callback function
        channel: Channel name
    """
    def filter_callback(message):
        if message.get('event_type') == event_type:
            callback(message.get('data', {}))
    
    bus = get_event_bus()
    bus.subscribe(channel, filter_callback)
