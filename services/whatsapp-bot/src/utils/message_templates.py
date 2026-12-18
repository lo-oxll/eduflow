"""
WhatsApp Message Templates for EduFlow
Provides formatted message templates for various notification types
"""

from datetime import datetime
from typing import Dict, Optional


class WhatsAppMessageTemplates:
    """
    Message templates for WhatsApp notifications
    Supports Arabic and English with proper formatting
    """
    
    @staticmethod
    def grade_notification(
        student_name: str,
        subject: str,
        grade: float,
        max_grade: float,
        percentage: float,
        teacher_name: str,
        language: str = 'en'
    ) -> Dict[str, str]:
        """
        Send grade notification to student/parent
        
        Args:
            student_name: Name of the student
            subject: Subject name
            grade: Obtained grade
            max_grade: Maximum grade
            percentage: Percentage score
            teacher_name: Teacher's name
            language: 'en' or 'ar'
        
        Returns:
            Dictionary with message content
        """
        if language == 'ar':
            message = f"""
*إشعار درجة جديدة* 🎓

الطالب: {student_name}
المادة: {subject}
الدرجة: {grade} من {max_grade}
النسبة المئوية: {percentage:.1f}%
المعلم: {teacher_name}

تاريخ الإصدار: {datetime.now().strftime('%Y-%m-%d %H:%M')}

بارك الله في جهودك! 🌟
            """.strip()
            
            footer = "نظام EduFlow التعليمي"
        else:
            message = f"""
*New Grade Notification* 🎓

Student: {student_name}
Subject: {subject}
Grade: {grade} / {max_grade}
Percentage: {percentage:.1f}%
Teacher: {teacher_name}

Date Issued: {datetime.now().strftime('%Y-%m-%d %H:%M')}

Great job! Keep it up! 🌟
            """.strip()
            
            footer = "EduFlow Educational System"
        
        return {
            'message': message,
            'footer': footer,
            'type': 'grade_notification'
        }
    
    @staticmethod
    def attendance_alert(
        student_name: str,
        absence_count: int,
        total_days: int,
        attendance_rate: float,
        school_name: str,
        language: str = 'en'
    ) -> Dict[str, str]:
        """
        Send attendance alert to parent
        
        Args:
            student_name: Name of the student
            absence_count: Number of absences
            total_days: Total school days
            attendance_rate: Attendance percentage
            school_name: School name
            language: 'en' or 'ar'
        
        Returns:
            Dictionary with message content
        """
        if language == 'ar':
            emoji = "⚠️" if attendance_rate < 75 else "📊"
            message = f"""
{emoji} *تنبيه حضور وغياب* {emoji}

الطالب: {student_name}
عدد الغيابات: {absence_count} يوم
إجمالي الأيام الدراسية: {total_days} يوم
نسبة الحضور: {attendance_rate:.1f}%
المدرسة: {school_name}

يرجى متابعة انتظام الطالب في الحضور.
            """.strip()
            
            footer = "نظام EduFlow - قسم الحضور"
        else:
            emoji = "⚠️" if attendance_rate < 75 else "📊"
            message = f"""
{emoji} *Attendance Alert* {emoji}

Student: {student_name}
Absence Count: {absence_count} days
Total School Days: {total_days} days
Attendance Rate: {attendance_rate:.1f}%
School: {school_name}

Please ensure regular attendance.
            """.strip()
            
            footer = "EduFlow System - Attendance Dept"
        
        return {
            'message': message,
            'footer': footer,
            'type': 'attendance_alert'
        }
    
    @staticmethod
    def assignment_reminder(
        student_name: str,
        assignment_title: str,
        subject: str,
        due_date: datetime,
        teacher_name: str,
        language: str = 'en'
    ) -> Dict[str, str]:
        """
        Send assignment reminder
        
        Args:
            student_name: Name of the student
            assignment_title: Assignment title
            subject: Subject name
            due_date: Due date
            teacher_name: Teacher's name
            language: 'en' or 'ar'
        
        Returns:
            Dictionary with message content
        """
        days_remaining = (due_date - datetime.now()).days
        
        if language == 'ar':
            urgency = "عاجل!" if days_remaining <= 2 else "تذكير"
            message = f"""
*{urgency}* 📝 *تذكير بواجب*

الطالب: {student_name}
العنوان: {assignment_title}
المادة: {subject}
الموعد النهائي: {due_date.strftime('%Y-%m-%d')}
الأيام المتبقية: {days_remaining} يوم
المعلم: {teacher_name}

لا تنسَ تسليم الواجب في الوقت المحدد! ⏰
            """.strip()
            
            footer = "نظام EduFlow - الواجبات"
        else:
            urgency = "Urgent!" if days_remaining <= 2 else "Reminder"
            message = f"""
*{urgency}* 📝 *Assignment Reminder*

Student: {student_name}
Title: {assignment_title}
Subject: {subject}
Due Date: {due_date.strftime('%Y-%m-%d')}
Days Remaining: {days_remaining} days
Teacher: {teacher_name}

Don't forget to submit on time! ⏰
            """.strip()
            
            footer = "EduFlow System - Assignments"
        
        return {
            'message': message,
            'footer': footer,
            'type': 'assignment_reminder'
        }
    
    @staticmethod
    def school_announcement(
        title: str,
        content: str,
        sender: str,
        priority: str = 'normal',
        language: str = 'en'
    ) -> Dict[str, str]:
        """
        Send school announcement
        
        Args:
            title: Announcement title
            content: Announcement content
            sender: Sender name/title
            priority: 'high', 'normal', or 'low'
            language: 'en' or 'ar'
        
        Returns:
            Dictionary with message content
        """
        priority_emoji = {
            'high': '🔴',
            'normal': '📢',
            'low': 'ℹ️'
        }
        
        emoji = priority_emoji.get(priority, '📢')
        
        if language == 'ar':
            message = f"""
{emoji} *إعلان مدرسي* {emoji}

*{title}*

{content}

المرسل: {sender}
تاريخ النشر: {datetime.now().strftime('%Y-%m-%d %H:%M')}
            """.strip()
            
            footer = "نظام EduFlow - الإعلانات المدرسية"
        else:
            message = f"""
{emoji} *School Announcement* {emoji}

*{title}*

{content}

From: {sender}
Posted: {datetime.now().strftime('%Y-%m-%d %H:%M')}
            """.strip()
            
            footer = "EduFlow System - School Announcements"
        
        return {
            'message': message,
            'footer': footer,
            'type': 'school_announcement',
            'priority': priority
        }
    
    @staticmethod
    def parent_teacher_meeting(
        parent_name: str,
        student_name: str,
        meeting_date: datetime,
        meeting_time: str,
        location: str,
        teacher_name: str,
        language: str = 'en'
    ) -> Dict[str, str]:
        """
        Send parent-teacher meeting invitation
        
        Args:
            parent_name: Parent's name
            student_name: Student's name
            meeting_date: Meeting date
            meeting_time: Meeting time
            location: Meeting location
            teacher_name: Teacher's name
            language: 'en' or 'ar'
        
        Returns:
            Dictionary with message content
        """
        if language == 'ar':
            message = f"""
*دعوة لاجتماع أولياء الأمور* 👨‍👩‍👧‍👦

ولي الأمر: {parent_name}
الطالب: {student_name}
التاريخ: {meeting_date.strftime('%Y-%m-%d')}
الوقت: {meeting_time}
المكان: {location}
المعلم: {teacher_name}

نقدر حضوركم ومشاركتكم الفعالة! 🤝
            """.strip()
            
            footer = "نظام EduFlow - اجتماعات أولياء الأمور"
        else:
            message = f"""
*Parent-Teacher Meeting Invitation* 👨‍👩‍👧‍👦

Parent: {parent_name}
Student: {student_name}
Date: {meeting_date.strftime('%Y-%m-%d')}
Time: {meeting_time}
Location: {location}
Teacher: {teacher_name}

We appreciate your attendance and participation! 🤝
            """.strip()
            
            footer = "EduFlow System - Parent Meetings"
        
        return {
            'message': message,
            'footer': footer,
            'type': 'parent_teacher_meeting'
        }
    
    @staticmethod
    def exam_schedule(
        student_name: str,
        exam_subject: str,
        exam_date: datetime,
        exam_time: str,
        duration: str,
        location: str,
        language: str = 'en'
    ) -> Dict[str, str]:
        """
        Send exam schedule notification
        
        Args:
            student_name: Student's name
            exam_subject: Exam subject
            exam_date: Exam date
            exam_time: Exam time
            duration: Exam duration
            location: Exam location
            language: 'en' or 'ar'
        
        Returns:
            Dictionary with message content
        """
        if language == 'ar':
            message = f"""
*جدول الامتحانات* 📚

الطالب: {student_name}
المادة: {exam_subject}
التاريخ: {exam_date.strftime('%Y-%m-%d')}
الوقت: {exam_time}
المدة: {duration}
المكان: {location}

نتمنى لكم التوفيق والنجاح! ✨
            """.strip()
            
            footer = "نظام EduFlow - الامتحانات"
        else:
            message = f"""
*Exam Schedule* 📚

Student: {student_name}
Subject: {exam_subject}
Date: {exam_date.strftime('%Y-%m-%d')}
Time: {exam_time}
Duration: {duration}
Location: {location}

Best of luck! ✨
            """.strip()
            
            footer = "EduFlow System - Exams"
        
        return {
            'message': message,
            'footer': footer,
            'type': 'exam_schedule'
        }


class MessageFormatter:
    """
    Utility class for formatting WhatsApp messages
    """
    
    @staticmethod
    def bold(text: str) -> str:
        """Make text bold"""
        return f"*{text}*"
    
    @staticmethod
    def italic(text: str) -> str:
        """Make text italic"""
        return f"_{text}_"
    
    @staticmethod
    def monospace(text: str) -> str:
        """Make text monospace"""
        return f"```{text}```"
    
    @staticmethod
    def strikethrough(text: str) -> str:
        """Add strikethrough"""
        return f"~{text}~"
    
    @staticmethod
    def list(items: list, numbered: bool = False) -> str:
        """Create a list"""
        if numbered:
            return '\n'.join([f"{i+1}. {item}" for i, item in enumerate(items)])
        return '\n'.join([f"• {item}" for item in items])
    
    @staticmethod
    def link(url: str, text: str) -> str:
        """Create a link"""
        return f"{text}: {url}"
    
    @staticmethod
    def mention(phone_number: str) -> str:
        """Mention a phone number"""
        return f"@{phone_number}"
