import fitz  # PyMuPDF


def extract_text_from_pdf(file_bytes: bytes) -> str:
    """从 PDF 字节数据中提取全部文本，支持多页。"""
    doc = fitz.open(stream=file_bytes, filetype="pdf")
    pages_text = []
    for page in doc:
        text = page.get_text()
        if text.strip():
            pages_text.append(text)
    doc.close()
    return "\n\n".join(pages_text)
