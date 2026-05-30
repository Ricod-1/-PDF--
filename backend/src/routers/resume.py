import hashlib
import logging

from fastapi import APIRouter, UploadFile, File, Form, HTTPException
from fastapi.responses import JSONResponse

from ..models.schemas import ParseResponse, MatchResponse, ErrorResponse, ResumeData
from ..services.pdf_parser import extract_text_from_pdf
from ..services.text_processor import clean_text, segment_text
from ..services.ai_service import extract_info
from ..services.matcher import analyze_match
from ..services.cache import get_cache, set_cache
from ..config import settings

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/resume", tags=["resume"])


def _compute_file_hash(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()[:16]


@router.post("/parse", response_model=ParseResponse)
async def parse_resume(file: UploadFile = File(...)):
    """上传并解析简历 PDF，返回结构化信息。"""
    # 校验文件类型
    if not file.filename or not file.filename.lower().endswith(".pdf"):
        raise HTTPException(status_code=400, detail="仅支持 PDF 格式文件")

    # 读取文件内容
    file_bytes = await file.read()
    if len(file_bytes) > settings.MAX_FILE_SIZE:
        raise HTTPException(status_code=400, detail="文件大小超过 10MB 限制")
    if len(file_bytes) == 0:
        raise HTTPException(status_code=400, detail="文件为空")

    file_hash = _compute_file_hash(file_bytes)

    # 尝试从缓存读取
    cached = await get_cache("parsed", file_hash)
    if cached:
        return ParseResponse(
            resume_id=file_hash,
            filename=file.filename,
            parsed=ResumeData(**cached["parsed"]),
        )

    # PDF 解析
    try:
        raw_text = extract_text_from_pdf(file_bytes)
    except Exception as e:
        logger.exception("PDF 解析失败")
        raise HTTPException(status_code=422, detail=f"PDF 解析失败: {str(e)}")

    if not raw_text.strip():
        raise HTTPException(status_code=422, detail="未能从 PDF 中提取到文本内容")

    # 文本清洗
    cleaned = clean_text(raw_text)
    segments = segment_text(cleaned)
    logger.info(f"文本分段数: {len(segments)}")

    # AI 提取信息
    try:
        parsed = await extract_info(cleaned)
    except Exception as e:
        logger.exception("AI 信息提取失败")
        raise HTTPException(status_code=502, detail=f"信息提取失败: {str(e)}")

    # 写入缓存（不含 raw_text 以节约空间）
    try:
        await set_cache("parsed", file_hash, {"parsed": parsed.model_dump()})
    except Exception:
        pass

    return ParseResponse(
        resume_id=file_hash,
        filename=file.filename,
        parsed=parsed,
    )


@router.post("/match", response_model=MatchResponse)
async def match_resume_endpoint(
    file: UploadFile = File(...),
    job_description: str = Form("请提供岗位需求描述（JD）"),
):
    """上传简历并与岗位需求匹配评分。"""
    # 解析简历
    if not file.filename or not file.filename.lower().endswith(".pdf"):
        raise HTTPException(status_code=400, detail="仅支持 PDF 格式文件")

    file_bytes = await file.read()
    if len(file_bytes) > settings.MAX_FILE_SIZE:
        raise HTTPException(status_code=400, detail="文件大小超过 10MB 限制")

    file_hash = _compute_file_hash(file_bytes)
    cache_key = f"{file_hash}:{hashlib.sha256(job_description.encode()).hexdigest()[:16]}"

    # 尝试缓存
    cached = await get_cache("match", cache_key)
    if cached:
        return MatchResponse(
            resume_id=file_hash,
            filename=file.filename,
            parsed=ResumeData(**cached["parsed"]),
            job_description=job_description,
            match=cached["match"],
            cached=True,
        )

    # PDF 解析
    try:
        raw_text = extract_text_from_pdf(file_bytes)
    except Exception as e:
        raise HTTPException(status_code=422, detail=f"PDF 解析失败: {str(e)}")

    cleaned = clean_text(raw_text)

    # AI 提取
    try:
        parsed = await extract_info(cleaned)
    except Exception as e:
        raise HTTPException(status_code=502, detail=f"信息提取失败: {str(e)}")

    # 匹配评分
    try:
        match_result = await analyze_match(parsed, job_description, use_ai=True)
    except Exception as e:
        logger.exception("匹配评分失败")
        raise HTTPException(status_code=502, detail=f"匹配评分失败: {str(e)}")

    # 缓存
    try:
        await set_cache("match", cache_key, {
            "parsed": parsed.model_dump(),
            "match": match_result,
        })
    except Exception:
        pass

    return MatchResponse(
        resume_id=file_hash,
        filename=file.filename,
        parsed=parsed,
        job_description=job_description,
        match=match_result,
        cached=False,
    )


@router.get("/health")
async def health():
    return {"status": "ok", "service": "resume-analyzer"}
