# Pattern 04: Context Window-Aware Routing

## Problema

Los context windows de marketing no coinciden con la realidad. DeepSeek dice 128K pero el limite real es ~64K. Si mandas un prompt de 80K tokens a DeepSeek, falla silenciosamente o trunca. Necesitas routing inteligente que respete los limites reales.

## Solucion

Un router que:
1. Estima tokens del prompt (regla: ~4 chars = 1 token)
2. Consulta una tabla de context windows verificados en produccion
3. Selecciona automaticamente el provider mas eficiente que soporte el tamano
4. Reserva headroom para la respuesta esperada

## Diagrama

```
  Input prompt (N tokens)
           |
           v
  +--------+--------+
  | Token Estimator  |
  | (~4 chars = 1tk) |
  +--------+--------+
           |
           v
  +--------+---------+
  | Context Window    |
  | Selector          |
  |                   |
  | if N < 64K:       |
  |   -> DeepSeek     |  (barato, bueno para prompts cortos)
  | if 64K <= N < 128K|
  |   -> OpenAI       |  (balance calidad/contexto)
  | if N >= 128K:     |
  |   -> Gemini       |  (1M context, unico viable)
  +--------+---------+
           |
           v
  +--------+---------+
  | Headroom Check    |
  | context_window    |
  |   - prompt_tokens |
  |   - output_reserve|
  |   = available     |
  +-------------------+
```

## Context Windows: Marketing vs Realidad

Datos verificados en un gateway multi-AI en produccion (marzo 2026):

| Provider | Modelo | Marketing | Real | Output Max |
|----------|--------|-----------|------|------------|
| DeepSeek | deepseek-chat (V3) | 128K | **64K** | 8K |
| OpenAI | gpt-5.3 | 400K | 400K | 128K |
| OpenAI | gpt-4.1 | 1M | 1M | 128K |
| Gemini | gemini-3.1-pro | 1M | 1M | 64K |
| Gemini | gemini-2.5-flash | 1M | 1M | 64K |
| Groq | llama-3.3-70b | 128K | 128K | 8K |
| Grok | grok-4-1 | 131K | 131K | ~4K |

**Nota**: DeepSeek anuncia 128K pero input+output juntos no pueden exceder ~64K en la practica.

## Codigo clave

```python
def estimate_tokens(text: str) -> int:
    """Estimacion rapida: ~4 chars por token."""
    return len(text) // 4

def select_provider(prompt_tokens: int,
                    output_reserve: int = 8_000) -> str:
    """Seleccionar provider por tamano del prompt."""
    total_needed = prompt_tokens + output_reserve

    if total_needed < 56_000:      # 64K - headroom
        return "deepseek"
    elif total_needed < 350_000:   # 400K - headroom
        return "openai"
    else:
        return "gemini"            # 1M, siempre cabe

def validate_fits(provider: str, prompt_tokens: int,
                  output_reserve: int = 8_000) -> bool:
    """Verificar que prompt + output caben en el context window."""
    limits = CONTEXT_LIMITS[provider]
    available = limits["context_window"] - prompt_tokens
    return available >= output_reserve
```

## Cuando usarlo

- Gateway que recibe prompts de tamano variable
- Envio de archivos/codigo a IAs (el tamano varia mucho)
- Quieres optimizar costo: DeepSeek es mas barato para prompts cortos
- Necesitas routing automatico sin que el usuario elija provider

## Cuando NO usarlo

- Todos tus prompts son de tamano similar
- El usuario siempre elige provider manualmente
- No te importa el costo por token

## Variaciones

1. **Tiered quality**: Agregar preferencia por calidad ademas de tamano
2. **Dynamic limits**: Actualizar limites desde monitoring en tiempo real
3. **Multi-file routing**: Calcular tokens de N archivos + prompt antes de elegir
4. **Overflow splitting**: Si excede todos los limits, partir en chunks y concatenar

## Conceptos relacionados

- [Multi-Provider Router](../01-multi-provider-router/) - Router base que este pattern extiende
- [Response Normalization](../03-response-normalization/) - Output uniforme post-routing
