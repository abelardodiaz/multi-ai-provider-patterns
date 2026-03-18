"""Pattern 01: Multi-Provider Router

Router centralizado con registry de providers. Parsea formato
"provider:modelo", resuelve defaults y delega a adaptadores.

Ejecutar:
    python example.py
"""

import time
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Callable


# --- Provider Config ---

@dataclass
class ProviderConfig:
    """Configuracion de un provider."""
    name: str
    default_model: str
    models: list[str]
    context_window: int = 128_000
    max_output: int = 8_000

    def supports_model(self, model: str) -> bool:
        return model in self.models


# --- Provider Registry ---

PROVIDER_REGISTRY: dict[str, ProviderConfig] = {}


def register_providers():
    """Registrar providers con datos reales verificados en produccion."""
    configs = [
        ProviderConfig(
            name="deepseek",
            default_model="deepseek-chat",
            models=["deepseek-chat", "deepseek-reasoner"],
            context_window=64_000,
            max_output=8_000,
        ),
        ProviderConfig(
            name="openai",
            default_model="gpt-5.3",
            models=["gpt-5.3", "gpt-5.4", "gpt-4.1", "gpt-4.1-mini"],
            context_window=400_000,
            max_output=128_000,
        ),
        ProviderConfig(
            name="gemini",
            default_model="gemini-3.1-pro-preview",
            models=["gemini-3.1-pro-preview", "gemini-3-flash",
                    "gemini-2.5-pro", "gemini-2.5-flash"],
            context_window=1_000_000,
            max_output=64_000,
        ),
        ProviderConfig(
            name="groq",
            default_model="llama-3.3-70b-versatile",
            models=["llama-3.3-70b-versatile", "llama-3.1-8b-instant"],
            context_window=128_000,
            max_output=8_000,
        ),
        ProviderConfig(
            name="grok",
            default_model="grok-4-1-fast-reasoning",
            models=["grok-4-1-fast-reasoning", "grok-3", "grok-3-mini"],
            context_window=131_000,
            max_output=4_000,
        ),
    ]

    for config in configs:
        PROVIDER_REGISTRY[config.name] = config


# --- Router ---

class ProviderRouter:
    """Router que parsea 'provider:modelo' y resuelve a config concreta."""

    def __init__(self, providers: dict[str, ProviderConfig],
                 default_provider: str = "deepseek"):
        self._providers = providers
        self._default_provider = default_provider

    def resolve(self, spec: str) -> tuple[ProviderConfig, str]:
        """Parsea spec y devuelve (config, modelo).

        Formatos aceptados:
            "deepseek"                -> (deepseek_config, "deepseek-chat")
            "gemini:gemini-3-flash"   -> (gemini_config, "gemini-3-flash")
            ""                        -> (default_config, default_model)
        """
        if not spec:
            spec = self._default_provider

        if ":" in spec:
            provider_name, model = spec.split(":", 1)
        else:
            provider_name = spec
            model = None

        config = self._providers.get(provider_name)
        if not config:
            available = ", ".join(sorted(self._providers.keys()))
            raise ValueError(
                f"Provider '{provider_name}' no registrado. "
                f"Disponibles: {available}"
            )

        model = model or config.default_model
        if not config.supports_model(model):
            available = ", ".join(config.models)
            raise ValueError(
                f"Modelo '{model}' no disponible en {provider_name}. "
                f"Disponibles: {available}"
            )

        return config, model

    def route(self, spec: str, prompt: str) -> dict:
        """Resolver y ejecutar consulta (mock)."""
        config, model = self.resolve(spec)

        start = time.monotonic()
        # En produccion: llamar a la API real del provider
        response = _mock_call(config.name, model, prompt)
        latency = (time.monotonic() - start) * 1000

        return {
            "provider": config.name,
            "model": model,
            "response": response,
            "context_window": config.context_window,
            "latency_ms": round(latency, 1),
        }

    def list_providers(self) -> list[dict]:
        """Listar providers y sus modelos."""
        result = []
        for config in self._providers.values():
            result.append({
                "name": config.name,
                "default_model": config.default_model,
                "models": config.models,
                "context_window": f"{config.context_window:,}",
            })
        return result

    @property
    def provider_names(self) -> list[str]:
        return list(self._providers.keys())


# --- Mock ---

def _mock_call(provider: str, model: str, prompt: str) -> str:
    """Simula llamada a API. En produccion: httpx.post(...)."""
    time.sleep(0.01)  # Simular latencia
    return f"[{provider}/{model}] Respuesta a: {prompt[:50]}"


# --- Demo ---

def main():
    register_providers()

    router = ProviderRouter(PROVIDER_REGISTRY, default_provider="deepseek")

    print("=== Multi-Provider Router Demo ===\n")

    # Listar providers
    print("Providers registrados:")
    for p in router.list_providers():
        print(f"  {p['name']:<10} context={p['context_window']:<10} "
              f"default={p['default_model']}")
    print()

    # Casos de uso del router
    test_specs = [
        "",                                  # Default (deepseek)
        "deepseek",                          # Provider sin modelo
        "gemini:gemini-3-flash",             # Provider con modelo
        "openai:gpt-5.4",                    # Otro provider+modelo
        "groq",                              # Default groq
        "grok:grok-3",                       # Modelo especifico
    ]

    print("Routing tests:")
    print(f"{'Spec':<35} {'Provider':<12} {'Model':<28} {'Latency'}")
    print("-" * 85)

    for spec in test_specs:
        result = router.route(spec, "Explica Python en 2 lineas")
        display_spec = spec if spec else "(default)"
        print(f"{display_spec:<35} {result['provider']:<12} "
              f"{result['model']:<28} {result['latency_ms']}ms")

    # Casos de error
    print("\nError handling:")
    error_specs = [
        "anthropic",                         # Provider no registrado
        "deepseek:gpt-5.3",                  # Modelo incorrecto
    ]

    for spec in error_specs:
        try:
            router.resolve(spec)
        except ValueError as e:
            print(f"  {spec:<35} -> ERROR: {e}")


if __name__ == "__main__":
    main()
