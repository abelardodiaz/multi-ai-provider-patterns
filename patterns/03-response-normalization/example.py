"""Pattern 03: Response Normalization

Normaliza respuestas de cualquier provider a un formato uniforme.
Cada provider tiene su normalizer registrado.

Ejecutar:
    python example.py
"""

import time
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Callable


# --- Normalized Response ---

@dataclass
class NormalizedResponse:
    """Formato uniforme para respuestas de cualquier provider."""
    id: str
    response: str
    provider: str
    model: str
    tokens_input: int
    tokens_output: int
    latency_ms: float
    timestamp: str
    metadata: dict = field(default_factory=dict)

    def total_tokens(self) -> int:
        return self.tokens_input + self.tokens_output

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "response": self.response[:100] + ("..." if len(self.response) > 100 else ""),
            "provider": self.provider,
            "model": self.model,
            "tokens": f"{self.tokens_input}+{self.tokens_output}={self.total_tokens()}",
            "latency_ms": round(self.latency_ms, 1),
            "timestamp": self.timestamp,
        }


# --- Response Normalizer Registry ---

class ResponseNormalizer:
    """Registry de normalizers por provider."""

    def __init__(self):
        self._normalizers: dict[str, Callable] = {}

    def register(self, provider: str, normalizer: Callable):
        """Registrar normalizer para un provider."""
        self._normalizers[provider] = normalizer

    def normalize(self, provider: str, raw: dict,
                  latency_ms: float) -> NormalizedResponse:
        """Normalizar respuesta raw a formato uniforme."""
        normalizer = self._normalizers.get(provider, self._default_normalizer)
        return normalizer(provider, raw, latency_ms)

    def _default_normalizer(self, provider: str, raw: dict,
                            latency_ms: float) -> NormalizedResponse:
        """Normalizer generico para providers no registrados."""
        return NormalizedResponse(
            id=raw.get("id", str(uuid.uuid4())[:8]),
            response=raw.get("text", raw.get("content", "")),
            provider=provider,
            model=raw.get("model", "unknown"),
            tokens_input=raw.get("usage", {}).get("input", 0),
            tokens_output=raw.get("usage", {}).get("output", 0),
            latency_ms=latency_ms,
            timestamp=datetime.now(timezone.utc).isoformat(),
            metadata={k: v for k, v in raw.items()
                      if k not in ("id", "text", "content", "model", "usage")},
        )

    @property
    def providers(self) -> list[str]:
        return list(self._normalizers.keys())


# --- Provider-Specific Normalizers ---

def normalize_openai(provider: str, raw: dict,
                     latency_ms: float) -> NormalizedResponse:
    """OpenAI: choices[0].message.content, usage.prompt_tokens."""
    choices = raw.get("choices", [{}])
    message = choices[0].get("message", {}) if choices else {}
    usage = raw.get("usage", {})

    return NormalizedResponse(
        id=raw.get("id", str(uuid.uuid4())[:8]),
        response=message.get("content", ""),
        provider=provider,
        model=raw.get("model", "unknown"),
        tokens_input=usage.get("prompt_tokens", 0),
        tokens_output=usage.get("completion_tokens", 0),
        latency_ms=latency_ms,
        timestamp=datetime.now(timezone.utc).isoformat(),
        metadata={
            "finish_reason": choices[0].get("finish_reason") if choices else None,
            "system_fingerprint": raw.get("system_fingerprint"),
        },
    )


def normalize_gemini(provider: str, raw: dict,
                     latency_ms: float) -> NormalizedResponse:
    """Gemini: candidates[0].content.parts[0].text, usageMetadata."""
    candidates = raw.get("candidates", [{}])
    parts = []
    if candidates:
        content = candidates[0].get("content", {})
        parts = content.get("parts", [])

    text = parts[0].get("text", "") if parts else ""
    usage = raw.get("usageMetadata", {})

    return NormalizedResponse(
        id=str(uuid.uuid4())[:8],
        response=text,
        provider=provider,
        model=raw.get("modelVersion", "gemini"),
        tokens_input=usage.get("promptTokenCount", 0),
        tokens_output=usage.get("candidatesTokenCount", 0),
        latency_ms=latency_ms,
        timestamp=datetime.now(timezone.utc).isoformat(),
        metadata={
            "safety_ratings": candidates[0].get("safetyRatings") if candidates else None,
            "finish_reason": candidates[0].get("finishReason") if candidates else None,
        },
    )


def normalize_deepseek(provider: str, raw: dict,
                       latency_ms: float) -> NormalizedResponse:
    """DeepSeek: compatible con OpenAI pero con campos extra."""
    choices = raw.get("choices", [{}])
    message = choices[0].get("message", {}) if choices else {}
    usage = raw.get("usage", {})

    return NormalizedResponse(
        id=raw.get("id", str(uuid.uuid4())[:8]),
        response=message.get("content", ""),
        provider=provider,
        model=raw.get("model", "deepseek-chat"),
        tokens_input=usage.get("prompt_tokens", 0),
        tokens_output=usage.get("completion_tokens", 0),
        latency_ms=latency_ms,
        timestamp=datetime.now(timezone.utc).isoformat(),
        metadata={
            "reasoning_content": message.get("reasoning_content"),
            "prompt_cache_hit_tokens": usage.get("prompt_cache_hit_tokens", 0),
        },
    )


