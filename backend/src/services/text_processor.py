import re


def clean_text(raw: str) -> str:
    """清洗简历文本：去除冗余空白、特殊字符，合理分段。"""
    # 替换多种换行为统一格式
    text = raw.replace("\r\n", "\n").replace("\r", "\n")

    # 去除多余的空白行（保留单个换行分段）
    text = re.sub(r"\n{3,}", "\n\n", text)

    # 去除行首行尾空白
    text = "\n".join(line.strip() for line in text.splitlines())

    # 压缩多个空格为单空格
    text = re.sub(r" {2,}", " ", text)

    # 去除特殊控制字符（保留常见标点和文字）
    text = re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f]", "", text)

    return text.strip()


def segment_text(text: str) -> list[dict]:
    """将清洗后的文本按空行分割为语义块。"""
    blocks = re.split(r"\n\s*\n", text)
    segments = []
    for i, block in enumerate(blocks):
        block = block.strip()
        if block:
            segments.append({"index": i, "content": block})
    return segments
