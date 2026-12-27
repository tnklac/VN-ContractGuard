"""LLM provider implementations (Gemini, OpenAI-compatible, Ollama, HeuristicOffline)."""

from __future__ import annotations

import asyncio
import json
import re
from typing import Any

import httpx

from vn_contractguard.llm.base import BaseLLMProvider

_RETRYABLE_STATUS = {429, 500, 502, 503, 504}
# Free-tier Gemini allows few requests per minute: a burst would use up every retry
_GEMINI_MAX_CONCURRENCY = 4
_REASONING_PREFIXES = ("o1", "o3", "o4", "gpt-5")


class GeminiProvider(BaseLLMProvider):
    """Google Gemini REST API provider with retry/backoff & token tracking."""

    def __init__(
        self,
        api_key: str,
        model_name: str = "gemini-2.5-flash",
        max_retries: int = 4,
    ) -> None:
        self.api_key = api_key
        self.model_name = model_name
        self.max_retries = max_retries
        self._semaphore = asyncio.Semaphore(_GEMINI_MAX_CONCURRENCY)
        self.total_calls = 0
        self.total_prompt_tokens = 0
        self.total_completion_tokens = 0

    async def generate(
        self,
        prompt: str,
        system_prompt: str = "",
        json_mode: bool = False,
    ) -> str:
        url = (
            f"https://generativelanguage.googleapis.com/v1beta/models/"
            f"{self.model_name}:generateContent"
        )
        headers = {"x-goog-api-key": self.api_key}
        payload: dict[str, Any] = {
            "contents": [{"role": "user", "parts": [{"text": prompt}]}],
        }
        if system_prompt:
            payload["systemInstruction"] = {"parts": [{"text": system_prompt}]}
        if json_mode:
            payload["generationConfig"] = {"responseMimeType": "application/json"}

        last_exc: Exception | None = None
        data: dict[str, Any] = {}
        async with self._semaphore, httpx.AsyncClient(timeout=90.0) as client:
            for attempt in range(self.max_retries + 1):
                try:
                    resp = await client.post(url, json=payload, headers=headers)
                    if resp.status_code in _RETRYABLE_STATUS and attempt < self.max_retries:
                        retry_after = float(resp.headers.get("retry-after", 0) or 0)
                        body_delay = 0.0
                        m_delay = re.search(r'"retryDelay"\s*:\s*"(\d+(?:\.\d+)?)s"', resp.text)
                        if m_delay:
                            body_delay = float(m_delay.group(1)) + 1.0
                        wait_s = max(retry_after, body_delay, min(2.0 ** (attempt + 1), 30.0))
                        await asyncio.sleep(wait_s)
                        continue
                    resp.raise_for_status()
                    data = resp.json()
                    break
                except (httpx.TimeoutException, httpx.TransportError) as exc:
                    last_exc = exc
                    if attempt < self.max_retries:
                        await asyncio.sleep(min(2.0 ** (attempt + 1), 20.0))
                        continue
                    raise
            else:
                if last_exc is not None:
                    raise last_exc

        self.total_calls += 1
        usage = data.get("usageMetadata", {})
        self.total_prompt_tokens += int(usage.get("promptTokenCount", 0) or 0)
        self.total_completion_tokens += int(usage.get("candidatesTokenCount", 0) or 0)

        candidates = data.get("candidates", [])
        if not candidates:
            return ""
        parts = candidates[0].get("content", {}).get("parts", [])
        return "".join(part.get("text", "") for part in parts if not part.get("thought"))


