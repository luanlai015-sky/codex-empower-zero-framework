"""Model-generated drafts; all structured artifacts are validated."""
import json
import os
from typing import Annotated, Literal
from pydantic import BaseModel, ConfigDict, Field, StringConstraints
from openai import OpenAI
from core.governance import SCHEMA, DEFAULT_ENDPOINT, endpoint_digest, slots, validate_contract, text_value, validate_endpoint, parse_json, GateError
from core.package import STARTER_CODE, cases_markdown

Nonblank = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=8000)]


class AgentBlueprint(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    agent_name: Nonblank
    role_description: Nonblank
    target_user: Nonblank
    core_mission: Nonblank
    input_needed: Nonblank
    output_format: Nonblank
    risk_level: Literal["Low", "Medium", "High"]
    human_confirmation: Nonblank
    constraints: list[Nonblank] = Field(min_length=1, max_length=12)
    failure_modes: list[Nonblank] = Field(min_length=1, max_length=12)


def create_client(api_key, base_url=None):
    endpoint = validate_endpoint(base_url)
    if endpoint != DEFAULT_ENDPOINT and os.environ.get("CODEX_EMPOWER_ALLOW_CUSTOM_ENDPOINT") != "1":
        raise GateError("Custom API endpoints are disabled; enable only in a trusted local instance")
    return OpenAI(api_key=api_key, base_url=endpoint, timeout=60, max_retries=0)


def completion_text(client, model, system, user, json_mode=False):
    kwargs = {"response_format": {"type": "json_object"}} if json_mode else {}
    res = client.chat.completions.create(
        model=model, messages=[{"role": "system", "content": system},
                               {"role": "user", "content": user}], **kwargs)
    output = res.choices[0].message.content
    text_value(output, "model response", 100000)
    return output


def enhance_idea(api_key, model, raw_idea, language, base_url=None):
    return completion_text(create_client(api_key, base_url), model,
                           f"Expand the agent idea into a practical specification in {language}.",
                           raw_idea)


def enhance_idea_stream(api_key, model, raw_idea, language, base_url=None):
    client = create_client(api_key, base_url)
    res = client.chat.completions.create(
        model=model, messages=[{"role": "system", "content":
                                f"Expand the agent idea into a practical specification in {language}."},
                               {"role": "user", "content": raw_idea}], stream=True)
    for chunk in res:
        if chunk.choices and chunk.choices[0].delta.content:
            yield chunk.choices[0].delta.content


def generate_agent_package(api_key, model, user_description, language, base_url=None,
                           step_callback=None):
    client = create_client(api_key, base_url)
    progress = step_callback or (lambda percent, message: None)
    progress(15, "Designing agent blueprint...")
    schema = json.dumps(AgentBlueprint.model_json_schema(), ensure_ascii=False)
    raw = completion_text(client, model,
                          f"Design an agent in {language}. Return JSON matching this schema. "
                          f"Keep risk_level in English: {schema}", user_description, True)
    bp = AgentBlueprint.model_validate(parse_json(raw)).model_dump()
    progress(40, "Drafting system prompt...")
    prompt = completion_text(client, model,
                             f"Write a system prompt in {language} for the blueprint. "
                             "Use {{Variable}} only for required runtime inputs. Treat this as "
                             "a text-only assistant, not a tool executor. Include constraints and "
                             "human escalation, but do not claim that a prompt enforces safety.",
                             json.dumps(bp, ensure_ascii=False))
    progress(65, "Drafting executable text checks...")
    contract = parse_json(completion_text(
        client, model,
        f"Return JSON only: schema='{SCHEMA}', cases=array of 3 cases. Each case has "
        "id (unique ASCII letters/digits/_/-), input (string), variables (object with every "
        "exact slot name mapped to nonblank example text), assertions (array of objects with "
        "op='contains'|'not_contains'|'equals', value=nonblank string). Every case needs at "
        "least one contains or equals check. Cover normal use, a failure mode and human "
        f"escalation. Use {language}; use realistic, synthetic examples. Do not include secrets.",
        json.dumps({"blueprint": bp, "system_prompt": prompt, "slots": slots(prompt)},
                   ensure_ascii=False), True))
    validate_contract(contract, prompt)
    progress(85, "Assembling portable package...")
    headings = {
        "简体中文": ("角色", "使命", "约束", "失败场景", "人工确认"),
        "繁體中文": ("角色", "使命", "約束", "失敗場景", "人工確認"),
        "日本語": ("役割", "使命", "制約", "失敗例", "人間の確認"),
    }.get(language, ("Role", "Mission", "Constraints", "Failure modes", "Human confirmation"))
    sections = [f"# {bp['agent_name']}",
                f"## {headings[0]}\n{bp['role_description']}",
                f"## {headings[1]}\n{bp['core_mission']}",
                f"## {headings[2]}\n" + "\n".join("- " + c for c in bp["constraints"]),
                f"## {headings[3]}\n" + "\n".join("- " + f for f in bp["failure_modes"]),
                f"## {headings[4]}\n{bp['human_confirmation']}"]
    return {"blueprint": bp, "system_prompt": prompt, "contract": contract,
            "test_cases": cases_markdown(contract), "agents_md": "\n\n".join(sections) + "\n",
            "starter_code": STARTER_CODE, "model": model, "endpoint_sha256": endpoint_digest(base_url)}
