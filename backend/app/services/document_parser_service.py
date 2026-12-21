import io
import re
import zipfile
from pathlib import Path
from xml.etree import ElementTree as ET

from fastapi import HTTPException, status

MAX_TRANSCRIPT_DOC_BYTES = 5 * 1024 * 1024  # 5 MB upload limit
MAX_DOCX_XML_BYTES = 10 * 1024 * 1024  # 10 MB uncompressed XML guard (zip bomb protection)
ALLOWED_DOC_EXTENSIONS = {".txt", ".md", ".docx", ".vtt", ".srt"}

_SRT_VTT_TIMESTAMP_RE = re.compile(
    r"^\s*\d{0,2}:?\d{2}:\d{2}[.,]\d{3}\s*-->\s*\d{0,2}:?\d{2}:\d{2}[.,]\d{3}.*$"
)
_WORD_NS = {"w": "http://schemas.openxmlformats.org/wordprocessingml/2006/main"}


def _clean_caption_lines(text: str) -> str:
    cleaned_lines: list[str] = []
    for raw_line in text.splitlines():
        line = raw_line.strip()
        if not line:
            continue
        if line.upper().startswith("WEBVTT"):
            continue
        if line.isdigit():
            continue
        if _SRT_VTT_TIMESTAMP_RE.match(line):
            continue
        cleaned_lines.append(line)
    return "\n".join(cleaned_lines)


def _extract_docx_text(raw_bytes: bytes) -> str:
    try:
        with zipfile.ZipFile(io.BytesIO(raw_bytes)) as zf:
            if "word/document.xml" not in zf.namelist():
                raise ValueError("Invalid .docx file: missing word/document.xml.")
            info = zf.getinfo("word/document.xml")
            if info.file_size > MAX_DOCX_XML_BYTES:
                raise ValueError("Document XML content exceeds safe size limit.")
            xml_bytes = zf.read("word/document.xml")
    except zipfile.BadZipFile:
        raise ValueError("Corrupted or invalid .docx archive.")

    try:
        root = ET.fromstring(xml_bytes)
    except ET.ParseError as exc:
        raise ValueError(f"Could not parse .docx XML content: {exc}")

    paragraphs: list[str] = []
    for p in root.iter(f"{{{_WORD_NS['w']}}}p"):
        parts: list[str] = []
        for elem in p.iter():
            tag = elem.tag
            if tag == f"{{{_WORD_NS['w']}}}t" and elem.text:
                parts.append(elem.text)
            elif tag == f"{{{_WORD_NS['w']}}}tab":
                parts.append("\t")
            elif tag == f"{{{_WORD_NS['w']}}}br":
                parts.append("\n")
        line = "".join(parts).strip()
        if line:
            paragraphs.append(line)
    return "\n\n".join(paragraphs)


def extract_transcript_from_document(filename: str, raw_bytes: bytes, max_chars: int = 50000) -> dict:
    if len(raw_bytes) > MAX_TRANSCRIPT_DOC_BYTES:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Document is too large. Maximum allowed size is 5 MB.",
        )

    ext = Path(filename or "").suffix.lower()
    if ext not in ALLOWED_DOC_EXTENSIONS:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Unsupported file type. Upload a .txt, .docx, .md, .vtt, or .srt transcript file.",
        )

    try:
        if ext == ".docx":
            text = _extract_docx_text(raw_bytes)
        else:
            decoded = raw_bytes.decode("utf-8-sig", errors="replace")
            text = _clean_caption_lines(decoded) if ext in {".vtt", ".srt"} else decoded
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Could not extract text from document: {exc}",
        )

    cleaned = text.replace("\r\n", "\n").replace("\r", "\n").strip()
    if len(cleaned) < 10:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Document did not contain enough readable transcript text (minimum 10 characters).",
        )

    truncated = False
    original_length = len(cleaned)
    if original_length > max_chars:
        cleaned = cleaned[:max_chars]
        truncated = True

    return {
        "filename": Path(filename or "transcript").name,
        "file_type": ext,
        "transcript": cleaned,
        "character_count": len(cleaned),
        "original_length": original_length,
        "truncated": truncated,
    }
