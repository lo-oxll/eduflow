"""
WhatsApp Integration Routes for EduFlow API
Provides endpoints for WhatsApp messaging and webhooks
"""

from flask import Blueprint, request, jsonify, g
from functools import wraps
import os
from datetime import datetime

# Import notification service
try:
    from services.whatsapp_bot.src.notifications.whatsapp_service import (
        get_whatsapp_notification_service,
        check_whatsapp_status
    )
    WHATSAPP_AVAILABLE = True
except ImportError:
    WHATSAPP_AVAILABLE = False


whatsapp_bp = Blueprint('whatsapp', __name__, url_prefix='/api/whatsapp')


def require_whatsapp_enabled(f):
    """Decorator to check if WhatsApp is enabled"""
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if not WHATSAPP_AVAILABLE:
            return jsonify({
                'success': False,
                'error': 'WhatsApp service not available',
                'error_ar': 'خدمة واتساب غير متوفرة'
            }), 503
        
        enabled = os.getenv('WHATSAPP_NOTIFICATIONS_ENABLED', 'true').lower() == 'true'
        if not enabled:
            return jsonify({
                'success': False,
                'error': 'WhatsApp notifications are disabled',
                'error_ar': 'إشعارات واتساب معطلة'
            }), 503
        
        return f(*args, **kwargs)
    return decorated_function


def validate_service_token(f):
    """Decorator to validate service-to-service authentication (fail-closed)"""
    @wraps(f)
    def decorated_function(*args, **kwargs):
        import hmac
        token = request.headers.get('X-Service-Token', '')
        expected_token = os.getenv('WHATSAPP_SERVICE_TOKEN', '')

        if not expected_token:
            return jsonify({
                'success': False,
                'error': 'WhatsApp service token not configured',
                'error_ar': 'رمز خدمة واتساب غير مُعد'
            }), 503

        if not hmac.compare_digest(token, expected_token):
            return jsonify({
                'success': False,
                'error': 'Invalid service token',
                'error_ar': 'رمز الخدمة غير صحيح'
            }), 401
        
        return f(*args, **kwargs)
    return decorated_function


@whatsapp_bp.route('/health', methods=['GET'])
def health_check():
    """WhatsApp service health check"""
    try:
        status = check_whatsapp_status()
        return jsonify({
            'success': True,
            'status': 'healthy',
            'service': 'whatsapp-integration',
            'data': status
        })
    except Exception as e:
        return jsonify({
            'success': False,
            'status': 'unhealthy',
            'error': str(e)
        }), 500


@whatsapp_bp.route('/status', methods=['GET'])
@require_whatsapp_enabled
def connection_status():
    """Get WhatsApp connection status"""
    try:
        status = check_whatsapp_status()
        return jsonify({
            'success': True,
            'connected': status['connection'].get('connected', False),
            'state': status['connection'].get('state', 'unknown'),
            'enabled': status['enabled'],
            'health': status['health']
        })
    except Exception as e:
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500


@whatsapp_bp.route('/send-grade-notification', methods=['POST'])
@require_whatsapp_enabled
@validate_service_token
def send_grade_notification():
    """
    Send grade notification via WhatsApp
    
    Request JSON:
    {
        "student_phone": "+9647701234567",
        "student_name": "Ahmed Mohammed",
        "subject": "Mathematics",
        "grade": 95.5,
        "max_grade": 100,
        "teacher_name": "Mr. Ali Hassan",
        "language": "en"  // optional, defaults to system default
    }
    """
    try:
        data = request.get_json()
        
        # Validate required fields
        required = ['student_phone', 'student_name', 'subject', 'grade', 'max_grade', 'teacher_name']
        missing = [field for field in required if field not in data]
        
        if missing:
            return jsonify({
                'success': False,
                'error': f'Missing required fields: {", ".join(missing)}',
                'error_ar': f'حقول مطلوبة مفقودة: {", ".join(missing)}'
            }), 400
        
        # Get notification service
        service = get_whatsapp_notification_service()
        
        # Send notification
        result = service.send_grade_notification(
            student_phone=data['student_phone'],
            student_name=data['student_name'],
            subject=data['subject'],
            grade=float(data['grade']),
            max_grade=float(data['max_grade']),
            teacher_name=data['teacher_name'],
            language=data.get('language')
        )
        
        if result['success']:
            return jsonify({
                'success': True,
                'message': 'Grade notification sent successfully',
                'message_ar': 'تم إرسال إشعار الدرجة بنجاح',
                'data': result
            })
        else:
            return jsonify({
                'success': False,
                'error': result.get('error', 'Failed to send notification'),
                'error_ar': result.get('error', 'فشل إرسال الإشعار')
            }), 500
            
    except Exception as e:
        return jsonify({
            'success': False,
            'error': str(e),
            'error_ar': str(e)
        }), 500


