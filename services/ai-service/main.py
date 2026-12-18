"""
EduFlow AI Models Service
FastAPI-based service for machine learning and AI capabilities
"""

from fastapi import FastAPI, HTTPException, Depends, status
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from typing import Dict, List, Optional, Any
import os

from routes import predictions, models, training
from common.logging_config import get_logger

# Initialize logger
logger = get_logger('ai-service')

# Create FastAPI application
app = FastAPI(
    title="EduFlow AI Service",
    description="Machine Learning and AI capabilities for educational platform",
    version="1.0.0",
    docs_url="/docs",
    redoc_url="/redoc"
)

# CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # Configure appropriately for production
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Include routers
app.include_router(predictions.router, prefix="/api/v1/predictions", tags=["Predictions"])
app.include_router(models.router, prefix="/api/v1/models", tags=["Models"])
app.include_router(training.router, prefix="/api/v1/training", tags=["Training"])


@app.get("/health")
async def health_check():
    """Health check endpoint"""
    return {
        "status": "healthy",
        "service": "ai-service",
        "version": "1.0.0"
    }


@app.get("/")
async def root():
    """Root endpoint"""
    return {
        "message": "EduFlow AI Service",
        "version": "1.0.0",
        "docs": "/docs"
    }


# Pydantic models for request/response
class StudentPerformanceInput(BaseModel):
    student_id: str
    historical_grades: List[Dict[str, Any]]
    attendance_rate: float
    demographic_data: Optional[Dict[str, Any]] = None


class PerformancePrediction(BaseModel):
    student_id: str
    risk_score: float
    success_probability: float
    grade_forecast: Dict[str, float]
    recommendations: List[str]


class RecommendationRequest(BaseModel):
    student_id: str
    learning_style: str
    current_performance: Dict[str, float]
    preferences: Optional[Dict[str, Any]] = None


class LearningRecommendation(BaseModel):
    student_id: str
    recommended_resources: List[Dict[str, str]]
    study_path: List[str]
    priority_areas: List[str]


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8001)
