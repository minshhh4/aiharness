from datetime import UTC, datetime

from pydantic import BaseModel, Field


def utcnow() -> datetime:
    return datetime.now(UTC)


class Case(BaseModel):
    id: str
    prompt: str
    scorer: str = "contains"
    expected: str | None = None
    system: str | None = None


class Suite(BaseModel):
    name: str
    description: str = ""
    cases: list[Case]


class Completion(BaseModel):
    text: str
    input_tokens: int = 0
    output_tokens: int = 0


class CaseResult(BaseModel):
    case_id: str
    passed: bool
    score: float
    output: str = ""
    latency_ms: float
    input_tokens: int = 0
    output_tokens: int = 0
    attempts: int = 1
    error: str | None = None


class RunSummary(BaseModel):
    total: int
    passed: int
    errors: int
    pass_rate: float
    avg_latency_ms: float
    p95_latency_ms: float
    input_tokens: int
    output_tokens: int


class Run(BaseModel):
    id: str
    suite: str
    provider: str
    model: str
    status: str = "queued"  # queued | running | completed | failed
    created_at: datetime = Field(default_factory=utcnow)
    finished_at: datetime | None = None
    summary: RunSummary | None = None
    results: list[CaseResult] = []
    error: str | None = None
