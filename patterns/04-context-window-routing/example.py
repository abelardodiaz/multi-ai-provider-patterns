"""Pattern 04: Context Window-Aware Routing

Seleccion automatica de provider segun tamano del prompt.
Usa context windows reales verificados en produccion.

Ejecutar:
    python example.py
"""

from dataclasses import dataclass


# --- Context Window Limits (verified in production, March 2026) ---

@dataclass
class ContextLimit:
    """Limites reales de un provider/modelo."""
    provider: str
    model: str
    context_window: int      # Real, no marketing
    max_output: int
    cost_tier: int           # 1=barato, 3=caro

    @property
    def max_input(self) -> int:
        """Maximo input = context_window - output reservado."""
        return self.context_window - self.max_output


CONTEXT_LIMITS = [
    ContextLimit("deepseek", "deepseek-chat", 64_000, 8_000, cost_tier=1),
    ContextLimit("groq", "llama-3.3-70b", 128_000, 8_000, cost_tier=1),
    ContextLimit("grok", "grok-4-1-fast-reasoning", 131_000, 4_000, cost_tier=2),
    ContextLimit("openai", "gpt-5.3", 400_000, 128_000, cost_tier=2),
    ContextLimit("openai", "gpt-4.1", 1_000_000, 128_000, cost_tier=3),
    ContextLimit("gemini", "gemini-3.1-pro-preview", 1_000_000, 64_000, cost_tier=2),
    ContextLimit("gemini", "gemini-2.5-flash", 1_000_000, 64_000, cost_tier=1),
]


# --- Token Estimator ---

