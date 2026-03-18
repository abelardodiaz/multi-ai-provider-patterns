"""Minimal Gateway - Combina patterns 01 + 02 + 03 + 04.

Un gateway multi-AI funcional que:
- Registra providers desde config.yaml (Pattern 01: Router)
- Protege con circuit breaker + fallback (Pattern 02: Circuit Breaker)
- Normaliza respuestas de cualquier provider (Pattern 03: Normalization)
- Selecciona provider por tamano del prompt (Pattern 04: Context Routing)

Ejecutar:
    python gateway.py

No requiere API keys. Usa mock providers.
"""

import time
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from pathlib import Path

try:
    import yaml
    HAS_YAML = True
except ImportError:
    HAS_YAML = False


# ============================================================
# Pattern 03: Response Normalization
# ============================================================

@dataclass
class NormalizedResponse:
    """Formato uniforme para cualquier provider."""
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

    def summary(self) -> str:
        return (f"[{self.provider}/{self.model}] "
                f"{self.total_tokens()}tk {self.latency_ms:.0f}ms")


# ============================================================
# Pattern 01: Provider Router
# ============================================================

@dataclass
class ProviderConfig:
    """Configuracion de un provider."""
    name: str
    default_model: str
    models: list[str]
    context_window: int = 128_000
    max_output: int = 8_000
    cost_tier: int = 1


class ProviderRouter:
    """Registry + routing de providers."""

    def __init__(self, default_provider: str = "deepseek"):
        self._providers: dict[str, ProviderConfig] = {}
        self._default = default_provider

    def register(self, config: ProviderConfig):
        self._providers[config.name] = config

    def resolve(self, spec: str) -> tuple[ProviderConfig, str]:
        """Parsea 'provider:modelo' -> (config, model)."""
        if not spec:
            spec = self._default

        if ":" in spec:
            name, model = spec.split(":", 1)
        else:
            name, model = spec, None

        config = self._providers.get(name)
        if not config:
            raise ValueError(f"Provider '{name}' no registrado")

        model = model or config.default_model
        if model not in config.models:
            raise ValueError(f"Modelo '{model}' no disponible en {name}")

        return config, model

    def get(self, name: str) -> ProviderConfig | None:
        return self._providers.get(name)

    @property
    def providers(self) -> dict[str, ProviderConfig]:
        return self._providers


# ============================================================
# Pattern 04: Context Window Router
# ============================================================

