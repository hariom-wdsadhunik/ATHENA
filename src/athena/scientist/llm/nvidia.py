"""NVIDIA NIM Hosted LLM Provider Adapter (ENG-24 / Task 21.6).

Connects ATHENA's vendor-neutral AbstractLLMProvider interface to NVIDIA's
hosted NIM OpenAI-compatible chat completion API (https://integrate.api.nvidia.com/v1/chat/completions).

Enforces process-local secret isolation, zero third-party vendor SDK dependencies,
bounded timeouts, operational telemetry collection, and 9-category HTTP error classification.
"""

import json
import os
import socket
import time
import urllib.error
import urllib.request
from typing import Any

from athena.scientist.llm.models import (
    LLMErrorCategory,
    LLMOperationalMetadata,
    LLMProviderRequest,
    LLMProviderResponse,
)
from athena.scientist.llm.provider import AbstractLLMProvider


class NVIDIAProvider(AbstractLLMProvider):
    """NVIDIA NIM hosted API provider adapter for AI Scientist.

    Implements AbstractLLMProvider using NVIDIA's hosted OpenAI-compatible NIM endpoint.
    Guarantees strict secret isolation, bounded network timeouts, token/latency telemetry collection,
    and 100% offline default testing compatibility.
    """

    def __init__(
        self,
        api_key: str | None = None,
        base_url: str = "https://integrate.api.nvidia.com",
        default_model: str = "nvidia/nemotron-3.5-lightning-30b-a3b",
        timeout_seconds: float = 30.0,
    ) -> None:
        self._api_key = api_key or os.getenv("NVIDIA_API_KEY")
        self._base_url = base_url.rstrip("/")
        self._default_model = default_model
        self.timeout_seconds = timeout_seconds

    @property
    def provider_name(self) -> str:
        """Return canonical provider identifier ('nvidia')."""
        return "nvidia"

    @property
    def default_model_name(self) -> str:
        """Return configured default model name."""
        return self._default_model

    def generate(self, request: LLMProviderRequest) -> LLMProviderResponse:
        """Execute structured reasoning request and return LLMProviderResponse.

        Args:
            request: Provider-neutral LLM request container.

        Returns:
            LLMProviderResponse: Response container with status, content, payload, and telemetry.
        """
        start_time = time.perf_counter()
        target_model = request.model_name or self._default_model

        # 1. Missing API Key Gate
        if not self._api_key:
            return LLMProviderResponse(
                status=LLMErrorCategory.AUTHENTICATION_ERROR,
                content=None,
                structured_payload=None,
                error_message="NVIDIA API key missing (NVIDIA_API_KEY environment variable not set).",
                operational_metadata=LLMOperationalMetadata(
                    provider_name=self.provider_name,
                    model_name=target_model,
                    latency_seconds=time.perf_counter() - start_time,
                    request_id=request.request_id,
                ),
            )

        # 2. Build Request Messages & Payload
        messages: list[dict[str, str]] = []
        if request.system_instruction:
            messages.append({"role": "system", "content": request.system_instruction})
        messages.append({"role": "user", "content": request.prompt})

        payload: dict[str, Any] = {
            "model": target_model,
            "messages": messages,
            "temperature": request.temperature,
            "stream": False,
        }
        if request.max_tokens is not None:
            payload["max_tokens"] = request.max_tokens

        url = f"{self._base_url}/v1/chat/completions"
        data_bytes = json.dumps(payload).encode("utf-8")

        # Secret isolation: Never print or log Authorization header
        headers = {
            "Authorization": f"Bearer {self._api_key}",
            "Content-Type": "application/json",
            "User-Agent": "ATHENA-Quantitative-Research-Platform/2.0",
        }

        req = urllib.request.Request(url=url, data=data_bytes, headers=headers, method="POST")

        try:
            with urllib.request.urlopen(req, timeout=self.timeout_seconds) as response:
                latency = time.perf_counter() - start_time
                resp_body = response.read().decode("utf-8")
                response_json = json.loads(resp_body)

                return self._parse_success_response(
                    response_json=response_json,
                    target_model=target_model,
                    latency=latency,
                    request_id=request.request_id,
                )

        except urllib.error.HTTPError as err:
            latency = time.perf_counter() - start_time
            return self._handle_http_error(
                err=err,
                target_model=target_model,
                latency=latency,
                request_id=request.request_id,
            )

        except urllib.error.URLError as err:
            latency = time.perf_counter() - start_time
            if isinstance(err.reason, socket.timeout):
                status = LLMErrorCategory.TIMEOUT
                msg = f"NVIDIA API request timed out after {self.timeout_seconds} seconds."
            else:
                status = LLMErrorCategory.NETWORK_ERROR
                msg = f"NVIDIA API network connection failure: {err.reason}"

            return LLMProviderResponse(
                status=status,
                content=None,
                structured_payload=None,
                error_message=msg,
                operational_metadata=LLMOperationalMetadata(
                    provider_name=self.provider_name,
                    model_name=target_model,
                    latency_seconds=latency,
                    request_id=request.request_id,
                ),
            )

        except TimeoutError:
            latency = time.perf_counter() - start_time
            return LLMProviderResponse(
                status=LLMErrorCategory.TIMEOUT,
                content=None,
                structured_payload=None,
                error_message=f"NVIDIA API request timed out after {self.timeout_seconds} seconds.",
                operational_metadata=LLMOperationalMetadata(
                    provider_name=self.provider_name,
                    model_name=target_model,
                    latency_seconds=latency,
                    request_id=request.request_id,
                ),
            )

        except json.JSONDecodeError as err:
            latency = time.perf_counter() - start_time
            return LLMProviderResponse(
                status=LLMErrorCategory.INVALID_RESPONSE,
                content=None,
                structured_payload=None,
                error_message=f"NVIDIA returned malformed JSON body: {err}",
                operational_metadata=LLMOperationalMetadata(
                    provider_name=self.provider_name,
                    model_name=target_model,
                    latency_seconds=latency,
                    request_id=request.request_id,
                ),
            )

        except Exception as err:
            latency = time.perf_counter() - start_time
            # Secret safety: Format exception cleanly without printing headers or API keys
            return LLMProviderResponse(
                status=LLMErrorCategory.UNKNOWN_ERROR,
                content=None,
                structured_payload=None,
                error_message=f"Unexpected error during NVIDIA operation: {type(err).__name__} - {err}",
                operational_metadata=LLMOperationalMetadata(
                    provider_name=self.provider_name,
                    model_name=target_model,
                    latency_seconds=latency,
                    request_id=request.request_id,
                ),
            )

    # ── Internal Response Handling Helpers ─────────────────────────────────────

    def _parse_success_response(
        self,
        response_json: dict[str, Any],
        target_model: str,
        latency: float,
        request_id: str | None,
    ) -> LLMProviderResponse:

        choices = response_json.get("choices") or []
        if not choices:
            return LLMProviderResponse(
                status=LLMErrorCategory.INVALID_RESPONSE,
                content=None,
                structured_payload=None,
                error_message="NVIDIA response contains empty 'choices' list.",
                operational_metadata=LLMOperationalMetadata(
                    provider_name=self.provider_name,
                    model_name=target_model,
                    latency_seconds=latency,
                    request_id=request_id,
                    raw_response_id=response_json.get("id"),
                ),
            )

        message = choices[0].get("message") or {}
        content_text = message.get("content")

        if content_text is None or not str(content_text).strip():
            return LLMProviderResponse(
                status=LLMErrorCategory.INVALID_RESPONSE,
                content=content_text,
                structured_payload=None,
                error_message="NVIDIA response message content is empty or null.",
                operational_metadata=LLMOperationalMetadata(
                    provider_name=self.provider_name,
                    model_name=target_model,
                    latency_seconds=latency,
                    request_id=request_id,
                    raw_response_id=response_json.get("id"),
                ),
            )

        content_str = str(content_text).strip()

        # Clean markdown fences if JSON payload is wrapped in ```json ... ```
        clean_text = content_str
        if clean_text.startswith("```"):
            lines = clean_text.splitlines()
            if len(lines) >= 2 and lines[0].startswith("```"):
                if lines[-1].startswith("```"):
                    clean_text = "\n".join(lines[1:-1]).strip()
                else:
                    clean_text = "\n".join(lines[1:]).strip()

        structured_payload: dict[str, Any] | None = None
        try:
            parsed = json.loads(clean_text)
            if isinstance(parsed, dict):
                structured_payload = parsed
        except json.JSONDecodeError:
            structured_payload = None

        usage = response_json.get("usage") or {}
        in_tokens = usage.get("prompt_tokens")
        out_tokens = usage.get("completion_tokens")
        tot_tokens = usage.get("total_tokens")

        metadata = LLMOperationalMetadata(
            provider_name=self.provider_name,
            model_name=target_model,
            latency_seconds=latency,
            input_tokens=in_tokens if isinstance(in_tokens, int) else None,
            output_tokens=out_tokens if isinstance(out_tokens, int) else None,
            total_tokens=tot_tokens if isinstance(tot_tokens, int) else None,
            request_id=request_id,
            raw_response_id=response_json.get("id"),
            cost_estimate_usd=None,  # Never fabricate cost
        )

        return LLMProviderResponse(
            status=LLMErrorCategory.SUCCESS,
            content=content_str,
            structured_payload=structured_payload,
            error_message=None,
            operational_metadata=metadata,
        )

    def _handle_http_error(
        self,
        err: urllib.error.HTTPError,
        target_model: str,
        latency: float,
        request_id: str | None,
    ) -> LLMProviderResponse:

        status_code = err.code

        if status_code in (401, 403):
            status = LLMErrorCategory.AUTHENTICATION_ERROR
            msg = f"NVIDIA API HTTP {status_code}: Authentication or authorization failed."
        elif status_code == 429:
            status = LLMErrorCategory.RATE_LIMITED
            msg = f"NVIDIA API HTTP {status_code}: Rate limit exceeded."
        elif status_code == 408:
            status = LLMErrorCategory.TIMEOUT
            msg = f"NVIDIA API HTTP {status_code}: Request timeout."
        elif 400 <= status_code < 500:
            status = LLMErrorCategory.PROVIDER_ERROR
            msg = f"NVIDIA API HTTP {status_code}: Client error."
        elif 500 <= status_code < 600:
            status = LLMErrorCategory.PROVIDER_ERROR
            msg = f"NVIDIA API HTTP {status_code}: Server error."
        else:
            status = LLMErrorCategory.UNKNOWN_ERROR
            msg = f"NVIDIA API HTTP {status_code}: Unexpected HTTP error."

        return LLMProviderResponse(
            status=status,
            content=None,
            structured_payload=None,
            error_message=msg,
            operational_metadata=LLMOperationalMetadata(
                provider_name=self.provider_name,
                model_name=target_model,
                latency_seconds=latency,
                request_id=request_id,
            ),
        )
