"""数据模型 - 对应本项目 app.py 中的数据结构定义"""
from dataclasses import dataclass, field, asdict
from typing import Optional
from datetime import datetime


@dataclass
class Paper:
    """论文数据模型"""
    title: str = ""
    doi: Optional[str] = None
    abstract: Optional[str] = None
    year: Optional[str] = None
    citations: int = 0
    url: str = ""
    source: str = ""
    arxiv_id: Optional[str] = None

    def to_dict(self) -> dict:
        return asdict(self)


@dataclass
class Interpretation:
    """文献解读结果"""
    title: str = ""
    summary: str = ""
    research_question: str = ""
    methods: str = ""
    key_findings: list = field(default_factory=list)
    innovations: str = ""
    limitations: str = ""
    related_to_user: str = ""
    difficulty: str = "进阶"
    reading_time_minutes: int = 30
    prerequisites: list = field(default_factory=list)
    why_read: str = ""
    paper: Optional[dict] = None

    def to_dict(self) -> dict:
        return asdict(self)


@dataclass
class KnowledgeGap:
    """知识薄弱点"""
    topic: str = ""
    description: str = ""
    urgency: str = "中"
    gap_type: str = "basic"  # basic / advanced

    def to_dict(self) -> dict:
        return asdict(self)


@dataclass
class CourseRecommendation:
    """课程推荐"""
    course_name: str = ""
    course_url: str = ""
    topic: str = ""
    reason: str = ""
    estimated_hours: int = 10

    def to_dict(self) -> dict:
        return asdict(self)


@dataclass
class WeeklyReport:
    """每周报告"""
    week_label: str = ""
    papers: list = field(default_factory=list)
    interpretations: list = field(default_factory=list)
    knowledge_gaps: list = field(default_factory=list)
    courses: list = field(default_factory=list)
    reading_pace: dict = field(default_factory=dict)
    reading_schedule: list = field(default_factory=list)
    milestone: str = ""
    created_at: str = ""
    raw_markdown: str = ""

    def to_dict(self) -> dict:
        return asdict(self)