class ContextRouter:
    """Selecciona provider por tamano del prompt."""

    def __init__(self, providers: dict[str, ProviderConfig],
                 output_reserve: int = 8_000):
        self._providers = providers
        self._reserve = output_reserve

    @staticmethod
    def estimate_tokens(text: str) -> int:
        return max(1, len(text) // 4)

    def select(self, prompt_tokens: int) -> ProviderConfig | None:
        """Provider mas barato que soporte el tamano."""
        total = prompt_tokens + self._reserve

        candidates = [
            p for p in self._providers.values()
            if p.context_window >= total
        ]

        if not candidates:
            return None

        # Ordenar por costo, luego por context_window
        candidates.sort(key=lambda p: (p.cost_tier, p.context_window))
        return candidates[0]

    def select_for_text(self, text: str) -> ProviderConfig | None:
        return self.select(self.estimate_tokens(text))


# ============================================================
# Pattern 02: Circuit Breaker
# ============================================================

class CircuitState(Enum):
    CLOSED = "closed"
    OPEN = "open"
    HALF_OPEN = "half_open"


@dataclass
class CircuitBreaker:
    """Circuit breaker por provider."""
    provider: str
    max_failures: int = 3
    recovery_seconds: int = 300

    state: CircuitState = field(default=CircuitState.CLOSED, init=False)
    failure_count: int = field(default=0, init=False)
    last_failure_time: float = field(default=0.0, init=False)

    def can_execute(self) -> bool:
        if self.state == CircuitState.CLOSED:
            return True
        if self.state == CircuitState.OPEN:
            if time.monotonic() - self.last_failure_time >= self.recovery_seconds:
                self.state = CircuitState.HALF_OPEN
                return True
            return False
        return True  # HALF_OPEN

    def record_success(self):
        self.failure_count = 0
        self.state = CircuitState.CLOSED

    def record_failure(self):
        self.failure_count += 1
        self.last_failure_time = time.monotonic()
        if self.state == CircuitState.HALF_OPEN:
            self.state = CircuitState.OPEN
        elif self.failure_count >= self.max_failures:
            self.state = CircuitState.OPEN


@dataclass
class RateLimiter:
    """Rate limiter simple."""
    max_per_second: float = 1.0
    _last_call: float = field(default=0.0, init=False)

    def acquire(self) -> bool:
        now = time.monotonic()
        if now - self._last_call < (1.0 / self.max_per_second):
            return False
        self._last_call = now
        return True


# ============================================================
# Mock Adapter
# ============================================================

class MockAdapter:
    """Simula llamadas a APIs de providers."""

    def __init__(self, fail_providers: set[str] | None = None):
        self._fail = fail_providers or set()

    def call(self, provider: str, model: str,
             prompt: str) -> dict:
        """Simula API call. Retorna respuesta raw del provider."""
        time.sleep(0.01)

        if provider in self._fail:
            raise ConnectionError(f"{provider} timeout")

        # Simular formato raw de cada provider
        if provider == "openai":
            return {
                "id": f"chatcmpl-{uuid.uuid4().hex[:8]}",
                "model": model,
                "choices": [{
                    "message": {"content": f"[{model}] {prompt[:60]}"},
                    "finish_reason": "stop",
                }],
                "usage": {"prompt_tokens": len(prompt) // 4,
                          "completion_tokens": 42},
            }
        elif provider == "gemini":
            return {
                "candidates": [{
                    "content": {"parts": [{"text": f"[{model}] {prompt[:60]}"}]},
                    "finishReason": "STOP",
                }],
                "usageMetadata": {"promptTokenCount": len(prompt) // 4,
                                  "candidatesTokenCount": 38},
                "modelVersion": model,
            }
        else:
            # DeepSeek, Groq, etc. (OpenAI-compatible)
            return {
                "id": f"{provider}-{uuid.uuid4().hex[:8]}",
                "model": model,
                "choices": [{
                    "message": {"content": f"[{model}] {prompt[:60]}"},
                    "finish_reason": "stop",
                }],
                "usage": {"prompt_tokens": len(prompt) // 4,
                          "completion_tokens": 35},
            }


# ============================================================
# Response Normalizer
# ============================================================

class ResponseNormalizer:
    """Normaliza raw responses al formato uniforme."""

    def normalize(self, provider: str, model: str, raw: dict,
                  latency_ms: float) -> NormalizedResponse:
        if provider == "gemini":
            return self._normalize_gemini(provider, model, raw, latency_ms)
        else:
            return self._normalize_openai_compat(provider, model, raw,
                                                 latency_ms)

    def _normalize_openai_compat(self, provider: str, model: str,
                                 raw: dict,
                                 latency_ms: float) -> NormalizedResponse:
        choices = raw.get("choices", [{}])
        message = choices[0].get("message", {}) if choices else {}
        usage = raw.get("usage", {})

        return NormalizedResponse(
            id=raw.get("id", uuid.uuid4().hex[:8]),
            response=message.get("content", ""),
            provider=provider,
            model=model,
            tokens_input=usage.get("prompt_tokens", 0),
            tokens_output=usage.get("completion_tokens", 0),
            latency_ms=latency_ms,
            timestamp=datetime.now(timezone.utc).isoformat(),
        )

    def _normalize_gemini(self, provider: str, model: str, raw: dict,
                          latency_ms: float) -> NormalizedResponse:
        candidates = raw.get("candidates", [{}])
        parts = []
        if candidates:
            parts = candidates[0].get("content", {}).get("parts", [])

        text = parts[0].get("text", "") if parts else ""
        usage = raw.get("usageMetadata", {})

        return NormalizedResponse(
            id=uuid.uuid4().hex[:8],
            response=text,
            provider=provider,
            model=model,
            tokens_input=usage.get("promptTokenCount", 0),
            tokens_output=usage.get("candidatesTokenCount", 0),
            latency_ms=latency_ms,
            timestamp=datetime.now(timezone.utc).isoformat(),
        )


# ============================================================
# Gateway (combines all patterns)
# ============================================================

class MultiAIGateway:
    """Gateway multi-AI completo."""

    def __init__(self, config_path: str = "config.yaml"):
        self.router = ProviderRouter()
        self.breakers: dict[str, CircuitBreaker] = {}
        self.limiter = RateLimiter()
        self.normalizer = ResponseNormalizer()
        self.adapter = MockAdapter()
        self.fallback_chain: dict[str, str | None] = {}

        self._load_config(config_path)
        self.context_router = ContextRouter(
            self.router.providers,
            output_reserve=self._output_reserve,
        )

    def _load_config(self, path: str):
        """Cargar config desde YAML o usar defaults."""
        config = self._read_config(path)

        gw = config.get("gateway", {})
        self._default_provider = gw.get("default_provider", "deepseek")
        self._output_reserve = gw.get("output_reserve_tokens", 8000)
        self.router._default = self._default_provider

        # Providers
        for name, pconfig in config.get("providers", {}).items():
            self.router.register(ProviderConfig(
                name=name,
                default_model=pconfig.get("default_model", "unknown"),
                models=pconfig.get("models", []),
                context_window=pconfig.get("context_window", 128_000),
                max_output=pconfig.get("max_output", 8_000),
                cost_tier=pconfig.get("cost_tier", 1),
            ))

        # Circuit breakers
        cb = config.get("circuit_breaker", {})
        max_failures = cb.get("max_failures", 3)
        recovery = cb.get("recovery_seconds", 300)

        for name in config.get("providers", {}):
            self.breakers[name] = CircuitBreaker(
                provider=name,
                max_failures=max_failures,
                recovery_seconds=recovery,
            )

        # Rate limiter
        rl = config.get("rate_limit", {})
        self.limiter = RateLimiter(
            max_per_second=rl.get("max_per_second", 1.0),
        )

        # Fallback chain
        self.fallback_chain = config.get("fallback_chain", {})

    def _read_config(self, path: str) -> dict:
        """Leer config desde YAML o devolver defaults."""
        p = Path(path)
        if p.exists() and HAS_YAML:
            return yaml.safe_load(p.read_text(encoding="utf-8")) or {}

        # Config por defecto si no hay archivo
        return {
            "gateway": {"default_provider": "deepseek",
                        "output_reserve_tokens": 8000},
            "providers": {
                "deepseek": {
                    "default_model": "deepseek-chat",
                    "models": ["deepseek-chat", "deepseek-reasoner"],
                    "context_window": 64000, "max_output": 8000,
                    "cost_tier": 1,
                },
                "openai": {
                    "default_model": "gpt-5.3",
                    "models": ["gpt-5.3", "gpt-5.4", "gpt-4.1"],
                    "context_window": 400000, "max_output": 128000,
                    "cost_tier": 2,
                },
                "gemini": {
                    "default_model": "gemini-3.1-pro-preview",
                    "models": ["gemini-3.1-pro-preview", "gemini-3-flash",
                               "gemini-2.5-flash"],
                    "context_window": 1000000, "max_output": 64000,
                    "cost_tier": 2,
                },
                "groq": {
                    "default_model": "llama-3.3-70b-versatile",
                    "models": ["llama-3.3-70b-versatile"],
                    "context_window": 128000, "max_output": 8000,
                    "cost_tier": 1,
                },
                "grok": {
                    "default_model": "grok-4-1-fast-reasoning",
                    "models": ["grok-4-1-fast-reasoning", "grok-3"],
                    "context_window": 131000, "max_output": 4000,
                    "cost_tier": 2,
                },
            },
            "circuit_breaker": {"max_failures": 3, "recovery_seconds": 5},
            "rate_limit": {"max_per_second": 1000.0},  # Relaxed for demo
            "fallback_chain": {
                "deepseek": "openai", "openai": "gemini",
                "groq": "openai", "grok": "gemini", "gemini": None,
            },
        }

    def query(self, prompt: str,
              provider_spec: str = "") -> NormalizedResponse:
        """Ejecutar query con routing, circuit breaker y normalizacion.

        Args:
            prompt: El prompt a enviar
            provider_spec: "provider:modelo" o "" para auto-routing
        """
        # Rate limit
        if not self.limiter.acquire():
            return NormalizedResponse(
                id="rate-limited", response="Rate limit exceeded",
                provider="gateway", model="n/a",
                tokens_input=0, tokens_output=0,
                latency_ms=0, timestamp=_now(),
                metadata={"error": "rate_limited"},
            )

        # Resolver provider
        if provider_spec:
            config, model = self.router.resolve(provider_spec)
        else:
            # Auto-routing por context window
            tokens = ContextRouter.estimate_tokens(prompt)
            config = self.context_router.select(tokens)
            if not config:
                return NormalizedResponse(
                    id="no-provider", response="No provider available",
                    provider="gateway", model="n/a",
                    tokens_input=0, tokens_output=0,
                    latency_ms=0, timestamp=_now(),
                    metadata={"error": "prompt_too_large"},
                )
            model = config.default_model

        # Intentar con circuit breaker + fallback
        return self._execute_with_fallback(config.name, model, prompt)

    def _execute_with_fallback(self, provider: str, model: str,
                               prompt: str) -> NormalizedResponse:
        """Ejecutar con circuit breaker y fallback automatico."""
        breaker = self.breakers.get(provider)

        if breaker and not breaker.can_execute():
            # Circuit open, usar fallback
            fallback = self.fallback_chain.get(provider)
            if fallback:
                fb_config = self.router.get(fallback)
                if fb_config:
                    result = self._execute_with_fallback(
                        fallback, fb_config.default_model, prompt
                    )
                    result.metadata["original_provider"] = provider
                    result.metadata["fallback_used"] = True
                    return result

            return NormalizedResponse(
                id="circuit-open",
                response=f"Provider {provider} offline, no fallback",
                provider=provider, model=model,
                tokens_input=0, tokens_output=0,
                latency_ms=0, timestamp=_now(),
                metadata={"error": "circuit_open"},
            )

        # Ejecutar
        start = time.monotonic()
        try:
            raw = self.adapter.call(provider, model, prompt)
            latency = (time.monotonic() - start) * 1000

            if breaker:
                breaker.record_success()

            return self.normalizer.normalize(provider, model, raw, latency)

        except Exception as e:
            latency = (time.monotonic() - start) * 1000
            if breaker:
                breaker.record_failure()

            # Intentar fallback
            fallback = self.fallback_chain.get(provider)
            if fallback:
                fb_config = self.router.get(fallback)
                if fb_config:
                    result = self._execute_with_fallback(
                        fallback, fb_config.default_model, prompt
                    )
                    result.metadata["original_provider"] = provider
                    result.metadata["fallback_used"] = True
                    result.metadata["original_error"] = str(e)
                    return result

            return NormalizedResponse(
                id="error", response=f"Error: {e}",
                provider=provider, model=model,
                tokens_input=0, tokens_output=0,
                latency_ms=latency, timestamp=_now(),
                metadata={"error": str(e)},
            )

    def status(self) -> list[dict]:
        """Estado de todos los circuit breakers."""
        result = []
        for name, breaker in self.breakers.items():
            result.append({
                "provider": name,
                "state": breaker.state.value,
                "failures": breaker.failure_count,
            })
        return result


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


# ============================================================
# Demo
# ============================================================

def main():
    print("=== Minimal Multi-AI Gateway ===\n")

    # Inicializar gateway (usa defaults si no hay config.yaml)
    gw = MultiAIGateway()

    # 1. Listar providers
    print("--- Providers registrados ---")
    print(f"{'Name':<12} {'Default Model':<28} {'Context':<12} {'Cost'}")
    print("-" * 60)
    for name, config in gw.router.providers.items():
        print(f"{name:<12} {config.default_model:<28} "
              f"{config.context_window:>10,}  {'$' * config.cost_tier}")

    # 2. Query con provider explicito
    print("\n--- Queries con provider explicito ---")
    specs = ["deepseek", "gemini:gemini-3-flash", "openai:gpt-5.4"]
    for spec in specs:
        result = gw.query("Que es Python?", provider_spec=spec)
        print(f"  {spec:<30} -> {result.summary()}")

    # 3. Auto-routing por context window
    print("\n--- Auto-routing por tamano ---")
    prompts = [
        ("Prompt corto", "x" * 2_000),
        ("Prompt 200K chars", "x" * 200_000),
        ("Prompt 600K chars", "x" * 600_000),
    ]
    for label, prompt in prompts:
        tokens = ContextRouter.estimate_tokens(prompt)
        result = gw.query(prompt)
        print(f"  {label} ({tokens:,}tk) -> {result.provider}/{result.model}")

    # 4. Circuit breaker + fallback
    print("\n--- Circuit breaker demo ---")
    gw.adapter = MockAdapter(fail_providers={"deepseek"})

    for i in range(4):
        result = gw.query("Test fallo", provider_spec="deepseek")
        fb = result.metadata.get("fallback_used", False)
        err = result.metadata.get("original_error", "")
        state = gw.breakers["deepseek"].state.value
        print(f"  Request {i+1}: provider={result.provider} "
              f"circuit={state} fallback={fb}"
              + (f" error='{err[:30]}'" if err else ""))

    # Status final
    print("\n--- Circuit breaker status ---")
    for s in gw.status():
        print(f"  {s['provider']:<12} {s['state']:<10} failures={s['failures']}")

    # 5. Recovery
    print("\n--- Recovery (esperando 5s) ---")
    gw.adapter = MockAdapter()  # Restaurar
    time.sleep(5.5)
    result = gw.query("Post-recovery", provider_spec="deepseek")
    state = gw.breakers["deepseek"].state.value
    print(f"  Result: {result.provider}/{result.model} circuit={state}")

    print("\n=== Gateway demo completo ===")


if __name__ == "__main__":
    main()
