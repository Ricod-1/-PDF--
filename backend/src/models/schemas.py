from pydantic import BaseModel
from typing import Optional


class BasicInfo(BaseModel):
    name: Optional[str] = None
    phone: Optional[str] = None
    email: Optional[str] = None
    address: Optional[str] = None


class JobIntent(BaseModel):
    expected_position: Optional[str] = None
    expected_salary: Optional[str] = None


class BackgroundInfo(BaseModel):
    work_years: Optional[str] = None
    education: Optional[str] = None
    project_experience: Optional[list[str]] = None


class ResumeData(BaseModel):
    raw_text: str
    basic_info: BasicInfo
    job_intent: Optional[JobIntent] = None
    background_info: Optional[BackgroundInfo] = None


class MatchResult(BaseModel):
    overall_score: float
    skill_match_rate: float
    experience_relevance: float
    skill_match_details: list[dict]
    analysis: str


class ParseResponse(BaseModel):
    resume_id: str
    filename: str
    parsed: ResumeData


class MatchResponse(BaseModel):
    resume_id: str
    filename: str
    parsed: ResumeData
    job_description: str
    match: MatchResult
    cached: bool = False


class ErrorResponse(BaseModel):
    error: str
    detail: Optional[str] = None
