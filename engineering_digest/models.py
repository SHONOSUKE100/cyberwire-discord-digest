"""Validated editorial contracts shared by all three digests."""
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator


Icon = Literal[
    "laptop", "router", "server", "database", "cloud", "mail", "file", "code",
    "branch", "lock", "shield", "person", "search", "alert", "check", "chip",
    "layers", "globe", "key", "clock",
]


class Diagram(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    kind: Literal["process", "comparison", "architecture"]
    title: str = Field(min_length=1, max_length=32)
    labels: list[str] = Field(min_length=2, max_length=4)
    caption: str = Field(min_length=1, max_length=60)
    icons: list[Icon] = Field(default_factory=list, max_length=4)
    notes: list[str] = Field(default_factory=list, max_length=4)

    @model_validator(mode="after")
    def validate_layout(self):
        if self.kind == "comparison" and len(self.labels) != 2:
            raise ValueError("comparison needs exactly two labels")
        if self.kind == "architecture" and len(self.labels) < 3:
            raise ValueError("architecture needs hub and at least two peers")
        if any(not s or len(s) > 14 for s in self.labels):
            raise ValueError("diagram labels must be 1–14 characters")
        for column in (self.icons, self.notes):
            if column and len(column) != len(self.labels):
                raise ValueError("icons and notes must match labels")
        if any(not s or len(s) > 60 for s in self.notes):
            raise ValueError("diagram notes must be 1–60 characters")
        return self


class Editorial(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    title: str = Field(min_length=1, max_length=48)
    overview: str = Field(min_length=1, max_length=100)
    points: list[str] = Field(min_length=2, max_length=3)
    practical: str = Field(min_length=1, max_length=120)
    detail: str = Field(min_length=1, max_length=450)
    question: str = Field(default="", max_length=80)
    diagram: Diagram | None = None

    @model_validator(mode="after")
    def validate_points(self):
        if any(not point or len(point) > 90 for point in self.points):
            raise ValueError("points must be 1–90 characters")
        return self


class RankedArticle(BaseModel):
    article_id: int
    transferable: int = Field(ge=0, le=30)
    tradeoffs: int = Field(ge=0, le=25)
    learning: int = Field(ge=0, le=20)
    novelty: int = Field(ge=0, le=15)
    reliability: int = Field(ge=0, le=10)
    eligible: bool

    @property
    def score(self):
        return self.transferable + self.tradeoffs + self.learning + self.novelty + self.reliability

class Ranking(BaseModel):
    articles: list[RankedArticle]
