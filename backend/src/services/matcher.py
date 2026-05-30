"""关键词匹配 + AI 评分的混合匹配服务。"""
import re
from typing import Any

from ..models.schemas import ResumeData
from .ai_service import match_resume


def extract_keywords(jd: str) -> list[str]:
    """从岗位描述中提取关键词（技能词、技术栈等）。"""
    # 常见技术关键词列表
    tech_keywords = [
        "python", "java", "go", "rust", "c++", "c#", "javascript", "typescript",
        "react", "vue", "angular", "node", "django", "flask", "spring",
        "docker", "kubernetes", "k8s", "aws", "azure", "gcp", "阿里云",
        "mysql", "postgresql", "redis", "mongodb", "elasticsearch",
        "tensorflow", "pytorch", "机器学习", "深度学习", "nlp",
        "git", "linux", "ci/cd", "devops", "微服务", "分布式",
        "kafka", "rabbitmq", "nginx", "restful", "graphql",
        "html", "css", "webpack", "vite", "jest", "pytest",
    ]

    jd_lower = jd.lower()
    found = set()

    # 基于关键词表匹配
    for kw in tech_keywords:
        if kw.lower() in jd_lower:
            found.add(kw)

    # 提取大写缩写（如 AWS, GCP, CI/CD 等）
    acronyms = re.findall(r"\b[A-Z]{2,}(?:/[A-Z]+)*\b", jd)
    found.update(a.lower() for a in acronyms)

    return sorted(found)


def simple_skill_match(parsed: ResumeData, keywords: list[str]) -> dict[str, Any]:
    """基于关键词的简单技能匹配。"""
    combined = parsed.raw_text.lower()
    details = []
    matched_count = 0

    for kw in keywords:
        is_matched = kw.lower() in combined
        if is_matched:
            matched_count += 1
        details.append({"skill": kw, "required": True, "matched": is_matched})

    rate = round(matched_count / len(keywords) * 100, 1) if keywords else 0
    return {
        "skill_match_rate": rate,
        "skill_match_details": details,
    }


async def analyze_match(
    parsed: ResumeData,
    job_description: str,
    use_ai: bool = True,
) -> dict[str, Any]:
    """综合匹配分析：关键词匹配 + AI 评分。"""
    keywords = extract_keywords(jd=job_description)
    simple_result = simple_skill_match(parsed, keywords)

    if use_ai:
        try:
            ai_result = await match_resume(parsed, job_description)
            # 混合评分：AI 评分与关键词评分加权
            return {
                "overall_score": round(ai_result.get("overall_score", 0), 1),
                "skill_match_rate": round(ai_result.get("skill_match_rate", 0), 1),
                "experience_relevance": round(ai_result.get("experience_relevance", 0), 1),
                "skill_match_details": simple_result["skill_match_details"],
                "analysis": ai_result.get("analysis", ""),
            }
        except Exception as e:
            logger.warning("AI 匹配评分失败，降级到纯关键词匹配: %s", e)

    # 纯关键词匹配作为降级方案
    return {
        "overall_score": simple_result["skill_match_rate"],
        "skill_match_rate": simple_result["skill_match_rate"],
        "experience_relevance": 0.0,
        "skill_match_details": simple_result["skill_match_details"],
        "analysis": "基于关键词匹配的初步评分（AI 评分不可用）。",
    }
