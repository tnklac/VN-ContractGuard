"""PII masking for Vietnamese contracts (CCCD/CMND, phone, email, bank account)."""

from __future__ import annotations

import re


class PIIMasker:
    """Masks sensitive personal identifiable information in Vietnamese contract text."""

    _EMAIL_RE = re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b")

    _PHONE_RE = re.compile(
        r"(?<!\d)(?:\+84|84|0)[\s.-]?(?:3|5|7|8|9)\d(?:[\s.-]?\d){7}(?!\d)"
    )

    _BANK_CONTEXT_RE = re.compile(
        r"(?i)((?:số\s*tài\s*khoản|tài\s*khoản(?:\s*ngân\s*hàng)?|STK|TK)\s*(?:số|:|là)?\s*)"
        r"(\d(?:[\s.-]?\d){7,17})(?!\d)"
    )

    _CCCD_CONTEXT_RE = re.compile(
        r"(?i)((?:CCCD|CMND|căn\s*cước(?:\s*công\s*dân)?|chứng\s*minh\s*(?:nhân\s*dân)?)\s*(?:số|:|là)?\s*)"
        r"(\d{9}(?:\d{3})?)(?!\d)"
    )

    _STANDALONE_CCCD_RE = re.compile(r"(?<!\d)(\d{12}|\d{9})(?!\d)")

    def mask(self, text: str) -> tuple[str, int, dict[str, str]]:
        """Mask PII in text and return (masked_text, masked_count, mapping)."""
        if not text:
            return text, 0, {}

        mapping: dict[str, str] = {}
        counters = {"EMAIL": 0, "PHONE": 0, "BANK_ACCOUNT": 0, "CCCD": 0}

        def _register(kind: str, original: str) -> str:
            counters[kind] += 1
            token = f"[{kind}_{counters[kind]}]"
            mapping[token] = original
            return token

        masked = self._EMAIL_RE.sub(lambda m: _register("EMAIL", m.group(0)), text)

        masked = self._BANK_CONTEXT_RE.sub(
            lambda m: f"{m.group(1)}{_register('BANK_ACCOUNT', m.group(2))}",
            masked,
        )

        masked = self._CCCD_CONTEXT_RE.sub(
            lambda m: f"{m.group(1)}{_register('CCCD', m.group(2))}",
            masked,
        )

        masked = self._PHONE_RE.sub(lambda m: _register("PHONE", m.group(0)), masked)

        def _replace_standalone_cccd(match: re.Match[str]) -> str:
            val = match.group(1)
            end_pos = match.end()
            trailing = masked[end_pos : end_pos + 15].lower()
            if any(unit in trailing for unit in ("đồng", "vnd", "vnđ", "triệu", "nghìn")):
                return val
            return _register("CCCD", val)

        masked = self._STANDALONE_CCCD_RE.sub(_replace_standalone_cccd, masked)

        total_masked = sum(counters.values())
        return masked, total_masked, mapping

    def unmask(self, masked_text: str, mapping: dict[str, str]) -> str:
        """Restore masked tokens back to original values."""
        result = masked_text
        for token, original in mapping.items():
            result = result.replace(token, original)
        return result
