"""Disposable fixtures for interactive use. This module makes no database writes."""
from typing import Literal
from pydantic import BaseModel, ConfigDict, Field
from .dataset import fixture
from .policies import execute

class Prompt(BaseModel):
    model_config=ConfigDict(extra="forbid",str_strip_whitespace=True)
    text: str=Field(min_length=1,max_length=600)
    customer: int=Field(default=1,ge=1,le=4)
    record: Literal["transaction","invoice","profile"]="transaction"
    condition: Literal["normal","permission","owner","timeout","outage","malformed","duplicate",
                       "lost_ack","matches","eligibility"]="normal"
    agents: list[Literal["A","B","C"]]=Field(default_factory=lambda:list("ABC"),min_length=1,max_length=3)

def sandbox(customer: int, record: str, condition: str) -> dict:
    return fixture(customer,{"transaction":"status","invoice":"invoice","profile":"profile"}[record],condition)

def play(prompt: Prompt) -> dict:
    ctx=sandbox(prompt.customer,prompt.record,prompt.condition)
    return {"context":ctx,"runs":{a:execute(a,prompt.text,ctx) for a in prompt.agents}}