def estimate_tokens(text: str) -> int:
    """Estimacion rapida: ~4 caracteres = 1 token.

    Suficientemente precisa para routing. Para billing
    exacto, usar el tokenizer del provider.
    """
    return max(1, len(text) // 4)


def estimate_tokens_for_files(files: list[dict]) -> int:
    """Estimar tokens de una lista de archivos.

    Args:
        files: [{"name": "file.py", "content": "..."}, ...]
    """
    total_chars = sum(
        len(f.get("content", "")) + len(f.get("name", "")) + 20  # overhead
        for f in files
    )
    return estimate_tokens("x" * total_chars)


# --- Context Window Router ---

class ContextWindowRouter:
    """Selecciona provider automaticamente segun tamano del prompt."""

    def __init__(self, limits: list[ContextLimit],
                 output_reserve: int = 8_000):
        # Ordenar por costo (barato primero), luego por context_window
        self._limits = sorted(limits, key=lambda x: (x.cost_tier, x.context_window))
        self._output_reserve = output_reserve

    def select(self, prompt_tokens: int,
               output_reserve: int | None = None,
               prefer_cheap: bool = True) -> ContextLimit | None:
        """Seleccionar el mejor provider para el tamano dado.

        Args:
            prompt_tokens: Tokens estimados del prompt
            output_reserve: Tokens a reservar para output
            prefer_cheap: Si True, prefiere el mas barato que quepa
        """
        reserve = output_reserve or self._output_reserve
        total_needed = prompt_tokens + reserve

        candidates = [
            limit for limit in self._limits
            if limit.context_window >= total_needed
        ]

        if not candidates:
            return None

        if prefer_cheap:
            # Ya ordenados por costo
            return candidates[0]
        else:
            # Mayor context window disponible
            return max(candidates, key=lambda x: x.context_window)

    def select_for_text(self, text: str, **kwargs) -> ContextLimit | None:
        """Convenience: estimar tokens y seleccionar."""
        tokens = estimate_tokens(text)
        return self.select(tokens, **kwargs)

    def select_for_files(self, prompt: str, files: list[dict],
                         **kwargs) -> ContextLimit | None:
        """Seleccionar provider para prompt + archivos."""
        prompt_tokens = estimate_tokens(prompt)
        file_tokens = estimate_tokens_for_files(files)
        total = prompt_tokens + file_tokens
        return self.select(total, **kwargs)

    def validate(self, provider: str, model: str,
                 prompt_tokens: int,
                 output_reserve: int | None = None) -> dict:
        """Validar si un prompt cabe en un provider/modelo especifico."""
        reserve = output_reserve or self._output_reserve

        limit = None
        for l in self._limits:
            if l.provider == provider and l.model == model:
                limit = l
                break

        if not limit:
            return {"fits": False, "reason": f"Provider {provider}/{model} no registrado"}

        total_needed = prompt_tokens + reserve
        available = limit.context_window - prompt_tokens

        if total_needed > limit.context_window:
            return {
                "fits": False,
                "reason": f"Necesita {total_needed:,} tokens, limite es {limit.context_window:,}",
                "suggestion": self.select(prompt_tokens, reserve),
            }

        return {
            "fits": True,
            "available_for_output": available,
            "usage_percent": round(prompt_tokens / limit.context_window * 100, 1),
        }


# --- Demo ---

def main():
    router = ContextWindowRouter(CONTEXT_LIMITS)

    print("=== Context Window-Aware Routing Demo ===\n")

    # Mostrar limites conocidos
    print("Context Windows (verificados en produccion):")
    print(f"{'Provider':<12} {'Model':<28} {'Context':<12} {'Max Output':<12} {'Cost'}")
    print("-" * 75)
    for limit in sorted(CONTEXT_LIMITS, key=lambda x: x.context_window):
        print(f"{limit.provider:<12} {limit.model:<28} "
              f"{limit.context_window:>10,}  {limit.max_output:>10,}  "
              f"{'$' * limit.cost_tier}")
    print()

    # Test: routing por tamano
    test_cases = [
        ("Prompt corto (500 tokens)", 500),
        ("Prompt mediano (30K tokens)", 30_000),
        ("Prompt grande (60K tokens)", 60_000),
        ("Codigo extenso (100K tokens)", 100_000),
        ("Codebase completo (200K tokens)", 200_000),
        ("Contexto masivo (500K tokens)", 500_000),
        ("Excede todo (2M tokens)", 2_000_000),
    ]

    print("Routing automatico por tamano:")
    print(f"{'Caso':<40} {'Tokens':<12} {'Provider':<12} {'Model'}")
    print("-" * 90)

    for description, tokens in test_cases:
        result = router.select(tokens)
        if result:
            print(f"{description:<40} {tokens:>10,}  {result.provider:<12} {result.model}")
        else:
            print(f"{description:<40} {tokens:>10,}  ** NO CABE EN NINGUN PROVIDER **")

    # Test: routing con archivos
    print("\nRouting con archivos:")
    mock_files = [
        {"name": "main.py", "content": "x" * 10_000},
        {"name": "utils.py", "content": "x" * 5_000},
        {"name": "config.py", "content": "x" * 2_000},
    ]
    file_tokens = estimate_tokens_for_files(mock_files)
    prompt_tokens = estimate_tokens("Revisa este codigo y sugiere mejoras")
    total = file_tokens + prompt_tokens

    result = router.select_for_files("Revisa este codigo", mock_files)
    print(f"  3 archivos ({file_tokens:,} tokens) + prompt ({prompt_tokens} tokens)")
    print(f"  Total: {total:,} tokens")
    if result:
        print(f"  Seleccionado: {result.provider}/{result.model} "
              f"(context: {result.context_window:,})")

    # Test: validacion
    print("\nValidacion de provider especifico:")
    validations = [
        ("deepseek", "deepseek-chat", 50_000),
        ("deepseek", "deepseek-chat", 60_000),
        ("openai", "gpt-5.3", 300_000),
    ]

    for provider, model, tokens in validations:
        result = router.validate(provider, model, tokens)
        if result["fits"]:
            print(f"  {provider}/{model} con {tokens:,}tk: OK "
                  f"({result['usage_percent']}% usado, "
                  f"{result['available_for_output']:,} disponible)")
        else:
            print(f"  {provider}/{model} con {tokens:,}tk: NO CABE - {result['reason']}")
            if result.get("suggestion"):
                s = result["suggestion"]
                print(f"    Sugerencia: {s.provider}/{s.model}")


if __name__ == "__main__":
    main()
