"""
EduFlow Analytics Service
Data analytics and reporting service for educational insights
"""

from flask import Flask, jsonify, request
from flask_cors import CORS
import os

from analytics.student_analytics import StudentAnalytics
from analytics.school_analytics import SchoolAnalytics
from analytics.teacher_analytics import TeacherAnalytics
from common.logging_config import get_logger

# Initialize logger
logger = get_logger('analytics-service')

# Create Flask application
app = Flask(__name__)
CORS(app)


@app.route('/health')
def health_check():
    """Health check endpoint"""
    return jsonify({
        "status": "healthy",
        "service": "analytics-service",
        "version": "1.0.0"
    })


@app.route('/')
def root():
    """Root endpoint"""
    return jsonify({
        "message": "EduFlow Analytics Service",
        "version": "1.0.0"
    })


# Student Analytics Endpoints
@app.route('/api/v1/analytics/students/<student_id>', methods=['GET'])
def get_student_analytics(student_id):
    """Get comprehensive analytics for a student"""
    analytics = StudentAnalytics()
    report = analytics.generate_report(student_id)
    return jsonify(report)


@app.route('/api/v1/analytics/students/<student_id>/performance-trends', methods=['GET'])
def get_student_performance_trends(student_id):
    """Get student performance trends over time"""
    analytics = StudentAnalytics()
    trends = analytics.analyze_performance_trends(student_id)
    return jsonify(trends)


@app.route('/api/v1/analytics/students/<student_id>/recommendations', methods=['GET'])
def get_student_recommendations(student_id):
    """Get personalized recommendations for student"""
    analytics = StudentAnalytics()
    recommendations = analytics.generate_recommendations(student_id)
    return jsonify(recommendations)


# School Analytics Endpoints
@app.route('/api/v1/analytics/schools/<school_id>', methods=['GET'])
def get_school_analytics(school_id):
    """Get comprehensive analytics for a school"""
    analytics = SchoolAnalytics()
    report = analytics.generate_report(school_id)
    return jsonify(report)


@app.route('/api/v1/analytics/schools/<school_id>/performance-overview', methods=['GET'])
def get_school_performance_overview(school_id):
    """Get school-wide performance metrics"""
    analytics = SchoolAnalytics()
    overview = analytics.get_performance_overview(school_id)
    return jsonify(overview)


@app.route('/api/v1/analytics/schools/<school_id>/teacher-effectiveness', methods=['GET'])
def get_school_teacher_effectiveness(school_id):
    """Get teacher effectiveness metrics"""
    analytics = SchoolAnalytics()
    metrics = analytics.analyze_teacher_effectiveness(school_id)
    return jsonify(metrics)


# Teacher Analytics Endpoints
@app.route('/api/v1/analytics/teachers/<teacher_id>', methods=['GET'])
def get_teacher_analytics(teacher_id):
    """Get analytics for a teacher"""
    analytics = TeacherAnalytics()
    report = analytics.generate_report(teacher_id)
    return jsonify(report)


@app.route('/api/v1/analytics/teachers/<teacher_id>/class-performance', methods=['GET'])
def get_teacher_class_performance(teacher_id):
    """Get class performance analysis for teacher"""
    analytics = TeacherAnalytics()
    performance = analytics.analyze_class_performance(teacher_id)
    return jsonify(performance)


# Dashboard Analytics
@app.route('/api/v1/analytics/dashboard/overview', methods=['GET'])
def get_dashboard_overview():
    """Get overview analytics for dashboard"""
    return jsonify({
        "total_students": 1250,
        "total_schools": 15,
        "average_performance": 82.5,
        "attendance_rate": 94.2
    })


@app.route('/api/v1/analytics/dashboard/performance-trends', methods=['GET'])
def get_dashboard_performance_trends():
    """Get performance trends for dashboard"""
    return jsonify({
        "trends": [
            {"month": "Jan", "average": 78.5},
            {"month": "Feb", "average": 80.2},
            {"month": "Mar", "average": 82.5}
        ]
    })


if __name__ == '__main__':
    app.run(host='0.0.0.0', port=8002)
