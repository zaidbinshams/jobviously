"""A resume layout the user uploaded as LaTeX, and what Gemini returns when asked to turn it into a template."""

from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class CustomLayout(BaseModel):
    """The layout a user uploaded, as shown on the tailored page."""

    name: str = Field(description="The name of the file that was uploaded.")
    created_at: datetime
    pages: int = Field(description="How many pages the whole profile takes in this layout.")
    notes: list[str] = Field(
        description="Things worth knowing: what was changed in the file, and details the layout does not show."
    )
    left_out: list[str] = Field(description="Sections of the profile that this layout has no place for.")


class LayoutStatus(BaseModel):
    """Whether this session has an uploaded layout."""

    custom: CustomLayout | None


class ProposedTemplate(BaseModel):
    """Gemini's answer: the uploaded file turned into a template."""

    model_config = ConfigDict(extra="forbid")

    template: str = Field(
        description="The complete LaTeX document, with the resume's own content replaced by placeholders."
    )