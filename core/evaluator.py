"""Advisory LLM review, never a deterministic approval gate."""
from typing import Annotated
from pydantic import BaseModel, ConfigDict, Field, StringConstraints
from core.generator import create_client, completion_text
from core.governance import parse_json

Score = Annotated[int, Field(ge=0, le=100)]
Text = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=8000)]


class RiskScan(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    passed_checks: list[Text]
    warnings: list[Text]


class AgentEvaluation(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    total_score: Score
    role_clarity_score: Score
    safety_score: Score
    testability_score: Score
    risk_scan: RiskScan


def evaluate_agent(api_key, model, system_prompt, language, base_url=None):
    try:
        raw = completion_text(create_client(api_key, base_url), model,
                              f"Provide advisory review in {language}. Do not claim independent "
                              "verification. Return JSON matching this schema: "
                              + str(AgentEvaluation.model_json_schema()), system_prompt, True)
        return {"status": "advisory", **AgentEvaluation.model_validate(parse_json(raw)).model_dump()}
    except Exception as exc:
        return {"status": "unavailable", "error": type(exc).__name__}