@whatsapp_bp.route('/send-attendance-alert', methods=['POST'])
@require_whatsapp_enabled
@validate_service_token
def send_attendance_alert():
    """
    Send attendance alert via WhatsApp
    
    Request JSON:
    {
        "parent_phone": "+9647701234567",
        "student_name": "Fatima Ahmed",
        "absence_count": 5,
        "total_days": 30,
        "school_name": "Baghdad International School",
        "language": "ar"
    }
    """
    try:
        data = request.get_json()
        
        # Validate required fields
        required = ['parent_phone', 'student_name', 'absence_count', 'total_days', 'school_name']
        missing = [field for field in required if field not in data]
        
        if missing:
            return jsonify({
                'success': False,
                'error': f'Missing required fields: {", ".join(missing)}',
                'error_ar': f'حقول مطلوبة مفقودة: {", ".join(missing)}'
            }), 400
        
        service = get_whatsapp_notification_service()
        
        result = service.send_attendance_alert(
            parent_phone=data['parent_phone'],
            student_name=data['student_name'],
            absence_count=int(data['absence_count']),
            total_days=int(data['total_days']),
            school_name=data['school_name'],
            language=data.get('language')
        )
        
        if result['success']:
            return jsonify({
                'success': True,
                'message': 'Attendance alert sent successfully',
                'message_ar': 'تم إرسال تنبيه الحضور بنجاح',
                'data': result
            })
        else:
            return jsonify({
                'success': False,
                'error': result.get('error', 'Failed to send alert'),
                'error_ar': result.get('error', 'فشل إرسال التنبيه')
            }), 500
            
    except Exception as e:
        return jsonify({
            'success': False,
            'error': str(e),
            'error_ar': str(e)
        }), 500


@whatsapp_bp.route('/send-assignment-reminder', methods=['POST'])
@require_whatsapp_enabled
@validate_service_token
def send_assignment_reminder():
    """
    Send assignment reminder via WhatsApp
    
    Request JSON:
    {
        "student_phone": "+9647701234567",
        "student_name": "Omar Khalid",
        "assignment_title": "Chapter 5 Problems",
        "subject": "Physics",
        "due_date": "2024-01-15",
        "teacher_name": "Dr. Sarah Mahmood",
        "language": "en"
    }
    """
    try:
        data = request.get_json()
        
        # Validate required fields
        required = ['student_phone', 'student_name', 'assignment_title', 'subject', 'due_date', 'teacher_name']
        missing = [field for field in required if field not in data]
        
        if missing:
            return jsonify({
                'success': False,
                'error': f'Missing required fields: {", ".join(missing)}',
                'error_ar': f'حقول مطلوبة مفقودة: {", ".join(missing)}'
            }), 400
        
        # Parse due date
        due_date = datetime.strptime(data['due_date'], '%Y-%m-%d')
        
        service = get_whatsapp_notification_service()
        
        result = service.send_assignment_reminder(
            student_phone=data['student_phone'],
            student_name=data['student_name'],
            assignment_title=data['assignment_title'],
            subject=data['subject'],
            due_date=due_date,
            teacher_name=data['teacher_name'],
            language=data.get('language')
        )
        
        if result['success']:
            return jsonify({
                'success': True,
                'message': 'Assignment reminder sent successfully',
                'message_ar': 'تم إرسال تذكير الواجب بنجاح',
                'data': result
            })
        else:
            return jsonify({
                'success': False,
                'error': result.get('error', 'Failed to send reminder'),
                'error_ar': result.get('error', 'فشل إرسال التذكير')
            }), 500
            
    except Exception as e:
        return jsonify({
            'success': False,
            'error': str(e),
            'error_ar': str(e)
        }), 500


