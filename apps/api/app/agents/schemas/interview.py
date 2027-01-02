from pydantic import BaseModel, Field


class OutlineLine(BaseModel):
    text: str = Field(description="one short sentence")
    sources: list[str] = Field(description="IDs of the resume lines that prove it")


class Outline(BaseModel):
    situation: OutlineLine
    task: OutlineLine
    action: OutlineLine
    result: OutlineLine


class LikelyQuestion(BaseModel):
    question: str
    asked_id: str | None = Field(description="ID of the recorded question this brings back, such as Q2; else null")
    why: str = Field(description="what makes it likely, one short sentence")
    outline: Outline | None = Field(description="only for questions about past work that the resume can answer")


class InterviewPack(BaseModel):
    questions: list[LikelyQuestion] = Field(description="6 to 8, the most likely first")
    not_enough: str | None = Field(description="what is missing, only when the list is empty")


class AnswerSentence(BaseModel):
    text: str = Field(description="one spoken sentence")
    sources: list[str] = Field(description='IDs of resume lines that prove it, or "answer" for the person\'s own words')


class SpokenAnswer(BaseModel):
    sentences: list[AnswerSentence] = Field(description="4 to 7")
    not_enough: str | None = Field(description="what the person should add, only when nothing can be written")


class TopicName(BaseModel):
    topic: str = Field(description="one to three words")


class FollowUps(BaseModel):
    questions: list[str] = Field(description="3 to 5 questions")
