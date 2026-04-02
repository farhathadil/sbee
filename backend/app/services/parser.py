from __future__ import annotations

import csv
import io
import re
from dataclasses import dataclass

import pdfplumber


LINE_SPLIT_PATTERNS = [
    re.compile(r"^\s*([A-Za-z][A-Za-z\-\' ]{1,80})\s*[-:–]\s*(.+)$"),
    re.compile(r"^\s*([A-Za-z][A-Za-z\-\' ]{1,80})\s{2,}(.+)$"),
]


@dataclass
class ParsedLine:
    line_no: int
    raw_line: str
    word: str | None
    meaning: str | None
    confidence: float


def normalize_word(raw: str) -> str:
    return re.sub(r"\s+", " ", raw.strip()).lower()


def clean_word(raw: str) -> str:
    value = re.sub(r"^[\d\)\.\-\s]+", "", raw.strip())
    return re.sub(r"\s+", " ", value)


def parse_pair(line: str) -> tuple[str | None, str | None, float]:
    for idx, pattern in enumerate(LINE_SPLIT_PATTERNS):
        match = pattern.match(line)
        if not match:
            continue
        word = clean_word(match.group(1))
        meaning = match.group(2).strip()
        confidence = 0.95 if idx == 0 else 0.8
        if len(word) < 2 or len(meaning) < 3:
            return None, None, 0.1
        return word, meaning, confidence

    fallback = re.split(r"\s+-\s+|\s+:\s+", line, maxsplit=1)
    if len(fallback) == 2:
        word, meaning = clean_word(fallback[0]), fallback[1].strip()
        if word and meaning:
            return word, meaning, 0.55

    return None, None, 0.1


def extract_text_lines(file_bytes: bytes) -> tuple[list[str], int]:
    lines: list[str] = []
    with pdfplumber.open(io.BytesIO(file_bytes)) as pdf:
        for page in pdf.pages:
            text = page.extract_text() or ""
            for row in text.splitlines():
                cleaned = re.sub(r"\s+", " ", row).strip()
                if cleaned:
                    lines.append(cleaned)
        return lines, len(pdf.pages)


def parse_pdf(file_bytes: bytes) -> tuple[list[ParsedLine], int]:
    rows, page_count = extract_text_lines(file_bytes)
    parsed: list[ParsedLine] = []
    for i, line in enumerate(rows, start=1):
        word, meaning, confidence = parse_pair(line)
        parsed.append(ParsedLine(line_no=i, raw_line=line, word=word, meaning=meaning, confidence=confidence))
    return parsed, page_count


def parse_csv(file_bytes: bytes) -> tuple[list[ParsedLine], int]:
    text = file_bytes.decode("utf-8-sig", errors="ignore")
    reader = csv.reader(io.StringIO(text))
    parsed: list[ParsedLine] = []

    for line_no, row in enumerate(reader, start=1):
        cleaned = [re.sub(r"\s+", " ", cell).strip() for cell in row]
        if not any(cleaned):
            continue

        joined = " | ".join(cell for cell in cleaned if cell)
        lowered = [cell.lower() for cell in cleaned]

        if any("word" == cell for cell in lowered) and any("meaning" == cell for cell in lowered):
            continue
        if cleaned[0].lower().startswith("hiriya school"):
            continue

        word = None
        meaning = None

        if len(cleaned) >= 3:
            word = cleaned[1]
            meaning = cleaned[2]
        elif len(cleaned) == 2:
            word = cleaned[0]
            meaning = cleaned[1]

        if word:
            word = clean_word(word)
        if meaning:
            meaning = meaning.strip()

        confidence = 0.99 if word and meaning else 0.1
        parsed.append(
            ParsedLine(
                line_no=line_no,
                raw_line=joined,
                word=word or None,
                meaning=meaning or None,
                confidence=confidence,
            )
        )

    return parsed, 1
