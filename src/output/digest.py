"""Telegram digest formatter — splits long messages and handles Markdown limits."""

from __future__ import annotations

_TG_MAX_LEN = 4000


def format_for_telegram(digest_text: str) -> list[str]:
    """Split a digest into Telegram-safe message chunks.

    Telegram limits messages to ~4096 chars. We split on section boundaries
    (markdown headers) to keep messages coherent.
    """
    if len(digest_text) <= _TG_MAX_LEN:
        return [digest_text]

    chunks: list[str] = []
    current = ""

    lines = digest_text.split("\n")
    for line in lines:
        is_header = line.strip().startswith("#")
        would_exceed = len(current) + len(line) + 1 > _TG_MAX_LEN

        if would_exceed and current:
            if is_header:
                chunks.append(current.strip())
                current = line + "\n"
            else:
                split_point = current.rfind("\n\n")
                if split_point > 0:
                    chunks.append(current[:split_point].strip())
                    current = current[split_point:].strip() + "\n" + line + "\n"
                else:
                    chunks.append(current.strip())
                    current = line + "\n"
        else:
            current += line + "\n"

    if current.strip():
        chunks.append(current.strip())

    if len(chunks) > 1:
        labeled: list[str] = []
        for i, chunk in enumerate(chunks):
            label = f"({i + 1}/{len(chunks)})\n\n" if i > 0 else ""
            labeled.append(label + chunk)
        return labeled

    return chunks
