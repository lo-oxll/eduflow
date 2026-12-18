"""
WhatsApp Integration Test Script
Tests all WhatsApp notification endpoints
"""

import os
import sys
import json
from datetime import datetime, timedelta

# Add parent directory to path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def test_whatsapp_health():
    """Test WhatsApp service health"""
    print("\n🔍 Testing WhatsApp Health Check...")
    
    try:
        from services.whatsapp_bot.src.notifications.whatsapp_service import check_whatsapp_status
        
        status = check_whatsapp_status()
        
        print(f"✓ Enabled: {status['enabled']}")
        print(f"✓ Connection State: {status['connection'].get('state', 'unknown')}")
        print(f"✓ Connected: {status['connection'].get('connected', False)}")
        
        return True
    except Exception as e:
        print(f"✗ Error: {str(e)}")
        return False


def test_send_test_message():
    """Send a test WhatsApp message"""
    print("\n📤 Sending Test Message...")
    
    phone = input("Enter phone number (e.g., +9647701234567): ").strip()
    
    if not phone:
        print("✗ Phone number required")
        return False
    
    try:
        from services.whatsapp_bot.src.integrations.eduflo_client import send_whatsapp_message
        
        result = send_whatsapp_message(
            phone=phone,
            message="🎓 Test message from EduFlow WhatsApp Integration\n\nThis is a test to verify the system is working correctly.",
            priority='normal'
        )
        
        if result['success']:
            print(f"✓ Message sent successfully!")
            print(f"  Message ID: {result.get('message_id')}")
            print(f"  Timestamp: {result.get('timestamp')}")
            return True
        else:
            print(f"✗ Failed to send message")
            print(f"  Error: {result.get('error')}")
            return False
            
    except Exception as e:
        print(f"✗ Error: {str(e)}")
        return False


def test_grade_notification():
    """Test grade notification"""
    print("\n📊 Testing Grade Notification...")
    
    phone = input("Enter phone number: ").strip()
    if not phone:
        print("✗ Phone number required")
        return False
    
    try:
        from services.whatsapp_bot.src.notifications.whatsapp_service import notify_grade_update
        
        result = notify_grade_update(
            student_phone=phone,
            student_name="Test Student",
            subject="Mathematics",
            grade=95.5,
            max_grade=100,
            teacher_name="Mr. Test Teacher",
            language="en"
        )
        
        if result['success']:
            print(f"✓ Grade notification sent!")
            return True
        else:
            print(f"✗ Failed: {result.get('error')}")
            return False
            
    except Exception as e:
        print(f"✗ Error: {str(e)}")
        return False


def test_attendance_alert():
    """Test attendance alert"""
    print("\n⚠️ Testing Attendance Alert...")
    
    phone = input("Enter phone number: ").strip()
    if not phone:
        print("✗ Phone number required")
        return False
    
    try:
        from services.whatsapp_bot.src.notifications.whatsapp_service import notify_attendance_alert
        
        result = notify_attendance_alert(
            parent_phone=phone,
            student_name="Test Student",
            absence_count=5,
            total_days=30,
            school_name="Test School",
            language="en"
        )
        
        if result['success']:
            print(f"✓ Attendance alert sent!")
            return True
        else:
            print(f"✗ Failed: {result.get('error')}")
            return False
            
    except Exception as e:
        print(f"✗ Error: {str(e)}")
        return False


def test_assignment_reminder():
    """Test assignment reminder"""
    print("\n📝 Testing Assignment Reminder...")
    
    phone = input("Enter phone number: ").strip()
    if not phone:
        print("✗ Phone number required")
        return False
    
    try:
        from services.whatsapp_bot.src.notifications.whatsapp_service import notify_assignment_due
        
        due_date = datetime.now() + timedelta(days=3)
        
        result = notify_assignment_due(
            student_phone=phone,
            student_name="Test Student",
            assignment_title="Chapter 5 Problems",
            subject="Physics",
            due_date=due_date,
            teacher_name="Dr. Test Teacher",
            language="en"
        )
        
        if result['success']:
            print(f"✓ Assignment reminder sent!")
            return True
        else:
            print(f"✗ Failed: {result.get('error')}")
            return False
            
    except Exception as e:
        print(f"✗ Error: {str(e)}")
        return False


def test_announcement():
    """Test school announcement"""
    print("\n📢 Testing School Announcement...")
    
    phones_input = input("Enter phone numbers (comma-separated): ").strip()
    if not phones_input:
        print("✗ At least one phone number required")
        return False
    
    phones = [p.strip() for p in phones_input.split(',')]
    
    try:
        from services.whatsapp_bot.src.notifications.whatsapp_service import notify_school_announcement
        
        result = notify_school_announcement(
            recipients=phones,
            title="Test Announcement",
            content="This is a test announcement from the EduFlow WhatsApp integration system.",
            sender="System Administrator",
            priority="normal",
            language="en"
        )
        
        if result['success']:
            print(f"✓ Announcement sent to {result.get('successful', 0)}/{len(phones)} recipients")
            return True
        else:
            print(f"✗ Failed: {result.get('error')}")
            return False
            
    except Exception as e:
        print(f"✗ Error: {str(e)}")
        return False


def main():
    """Main test menu"""
    print("=" * 60)
    print("🎓 EduFlow WhatsApp Integration Test Suite")
    print("=" * 60)
    
    while True:
        print("\nSelect a test:")
        print("1. Health Check")
        print("2. Send Test Message")
        print("3. Grade Notification")
        print("4. Attendance Alert")
        print("5. Assignment Reminder")
        print("6. School Announcement")
        print("7. Run All Tests")
        print("0. Exit")
        
        choice = input("\nEnter choice (0-7): ").strip()
        
        if choice == '0':
            print("\n👋 Goodbye!")
            break
        elif choice == '1':
            test_whatsapp_health()
        elif choice == '2':
            test_send_test_message()
        elif choice == '3':
            test_grade_notification()
        elif choice == '4':
            test_attendance_alert()
        elif choice == '5':
            test_assignment_reminder()
        elif choice == '6':
            test_announcement()
        elif choice == '7':
            print("\n🔄 Running All Tests...")
            tests = [
                ("Health Check", test_whatsapp_health),
                ("Test Message", test_send_test_message),
                ("Grade Notification", test_grade_notification),
                ("Attendance Alert", test_attendance_alert),
                ("Assignment Reminder", test_assignment_reminder),
                ("School Announcement", test_announcement)
            ]
            
            results = []
            for name, test_func in tests:
                try:
                    result = test_func()
                    results.append((name, result))
                except Exception as e:
                    print(f"✗ {name} failed: {str(e)}")
                    results.append((name, False))
            
            print("\n" + "=" * 60)
            print("Test Results Summary:")
            print("=" * 60)
            for name, result in results:
                status = "✓ PASS" if result else "✗ FAIL"
                print(f"{status}: {name}")
            
            passed = sum(1 for _, r in results if r)
            total = len(results)
            print(f"\nTotal: {passed}/{total} tests passed")
        else:
            print("✗ Invalid choice. Please enter 0-7.")


if __name__ == '__main__':
    try:
        main()
    except KeyboardInterrupt:
        print("\n\n⚠️ Interrupted by user")
        sys.exit(0)
    except Exception as e:
        print(f"\n✗ Unexpected error: {str(e)}")
        sys.exit(1)