class OpenAICompatibleProvider(BaseLLMProvider):
    """OpenAI or OpenAI-compatible chat completions provider with retry & reasoning-model support."""

    def __init__(
        self,
        api_key: str,
        model_name: str = "gpt-4.1-mini",
        base_url: str = "https://api.openai.com/v1",
        max_retries: int = 4,
    ) -> None:
        self.api_key = api_key
        self.model_name = model_name
        self.base_url = (base_url or "https://api.openai.com/v1").rstrip("/")
        self.max_retries = max_retries
        self.total_calls = 0
        self.total_prompt_tokens = 0
        self.total_completion_tokens = 0

    def _is_reasoning_model(self) -> bool:
        lower = self.model_name.lower()
        return any(lower.startswith(prefix) for prefix in _REASONING_PREFIXES)

    async def generate(
        self,
        prompt: str,
        system_prompt: str = "",
        json_mode: bool = False,
    ) -> str:
        messages: list[dict[str, str]] = []
        if system_prompt:
            role = "developer" if self._is_reasoning_model() else "system"
            messages.append({"role": role, "content": system_prompt})
        user_content = prompt
        if json_mode and "json" not in f"{system_prompt}\n{prompt}".lower():
            user_content = f"{prompt}\n\nTrả về kết quả dưới dạng JSON hợp lệ."
        messages.append({"role": "user", "content": user_content})

        payload: dict[str, Any] = {
            "model": self.model_name,
            "messages": messages,
        }
        if not self._is_reasoning_model():
            payload["temperature"] = 0.1
        if json_mode:
            payload["response_format"] = {"type": "json_object"}

        headers = {"Authorization": f"Bearer {self.api_key}"}
        last_exc: Exception | None = None
        data: dict[str, Any] = {}

        async with httpx.AsyncClient(timeout=90.0) as client:
            for attempt in range(self.max_retries + 1):
                try:
                    resp = await client.post(
                        f"{self.base_url}/chat/completions",
                        json=payload,
                        headers=headers,
                    )
                    if resp.status_code in _RETRYABLE_STATUS and attempt < self.max_retries:
                        if resp.status_code == 429 and "insufficient_quota" in resp.text:
                            resp.raise_for_status()
                        retry_after = float(resp.headers.get("retry-after", 0) or 0)
                        wait_s = max(retry_after, min(2.0**attempt, 16.0))
                        await asyncio.sleep(wait_s)
                        continue
                    resp.raise_for_status()
                    data = resp.json()
                    break
                except (httpx.TimeoutException, httpx.TransportError) as exc:
                    last_exc = exc
                    if attempt < self.max_retries:
                        await asyncio.sleep(min(2.0**attempt, 16.0))
                        continue
                    raise
            else:
                if last_exc is not None:
                    raise last_exc

        self.total_calls += 1
        usage = data.get("usage", {})
        self.total_prompt_tokens += int(usage.get("prompt_tokens", 0) or 0)
        self.total_completion_tokens += int(usage.get("completion_tokens", 0) or 0)

        choices = data.get("choices", [])
        if not choices:
            return ""
        return choices[0].get("message", {}).get("content", "") or ""


class OllamaProvider(BaseLLMProvider):
    """Local Ollama chat API provider."""

    def __init__(
        self,
        model_name: str = "qwen2.5:7b",
        base_url: str = "http://localhost:11434",
    ) -> None:
        self.model_name = model_name
        self.base_url = (base_url or "http://localhost:11434").rstrip("/")

    async def generate(
        self,
        prompt: str,
        system_prompt: str = "",
        json_mode: bool = False,
    ) -> str:
        messages: list[dict[str, str]] = []
        if system_prompt:
            messages.append({"role": "system", "content": system_prompt})
        messages.append({"role": "user", "content": prompt})

        payload: dict[str, Any] = {
            "model": self.model_name,
            "messages": messages,
            "stream": False,
        }
        if json_mode:
            payload["format"] = "json"

        async with httpx.AsyncClient(timeout=90.0) as client:
            resp = await client.post(f"{self.base_url}/api/chat", json=payload)
            resp.raise_for_status()
            data = resp.json()

        return data.get("message", {}).get("content", "")


