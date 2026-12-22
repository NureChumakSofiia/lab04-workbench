from typing import Literal
from pydantic import BaseModel, Field


class DockerfileDraft(BaseModel):
    dockerfile: list[str] = Field(description="Dockerfile: one instruction or comment per array item")
    dockerignore: list[str] = Field(description=".dockerignore: one exclusion pattern or comment per array item")
    assumptions: list[str] = Field(description="Assumptions about the application")


class SecurityReview(BaseModel):
    score: int = Field(ge=1, le=5, description="Security score")
    issues: list[str] = Field(description="Security issues")
    recommendations: list[str] = Field(description="Security improvements")


class SizeReview(BaseModel):
    score: int = Field(ge=1, le=5, description="Image size optimization score")
    issues: list[str] = Field(description="Image size optimization issues")
    recommendations: list[str] = Field(description="Image size improvements")


class Verdict(BaseModel):
    decision: Literal["APPROVE", "REVISE"]
    comments: list[str] = Field(description="Required changes")