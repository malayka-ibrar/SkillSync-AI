import re
from typing import Literal, Optional
from pydantic import BaseModel, EmailStr, Field, field_validator, model_validator

Level = Literal["entry", "intermediate", "expert"]
WorkMode = Literal["remote", "onsite", "hybrid", "any"]
Tone = Literal["professional", "friendly", "concise", "detailed"]
Status = Literal["saved", "proposal_draft", "applied", "pending", "shortlisted", "rejected", "completed"]


def _url(v: str) -> str:
    v = (v or "").strip()
    if v and not re.match(r"^https?://[^\s]+$", v):
        raise ValueError("must start with http:// or https://")
    return v[:500]


class RegisterIn(BaseModel):
    full_name: str = Field(min_length=2, max_length=150)
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)
    confirm_password: str

    @model_validator(mode="after")
    def check(self):
        if self.password != self.confirm_password:
            raise ValueError("passwords do not match")
        if not (re.search(r"[A-Za-z]", self.password) and re.search(r"\d", self.password)):
            raise ValueError("password must contain letters and numbers")
        return self


class LoginIn(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1, max_length=128)


class WorkExp(BaseModel):
    title: str = Field(max_length=150)
    company: str = Field(default="", max_length=150)
    start: str = Field(default="", max_length=20)
    end: str = Field(default="", max_length=20)
    description: str = Field(default="", max_length=2000)


class Edu(BaseModel):
    institution: str = Field(max_length=200)
    degree: str = Field(default="", max_length=150)
    field: str = Field(default="", max_length=150)
    year: str = Field(default="", max_length=10)


class Cert(BaseModel):
    name: str = Field(max_length=200)
    issuer: str = Field(default="", max_length=150)
    year: str = Field(default="", max_length=10)


class ProfileUpdate(BaseModel):
    """Partial update: only provided fields change."""
    headline: Optional[str] = Field(default=None, max_length=200)
    bio: Optional[str] = Field(default=None, max_length=5000)
    experience_level: Optional[Level] = None
    years_experience: Optional[float] = Field(default=None, ge=0, le=60)
    work_experience: Optional[list[WorkExp]] = Field(default=None, max_length=20)
    education: Optional[list[Edu]] = Field(default=None, max_length=10)
    certifications: Optional[list[Cert]] = Field(default=None, max_length=20)
    portfolio_url: Optional[str] = None
    github_url: Optional[str] = None
    linkedin_url: Optional[str] = None
    weekly_availability: Optional[int] = Field(default=None, ge=0, le=100)
    full_name: Optional[str] = Field(default=None, min_length=2, max_length=150)
    preferred_categories: Optional[list[str]] = Field(default=None, max_length=10)
    min_budget: Optional[float] = Field(default=None, ge=0)
    max_budget: Optional[float] = Field(default=None, ge=0)
    clear_budget: bool = False
    currency: Optional[str] = Field(default=None, min_length=3, max_length=3)
    budget_period: Optional[Literal["hourly", "monthly", "yearly"]] = None
    work_mode: Optional[WorkMode] = None
    preferred_locations: Optional[list[str]] = Field(default=None, max_length=15)

    @field_validator("portfolio_url", "github_url", "linkedin_url")
    @classmethod
    def urls(cls, v):
        return None if v is None else _url(v)

    @field_validator("currency")
    @classmethod
    def cur(cls, v):
        return v.upper() if v else v

    @model_validator(mode="after")
    def budgets(self):
        if self.min_budget is not None and self.max_budget is not None and self.min_budget > self.max_budget:
            raise ValueError("min_budget cannot exceed max_budget")
        return self


class SkillIn(BaseModel):
    name: str = Field(min_length=1, max_length=60)
    kind: Optional[Literal["technical", "non_technical"]] = None
    proficiency: int = Field(default=3, ge=1, le=5)

    @field_validator("name")
    @classmethod
    def clean(cls, v):
        v = re.sub(r"\s+", " ", v).strip()
        if not re.match(r"^[\w .+#/&'-]+$", v):
            raise ValueError("skill name contains invalid characters")
        return v


class MatchRun(BaseModel):
    refresh: bool = False
    weights: Optional[dict[str, float]] = None


class ProposalGenerate(BaseModel):
    job_id: int
    tone: Tone = "professional"
    proposal_id: Optional[int] = None


class ProposalUpdate(BaseModel):
    content: Optional[str] = Field(default=None, min_length=10, max_length=8000)
    tone: Optional[Tone] = None


class ProposalApprove(BaseModel):
    content: Optional[str] = Field(default=None, min_length=10, max_length=8000)


class ApplicationCreate(BaseModel):
    job_id: int
    proposal_id: Optional[int] = None
    status: Optional[Status] = None
    notes: Optional[str] = Field(default=None, max_length=3000)


class StatusUpdate(BaseModel):
    status: Status
    notes: Optional[str] = Field(default=None, max_length=3000)


class FeedbackIn(BaseModel):
    kind: Literal["job_relevance", "recommendation_quality", "proposal_quality"]
    rating: int = Field(ge=1, le=5)
    job_id: Optional[int] = None
    proposal_id: Optional[int] = None
    comment: str = Field(default="", max_length=2000)

    @model_validator(mode="after")
    def need_target(self):
        if self.kind == "job_relevance" and not self.job_id:
            raise ValueError("job_id is required for job_relevance feedback")
        if self.kind == "proposal_quality" and not self.proposal_id:
            raise ValueError("proposal_id is required for proposal_quality feedback")
        return self


class WorkflowSelect(BaseModel):
    job_id: int
    tone: Tone = "professional"


class WorkflowReview(BaseModel):
    action: Literal["approve", "regenerate", "save"]
    content: Optional[str] = Field(default=None, max_length=8000)
    tone: Optional[Tone] = None