class HeuristicOfflineProvider(BaseLLMProvider):
    """Deterministic offline provider for zero-API-key execution, testing, and 200-sample eval."""

    def __init__(self, model_name: str = "heuristic-offline-v1") -> None:
        self.model_name = model_name

    async def generate(
        self,
        prompt: str,
        system_prompt: str = "",
        json_mode: bool = False,
    ) -> str:
        combined = f"{system_prompt}\n{prompt}".lower()

        if "rewrite" in combined or "viết lại truy vấn" in combined:
            return self._rewrite_query(prompt)

        if json_mode or "json" in combined:
            return json.dumps(self._analyze_json(prompt, combined), ensure_ascii=False)

        return self._generate_text_response(prompt, combined)

    @staticmethod
    def _rewrite_query(prompt: str) -> str:
        lower = prompt.lower()
        expansions: list[str] = []
        mapping = {
            "nghỉ ngang": "đơn phương chấm dứt hợp đồng lao động báo trước Điều 35",
            "bắt đền": "bồi thường chi phí đào tạo đơn phương chấm dứt Điều 62 Điều 35",
            "giữ bằng": "giữ bản chính giấy tờ tùy thân văn bằng chứng chỉ Điều 17",
            "giữ cccd": "giữ bản chính giấy tờ tùy thân CMND CCCD Điều 17",
            "đặt cọc": "biện pháp bảo đảm bằng tiền đặt cọc hợp đồng lao động Điều 17",
            "trừ lương": "phạt tiền cắt lương xử lý kỷ luật lao động Điều 127",
            "phạt tiền": "cấm phạt tiền cắt lương kỷ luật lao động Điều 127",
            "lương thử việc": "tiền lương thử việc ít nhất 85% mức lương chính thức Điều 26",
            "thử việc": "thời gian thử việc 180 ngày 60 ngày 30 ngày Điều 25",
            "tăng ca": "làm thêm giờ tối đa 4 giờ ngày 40 giờ tháng 200 giờ năm Điều 107",
            "bảo hiểm": "tham gia bảo hiểm xã hội bắt buộc Điều 168",
            "thai sản": "bảo vệ thai sản mang thai nuôi con dưới 12 tháng Điều 137 Điều 37",
            "phạt hợp đồng": "mức phạt vi phạm hợp đồng thương mại tối đa 8% Điều 301",
        }
        for key, expanded in mapping.items():
            if key in lower:
                expansions.append(expanded)
        if expansions:
            return " ".join(expansions)
        return re.sub(r"\s+", " ", prompt).strip()[:200]

    @staticmethod
    def _analyze_json(prompt: str, combined: str) -> dict[str, Any]:
        # Scan the clause only: statutory text after this marker also contains signal phrases
        combined = combined.split("căn cứ pháp lý")[0]
        violation_type = "SAFE"
        severity = "LOW"
        confidence = 0.85
        reason = "Điều khoản phù hợp thông lệ và quy định pháp luật hiện hành."
        redline = "Giữ nguyên nội dung điều khoản."

        illegal_signals = (
            "giữ bản chính",
            "giữ bằng",
            "đặt cọc",
            "phạt tiền",
            "cắt lương",
            "không đóng bảo hiểm",
            "không tham gia bhxh",
            "mang thai",
        )
        unfavorable_signals = (
            "không giới hạn",
            "vĩnh viễn",
            "90 ngày",
            "120 ngày",
            "tự động gia hạn",
            "ngoài giờ làm việc",
            "không cạnh tranh",
            "miễn trừ toàn bộ trách nhiệm",
        )

        if any(sig in combined for sig in illegal_signals):
            violation_type = "ILLEGAL"
            severity = "HIGH"
            confidence = 0.9
            reason = "Phát hiện dấu hiệu vi phạm điều cấm của Bộ luật Lao động 2019."
            redline = "Điều chỉnh điều khoản tuân thủ đúng quy định bắt buộc của BLLĐ 2019."
        elif any(sig in combined for sig in unfavorable_signals):
            violation_type = "UNFAVORABLE"
            severity = "MEDIUM"
            confidence = 0.82
            reason = "Điều khoản hợp pháp nhưng có yếu tố bất lợi thương mại cho một bên."
            redline = "Giới hạn phạm vi, thời hạn hoặc cân bằng quyền và nghĩa vụ hai bên."

        return {
            "violation_type": violation_type,
            "severity": severity,
            "confidence_score": confidence,
            "reason": reason,
            "suggested_redline": redline,
        }

    @staticmethod
    def _generate_text_response(prompt: str, combined: str) -> str:
        role = combined.split("\n", 1)[0]
        if "advocate" in role:
            return "Cần bảo vệ quyền lợi hợp pháp và tránh các điều khoản bất lợi hoặc trái luật."
        if "counsel" in role:
            return "Cần đối chiếu ngoại lệ pháp lý (quản lý doanh nghiệp, thỏa thuận dân sự, ngưỡng 8% LTM) trước khi kết luận."
        return "Đã hoàn tất phân tích điều khoản dựa trên căn cứ pháp lý được truy xuất."
