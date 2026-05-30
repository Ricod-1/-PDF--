import json
import logging
from typing import Any, Optional

from openai import AsyncOpenAI

from ..config import settings
from ..models.schemas import BasicInfo, JobIntent, BackgroundInfo, ResumeData

logger = logging.getLogger(__name__)

_client: Optional[AsyncOpenAI] = None


def _get_client() -> AsyncOpenAI:
    global _client
    if _client is None:
        _client = AsyncOpenAI(
            api_key=settings.AI_API_KEY,
            base_url=settings.AI_BASE_URL,
        )
    return _client


EXTRACT_SYSTEM_PROMPT = """你是一个专业的简历解析助手。从简历文本中提取关键信息，以 JSON 格式返回。

必须包含以下字段：
{
  "basic_info": {
    "name": "姓名",
    "phone": "电话号码",
    "email": "邮箱",
    "address": "地址"
  },
  "job_intent": {
    "expected_position": "求职意向/期望职位",
    "expected_salary": "期望薪资"
  },
  "background_info": {
    "work_years": "工作年限",
    "education": "学历背景（学校+专业+学位）",
    "project_experience": ["项目经历列表"]
  }
}

未找到的字段设为 null。只返回 JSON，不要额外说明。"""


MATCH_SYSTEM_PROMPT = """你是一个专业的简历匹配分析助手。分析简历与岗位需求的匹配程度，从以下几个维度评分（0-100）：

1. 技能匹配率：简历中的技能与 JD 所需技能的匹配比例
2. 经验相关性：工作经验和项目经历与岗位的相关程度
3. 综合评分：整体匹配度

返回 JSON 格式：
{
  "overall_score": 综合评分,
  "skill_match_rate": 技能匹配率,
  "experience_relevance": 经验相关性,
  "skill_match_details": [
    {"skill": "技能名", "required": true, "matched": true}
  ],
  "analysis": "详细分析说明（中文，100-200字）"
}

只返回 JSON，不要额外说明。"""


async def _call_llm(system: str, user: str) -> dict[str, Any]:
    """调用 LLM 并返回解析后的 JSON。"""
    client = _get_client()
    resp = await client.chat.completions.create(
        model=settings.AI_MODEL,
        messages=[
            {"role": "system", "content": system},
            {"role": "user", "content": user},
        ],
        response_format={"type": "json_object"},
        temperature=0.1,
        max_tokens=2048,
    )
    content = resp.choices[0].message.content
    if not content:
        raise ValueError("LLM 返回空内容")
    return json.loads(content)


async def extract_info(text: str) -> ResumeData:
    """从清洗后的文本中提取结构化简历信息。"""
    result = await _call_llm(EXTRACT_SYSTEM_PROMPT, f"请解析以下简历：\n\n{text}")

    basic = result.get("basic_info", {})
    job = result.get("job_intent", {})
    bg = result.get("background_info", {})

    proj_exp = bg.get("project_experience")
    if isinstance(proj_exp, str):
        proj_exp = [proj_exp]

    return ResumeData(
        raw_text=text,
        basic_info=BasicInfo(
            name=basic.get("name"),
            phone=basic.get("phone"),
            email=basic.get("email"),
            address=basic.get("address"),
        ),
        job_intent=JobIntent(
            expected_position=job.get("expected_position"),
            expected_salary=job.get("expected_salary"),
        ) if job.get("expected_position") or job.get("expected_salary") else None,
        background_info=BackgroundInfo(
            work_years=bg.get("work_years"),
            education=bg.get("education"),
            project_experience=proj_exp if proj_exp else None,
        ) if bg.get("work_years") or bg.get("education") or proj_exp else None,
    )


async def match_resume(parsed: ResumeData, job_description: str) -> dict[str, Any]:
    """将简历与岗位需求匹配并评分。"""
    user_prompt = (
        f"## 简历信息\n\n"
        f"基本信息：{parsed.basic_info.model_dump_json()}\n"
        f"求职意向：{parsed.job_intent.model_dump_json() if parsed.job_intent else '无'}\n"
        f"背景信息：{parsed.background_info.model_dump_json() if parsed.background_info else '无'}\n"
        f"原始文本：{parsed.raw_text[:3000]}\n\n"
        f"## 岗位需求\n\n{job_description}"
    )
    return await _call_llm(MATCH_SYSTEM_PROMPT, user_prompt)
