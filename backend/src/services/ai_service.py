import asyncio
import json
import logging
from typing import Any, Optional

from openai import APIConnectionError, AsyncOpenAI

from ..config import settings
from ..models.schemas import BasicInfo, JobIntent, BackgroundInfo, ResumeData

logger = logging.getLogger(__name__)

_client: Optional[AsyncOpenAI] = None
_client_loop_id: Optional[int] = None


def _get_client() -> AsyncOpenAI:
    """获取或创建 AsyncOpenAI 客户端。

    在函数计算环境下，容器复用时连接池中的 TCP 连接可能已被 NAT
    网关断开，导致约 50% 的请求出现 Connection error。通过检测事件
    循环变化 + 设置短 keepalive 来避免过期连接被复用。
    """
    global _client, _client_loop_id

    # 检测当前事件循环是否变化（FC 环境下可能切换）
    try:
        current_loop_id = id(asyncio.get_running_loop())
    except RuntimeError:
        current_loop_id = None

    if _client is None or _client_loop_id != current_loop_id:
        if _client is not None:
            logger.info("事件循环变化，重新创建 AI 客户端")
            # 尝试关闭旧客户端（best effort）
            try:
                _client.close()
            except Exception:
                pass

        _client = AsyncOpenAI(
            api_key=settings.AI_API_KEY,
            base_url=settings.AI_BASE_URL,
            timeout=60.0,       # 总超时 60 秒（LLM 响应可能较慢）
            max_retries=3,       # SDK 层重试（覆盖 429/5xx）
        )
        _client_loop_id = current_loop_id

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
    """调用 LLM 并返回解析后的 JSON。

    内置应用层重试：在 FC 环境下，连接池中的过期连接可能导致
    Connection error。当发生连接错误时，关闭旧客户端并重试，
    确保使用全新的 TCP 连接。
    """
    global _client, _client_loop_id

    last_error: Optional[Exception] = None
    max_app_retries = 2  # 应用层最多额外重试 2 次

    for attempt in range(max_app_retries + 1):
        client = _get_client()
        try:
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

        except APIConnectionError as e:
            last_error = e
            logger.warning(
                f"AI API 连接失败 (第 {attempt + 1}/{max_app_retries + 1} 次): {e}"
            )
            # 连接错误时，关闭旧客户端以清除过期连接池
            if _client is not None:
                try:
                    _client.close()
                except Exception:
                    pass
                _client = None
                _client_loop_id = None

            if attempt < max_app_retries:
                await asyncio.sleep(0.5 * (attempt + 1))  # 递增等待
            else:
                raise

        except Exception as e:
            # 非连接错误（如 JSON 解析错误），直接抛出不重试
            raise


async def extract_info(text: str) -> ResumeData:
    """从清洗后的文本中提取结构化简历信息。"""
    result = await _call_llm(EXTRACT_SYSTEM_PROMPT, f"请解析以下简历：\n\n{text}")

    basic = result.get("basic_info", {})
    job = result.get("job_intent", {})
    bg = result.get("background_info", {})

    # 类型修正：AI 有时返回数字而非字符串，Pydantic v2 严格模式下会校验失败
    def _safe_str(v):
        if v is None:
            return None
        return str(v)

    def _safe_str_list(v):
        if v is None:
            return None
        if isinstance(v, str):
            return [v]
        if isinstance(v, list):
            return [_safe_str(x) for x in v]
        return None

    proj_exp = _safe_str_list(bg.get("project_experience"))

    return ResumeData(
        raw_text=text,
        basic_info=BasicInfo(
            name=_safe_str(basic.get("name")),
            phone=_safe_str(basic.get("phone")),
            email=_safe_str(basic.get("email")),
            address=_safe_str(basic.get("address")),
        ),
        job_intent=JobIntent(
            expected_position=_safe_str(job.get("expected_position")),
            expected_salary=_safe_str(job.get("expected_salary")),
        ) if job.get("expected_position") or job.get("expected_salary") else None,
        background_info=BackgroundInfo(
            work_years=_safe_str(bg.get("work_years")),
            education=_safe_str(bg.get("education")),
            project_experience=proj_exp,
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