def normalize_groq(provider: str, raw: dict,
                   latency_ms: float) -> NormalizedResponse:
    """Groq: compatible con OpenAI, agrega x_groq metadata."""
    choices = raw.get("choices", [{}])
    message = choices[0].get("message", {}) if choices else {}
    usage = raw.get("usage", {})

    return NormalizedResponse(
        id=raw.get("id", str(uuid.uuid4())[:8]),
        response=message.get("content", ""),
        provider=provider,
        model=raw.get("model", "unknown"),
        tokens_input=usage.get("prompt_tokens", 0),
        tokens_output=usage.get("completion_tokens", 0),
        latency_ms=latency_ms,
        timestamp=datetime.now(timezone.utc).isoformat(),
        metadata={
            "queue_time": usage.get("queue_time"),
            "prompt_time": usage.get("prompt_time"),
            "completion_time": usage.get("completion_time"),
        },
    )


# --- Mock Responses (simulating real API responses) ---

MOCK_RESPONSES = {
    "openai": {
        "id": "chatcmpl-abc123",
        "model": "gpt-5.3",
        "choices": [{
            "message": {"role": "assistant", "content": "Python es un lenguaje de programacion versatil."},
            "finish_reason": "stop",
        }],
        "usage": {"prompt_tokens": 25, "completion_tokens": 42, "total_tokens": 67},
        "system_fingerprint": "fp_abc123",
    },
    "gemini": {
        "candidates": [{
            "content": {"parts": [{"text": "Python destaca por su legibilidad y ecosistema."}]},
            "finishReason": "STOP",
            "safetyRatings": [{"category": "HARM_CATEGORY_DANGEROUS", "probability": "NEGLIGIBLE"}],
        }],
        "usageMetadata": {"promptTokenCount": 20, "candidatesTokenCount": 38, "totalTokenCount": 58},
        "modelVersion": "gemini-3.1-pro-preview",
    },
    "deepseek": {
        "id": "ds-xyz789",
        "model": "deepseek-chat",
        "choices": [{
            "message": {
                "role": "assistant",
                "content": "Python combina simplicidad con potencia.",
                "reasoning_content": "El usuario pregunta sobre Python...",
            },
            "finish_reason": "stop",
        }],
        "usage": {
            "prompt_tokens": 22, "completion_tokens": 35,
            "prompt_cache_hit_tokens": 10,
        },
    },
    "groq": {
        "id": "groq-fast-001",
        "model": "llama-3.3-70b-versatile",
        "choices": [{
            "message": {"role": "assistant", "content": "Python es ideal para prototipado rapido."},
            "finish_reason": "stop",
        }],
        "usage": {
            "prompt_tokens": 18, "completion_tokens": 30,
            "queue_time": 0.002, "prompt_time": 0.05, "completion_time": 0.12,
        },
    },
}


# --- Demo ---

def main():
    # Setup normalizer registry
    normalizer = ResponseNormalizer()
    normalizer.register("openai", normalize_openai)
    normalizer.register("gemini", normalize_gemini)
    normalizer.register("deepseek", normalize_deepseek)
    normalizer.register("groq", normalize_groq)

    print("=== Response Normalization Demo ===\n")
    print(f"Providers registrados: {normalizer.providers}\n")

    # Normalizar cada provider
    for provider_name, raw_response in MOCK_RESPONSES.items():
        # Simular latencia
        latency = 150.0 + hash(provider_name) % 500

        result = normalizer.normalize(provider_name, raw_response, latency)

        print(f"--- {provider_name.upper()} ---")
        for key, value in result.to_dict().items():
            print(f"  {key}: {value}")
        if result.metadata:
            extras = {k: v for k, v in result.metadata.items() if v is not None}
            if extras:
                print(f"  metadata: {extras}")
        print()

    # Probar provider no registrado
    print("--- UNKNOWN PROVIDER ---")
    unknown_raw = {"text": "Respuesta generica.", "model": "custom-v1",
                   "usage": {"input": 10, "output": 20}, "extra_field": "abc"}
    result = normalizer.normalize("custom-provider", unknown_raw, 200.0)
    for key, value in result.to_dict().items():
        print(f"  {key}: {value}")
    print(f"  metadata: {result.metadata}")

    # Comparacion: todos tienen el mismo formato
    print("\n=== Comparacion uniforme ===")
    print(f"{'Provider':<12} {'Model':<28} {'Tokens':<15} {'Latency'}")
    print("-" * 70)
    for provider_name, raw_response in MOCK_RESPONSES.items():
        latency = 150.0 + hash(provider_name) % 500
        r = normalizer.normalize(provider_name, raw_response, latency)
        print(f"{r.provider:<12} {r.model:<28} {r.total_tokens():<15} {r.latency_ms:.0f}ms")


if __name__ == "__main__":
    main()
