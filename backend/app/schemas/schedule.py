"""Dependency-based project schedule and CPM float schemas."""

from typing import Literal, Optional

from pydantic import BaseModel, Field

from app.schemas.common import (
    ConfidenceScore,
    EvidenceCitation,
    InformationStatus,
    RiskSeverity,
)


class ScheduleDependency(BaseModel):
    """Directed predecessor-successor edge in the schedule DAG."""

    predecessor_id: str = Field(min_length=1)
    successor_id: str = Field(min_length=1)
    dependency_type: Literal["FS", "SS", "FF", "SF"] = "FS"
    lag_days: int = 0


class ScheduleTask(BaseModel):
    """Activity node whose early/late dates and float are computed from the DAG."""

    task_id: str = Field(min_length=1)
    wbs_code: str = Field(min_length=1)
    name: str = Field(min_length=1)
    vendor_id: Optional[str] = None
    duration_days: int = Field(ge=0)
    early_start_day: Optional[int] = None
    early_finish_day: Optional[int] = None
    late_start_day: Optional[int] = None
    late_finish_day: Optional[int] = None
    total_float_days: Optional[int] = None
    free_float_days: Optional[int] = None
    is_critical: Optional[bool] = None
    milestone_target_day: Optional[int] = None
    information_status: InformationStatus = InformationStatus.CONFIRMED
    citations: list[EvidenceCitation] = Field(default_factory=list)


class CriticalPathSummary(BaseModel):
    """Deterministic CPM schedule graph metrics."""

    project_duration_days: int = Field(ge=0)
    target_milestone_day: Optional[int] = Field(default=None, ge=0)
    schedule_margin_days: Optional[int] = None
    critical_task_ids: list[str] = Field(default_factory=list)
    has_negative_float: bool = False
    derived_from_graph: Literal[True] = True


class ScheduleNetwork(BaseModel):
    """Complete dependency-based schedule network for a project or vendor scenario."""

    project_id: str
    vendor_id: Optional[str] = None
    document_id: str
    tasks: list[ScheduleTask] = Field(default_factory=list)
    dependencies: list[ScheduleDependency] = Field(default_factory=list)
    summary: CriticalPathSummary


class ScheduleRiskFinding(BaseModel):
    """Schedule risk finding derived from CPM dependency analysis."""

    finding_id: str
    vendor_id: Optional[str] = None
    task_id: str
    severity: RiskSeverity
    information_status: InformationStatus
    total_float_days: Optional[int] = None
    summary: str = Field(min_length=1)
    citations: list[EvidenceCitation] = Field(default_factory=list)
    confidence: ConfidenceScore
