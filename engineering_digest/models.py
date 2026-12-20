"""Validated editorial contracts shared by learning and engineering posts."""
from pydantic import BaseModel, Field, model_validator
from typing import Literal

class Diagram(BaseModel):
    kind: Literal["process", "comparison", "architecture"]
    title: str = Field(min_length=1, max_length=55)
    labels: list[str] = Field(min_length=2, max_length=4)
    caption: str = Field(min_length=1, max_length=130)

    @model_validator(mode="after")
    def validate_layout(self):
        if self.kind == "comparison" and len(self.labels) != 2:
            raise ValueError("comparison needs exactly two labels")
        if self.kind == "architecture" and len(self.labels) < 3:
            raise ValueError("architecture needs hub and at least two peers")
        if any(not label.strip() or len(label) > 32 for label in self.labels):
            raise ValueError("diagram labels must be 1–32 characters")
        return self

class Editorial(BaseModel):
    title: str = Field(min_length=1, max_length=100)
    overview: str = Field(min_length=1, max_length=240)
    points: list[str] = Field(min_length=2, max_length=3)
    practical: str = Field(min_length=1, max_length=240)
    detail: str = Field(min_length=1, max_length=900)
    question: str = Field(default="", max_length=150)
    diagram: Diagram | None = None

    @model_validator(mode="after")
    def validate_points(self):
        if any(not point.strip() or len(point) > 180 for point in self.points):
            raise ValueError("points must be 1–180 characters")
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