@whatsapp_bp.route('/send-announcement', methods=['POST'])
@require_whatsapp_enabled
@validate_service_token
def send_announcement():
    """
    Send school announcement via WhatsApp
    
    Request JSON:
    {
        "recipients": ["+9647701234567", "+9647709876543"],
        "title": "School Closure Notice",
        "content": "School will be closed tomorrow due to weather conditions.",
        "sender": "School Administration",
        "priority": "high",
        "language": "en"
    }
    """
    try:
        data = request.get_json()
        
        # Validate required fields
        required = ['recipients', 'title', 'content', 'sender']
        missing = [field for field in required if field not in data]
        
        if missing:
            return jsonify({
                'success': False,
                'error': f'Missing required fields: {", ".join(missing)}',
                'error_ar': f'حقول مطلوبة مفقودة: {", ".join(missing)}'
            }), 400
        
        if not isinstance(data['recipients'], list) or len(data['recipients']) == 0:
            return jsonify({
                'success': False,
                'error': 'Recipients must be a non-empty list',
                'error_ar': 'يجب أن يكون المستلمون قائمة غير فارغة'
            }), 400
        
        service = get_whatsapp_notification_service()
        
        result = service.send_school_announcement(
            recipients=data['recipients'],
            title=data['title'],
            content=data['content'],
            sender=data['sender'],
            priority=data.get('priority', 'normal'),
            language=data.get('language')
        )
        
        if result['success']:
            return jsonify({
                'success': True,
                'message': f'Announcement sent to {result["successful"]} recipients',
                'message_ar': f'تم إرسال الإعلان إلى {result["successful"]} مستلم',
                'data': result
            })
        else:
            return jsonify({
                'success': False,
                'error': result.get('error', 'Failed to send announcement'),
                'error_ar': result.get('error', 'فشل إرسال الإعلان')
            }), 500
            
    except Exception as e:
        return jsonify({
            'success': False,
            'error': str(e),
            'error_ar': str(e)
        }), 500


@whatsapp_bp.route('/test-message', methods=['POST'])
@require_whatsapp_enabled
@validate_service_token
def send_test_message():
    """
    Send test WhatsApp message
    
    Request JSON:
    {
        "phone": "+9647701234567",
        "message": "Test message from EduFlow"
    }
    """
    try:
        data = request.get_json()
        
        if 'phone' not in data or 'message' not in data:
            return jsonify({
                'success': False,
                'error': 'Missing phone or message',
                'error_ar': 'الرقم أو الرسالة مفقود'
            }), 400
        
        client = get_whatsapp_notification_service().client
        
        result = client.send_message(data['phone'], data['message'])
        
        if result['success']:
            return jsonify({
                'success': True,
                'message': 'Test message sent successfully',
                'message_ar': 'تم إرسال الرسالة التجريبية بنجاح',
                'data': result
            })
        else:
            return jsonify({
                'success': False,
                'error': result.get('error', 'Failed to send test message'),
                'error_ar': result.get('error', 'فشل إرسال الرسالة التجريبية')
            }), 500
            
    except Exception as e:
        return jsonify({
            'success': False,
            'error': str(e),
            'error_ar': str(e)
        }), 500


# Register blueprint in main app
def register_whatsapp_routes(app):
    """Register WhatsApp routes with the main Flask app"""
    if WHATSAPP_AVAILABLE:
        app.register_blueprint(whatsapp_bp)
        print("✓ WhatsApp routes registered")
    else:
        print("⚠ WhatsApp service not available, skipping routes")
