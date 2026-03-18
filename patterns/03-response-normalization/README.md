# Pattern 03: Response Normalization

## Problema

Cada provider de IA devuelve respuestas en formatos diferentes: campos distintos, estructuras de tokens incompatibles, metadatos variables. Tu codigo termina lleno de `if provider == "openai"` para parsear cada respuesta.

## Solucion

Una capa de normalizacion que transforma la respuesta de cualquier provider a un formato uniforme:

```python
@dataclass
class NormalizedResponse:
    id: str                    # ID unico de la consulta
    response: str              # Texto de respuesta
    provider: str              # Provider usado
    model: str                 # Modelo especifico
    tokens_input: int          # Tokens de entrada
    tokens_output: int         # Tokens generados
    latency_ms: float          # Latencia total
    timestamp: str             # ISO 8601
    metadata: dict             # Campos extra del provider
```

Cada provider tiene un normalizer registrado. Si mandan un campo extra, va a `metadata`. Si falta un campo, se usa un default seguro.

## Diagrama

```
  Provider A         Provider B         Provider C
  (OpenAI)           (Gemini)           (DeepSeek)
      |                  |                  |
      v                  v                  v
  +--------+        +--------+        +--------+
  | Norm A |        | Norm B |        | Norm C |
  +--------+        +--------+        +--------+
      |                  |                  |
      +------------------+------------------+
                         |
                         v
              +---------------------+
              | NormalizedResponse   |
              | {id, response,      |
              |  provider, model,   |
              |  tokens_input,      |
              |  tokens_output,     |
              |  latency_ms,        |
              |  timestamp,         |
              |  metadata}          |
              +---------------------+
                         |
              +----------+----------+
              |          |          |
           Logging    Billing    App Logic
```

## Codigo clave

```python
class ResponseNormalizer:
    """Registry de normalizers por provider."""

    def __init__(self):
        self._normalizers: dict[str, Callable] = {}

    def register(self, provider: str, normalizer: Callable):
        self._normalizers[provider] = normalizer

    def normalize(self, provider: str, raw: dict,
                  latency_ms: float) -> NormalizedResponse:
        normalizer = self._normalizers.get(provider, self._default)
        return normalizer(raw, latency_ms)

    def _default(self, raw: dict, latency_ms: float) -> NormalizedResponse:
        return NormalizedResponse(
            id=raw.get("id", str(uuid.uuid4())[:8]),
            response=raw.get("text", raw.get("content", "")),
            provider="unknown",
            model=raw.get("model", "unknown"),
            tokens_input=raw.get("usage", {}).get("input", 0),
            tokens_output=raw.get("usage", {}).get("output", 0),
            latency_ms=latency_ms,
            timestamp=datetime.now(timezone.utc).isoformat(),
            metadata={},
        )
```

## Cuando usarlo

- Gateway multi-provider donde necesitas respuestas consistentes
- Sistema de billing que cuenta tokens de providers distintos
- Logging/observabilidad uniforme
- Cualquier app que consume 2+ providers y quiere abstraer las diferencias

## Cuando NO usarlo

- Solo usas un provider (no necesitas normalizar)
- Los datos raw del provider son importantes para tu logica (ej: scores de moderacion)

## Variaciones

1. **Streaming normalizer**: Normaliza chunks de SSE en tiempo real
2. **Conversation state**: Agrega `conversation_id` y `turn_number` para tracking multi-turno (requiere storage externo)
3. **Cost calculator**: Extiende con `cost_usd` calculado desde tokens * precio por modelo
4. **Validation layer**: Rechaza respuestas que no cumplan schema minimo

## Conceptos relacionados

- [Multi-Provider Router](../01-multi-provider-router/) - Usa NormalizedResponse como output
- [Circuit Breaker](../02-circuit-breaker-auto-degradation/) - Normaliza errores para detectar patrones
