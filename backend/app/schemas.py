"""Pydantic schemas = request/response validation."""
from datetime import date, datetime
from typing import Literal, Optional

from pydantic import BaseModel, ConfigDict, EmailStr, Field, model_validator


class UserCreate(BaseModel):
    full_name: str = Field(min_length=2, max_length=100)
    email: EmailStr
    password: str = Field(min_length=8, max_length=72)  # bcrypt limit is 72 bytes


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    full_name: str
    email: EmailStr
    role: str
    created_at: datetime


class LoginRequest(BaseModel):
    email: EmailStr
    password: str


class Token(BaseModel):
    access_token: str
    token_type: str = "bearer"


# ---------- Mock tests ----------
class MockTestBase(BaseModel):
    company: str = Field(min_length=1, max_length=100)
    test_type: Literal["company", "ai_mock"] = "company"
    score: float = Field(ge=0)
    max_score: float = Field(gt=0)
    taken_on: date
    notes: Optional[str] = Field(default=None, max_length=1000)

    @model_validator(mode="after")
    def score_not_above_max(self):
        if self.score > self.max_score:
            raise ValueError("score cannot be greater than max_score")
        return self


class MockTestCreate(MockTestBase):
    pass


class MockTestUpdate(MockTestBase):
    pass


class MockTestOut(MockTestBase):
    model_config = ConfigDict(from_attributes=True)

    id: int
    percentage: float = 0.0

    @model_validator(mode="after")
    def compute_percentage(self):
        self.percentage = round(self.score / self.max_score * 100, 1)
        return self


class MockTestSummary(BaseModel):
    total_tests: int
    average_percentage: float
    best_percentage: float
    latest_percentage: Optional[float]
    trend: Literal["improving", "declining", "steady", "not_enough_data"]


# ---------- Resume analysis ----------
class ResumeAnalysis(BaseModel):
    """The structure we require from the AI (and from the rule-based fallback)."""

    score: int
    summary: str = ""
    strengths: list[str] = Field(default_factory=list)
    improvements: list[str] = Field(default_factory=list)
    missing_keywords: list[str] = Field(default_factory=list)
    source: Literal["ai", "rule_based"] = "ai"
    notice: Optional[str] = None

    @model_validator(mode="after")
    def clean(self):
        # Never trust AI output: clamp the score and cap list sizes
        self.score = max(0, min(100, int(self.score)))
        self.strengths = [str(s)[:300] for s in self.strengths][:6]
        self.improvements = [str(s)[:300] for s in self.improvements][:8]
        self.missing_keywords = [str(s)[:50] for s in self.missing_keywords][:12]
        self.summary = self.summary[:600]
        return self


class ResumeOut(BaseModel):
    id: int
    filename: str
    target_role: Optional[str]
    created_at: datetime
    analysis: ResumeAnalysis


class ResumeListItem(BaseModel):
    id: int
    filename: str
    target_role: Optional[str]
    ai_score: int
    analysis_source: str
    created_at: datetime


# ---------- Documents + chat (RAG) ----------
class DocumentOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    title: str
    filename: str
    chunk_count: int
    created_at: datetime


class ChatRequest(BaseModel):
    message: str = Field(min_length=1, max_length=2000)
    web: bool = True  # may the coach look at web sources when the notes do not cover the question?

    @model_validator(mode="after")
    def not_blank(self):
        self.message = self.message.strip()
        if not self.message:
            raise ValueError("message cannot be blank")
        return self


class Source(BaseModel):
    ref: int  # the [1], [2] number the answer cites
    document_id: int
    title: str
    snippet: str
    score: float


class WebSource(BaseModel):
    title: str
    url: str
    site: str = ""
    snippet: str = ""
    cited: bool = True  # False = looked at, but the answer did not point to it by number


class ChatResponse(BaseModel):
    answer: str
    sources: list[Source] = Field(default_factory=list)
    # ai = written by the AI | extractive = matching passages from notes | web = web excerpts (no AI) | no_context
    mode: Literal["ai", "extractive", "web", "no_context"]
    notice: Optional[str] = None
    web_sources: list[WebSource] = Field(default_factory=list)
    web_queries: list[str] = Field(default_factory=list)
    search_suggestions: Optional[str] = None  # Google Search Suggestions widget (HTML), when Google was used
    grounded: bool = False  # True when the answer cites the student's own notes
    retrieval_ms: int = 0  # time spent searching your notes
    llm_ms: int = 0  # time spent waiting for the AI service


class ChatMessageOut(BaseModel):
    id: int
    role: Literal["user", "assistant"]
    content: str
    sources: list[Source] = Field(default_factory=list)
    mode: Optional[str] = None
    web_sources: list[WebSource] = Field(default_factory=list)
    search_suggestions: Optional[str] = None
    created_at: datetime


class DocumentUploadOut(DocumentOut):
    indexing: Literal["vector", "keyword"]  # how this document will be searched


# ---------- Reminders & automation ----------
class ReminderSettings(BaseModel):
    frequency: Literal["daily", "weekly"] = "daily"
    is_active: bool = False


class ReminderOut(ReminderSettings):
    last_sent_at: Optional[datetime] = None


class ReminderPreview(BaseModel):
    subject: str
    body: str


class DueReminder(BaseModel):
    """What n8n receives: everything needed to send one email."""

    reminder_id: int
    email: EmailStr
    name: str
    frequency: Literal["daily", "weekly"]
    subject: str
    body: str
