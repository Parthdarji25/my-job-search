from pydantic import BaseModel, Field


class LineEdit(BaseModel):
    line_id: str = Field(description="ID of the line to change, such as L12")
    new_text: str = Field(description="the whole new line")
    sources: list[str] = Field(description="IDs of the lines that prove the new wording")
    why: str = Field(description="which wish of the job this answers, one short sentence")


class ResumeEdits(BaseModel):
    edits: list[LineEdit] = Field(description="at most 8, the most useful first")
    not_enough: str | None = Field(description="why nothing can be changed, only when the list is empty")


class LetterSentence(BaseModel):
    text: str = Field(description="one sentence")
    sources: list[str] = Field(description="IDs of the resume lines that prove it; empty when it claims nothing")


class LetterParagraph(BaseModel):
    sentences: list[LetterSentence]


class CoverLetter(BaseModel):
    paragraphs: list[LetterParagraph] = Field(description="three, without greeting and signature")
    not_enough: str | None = Field(description="why no letter can be written, only when the list is empty")
