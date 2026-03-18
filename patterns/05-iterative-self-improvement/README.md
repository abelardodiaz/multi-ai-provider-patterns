# Pattern 05: Iterative Self-Improvement (Ping-Pong)

## Problema

Una sola llamada a un LLM no siempre produce la mejor respuesta. El LLM sabe que le falta informacion pero no puede buscarla. El resultado es una respuesta incompleta o con datos desactualizados.

## Solucion

Ciclo ping-pong entre dos LLMs:

1. **LLM A** (respondedor) recibe la pregunta y responde
2. Si LLM A necesita info, incluye `[BUSQUEDAS_SOLICITADAS]` en su respuesta
3. **LLM B** (buscador) ejecuta las busquedas con acceso a internet
4. LLM A recibe los resultados y mejora su respuesta
5. Repite hasta que LLM A este satisfecho o se alcance el maximo de iteraciones (default: 5)

La clave: el LLM A decide que buscar y cuando parar. No es un loop fijo -- es auto-regulado.

## Diagrama

```
  Pregunta del usuario
           |
           v
  +--------+--------+
  |     LLM A       |
  |  (respondedor)  |
  |  deepseek/etc   |
  +--------+--------+
           |
           v
  Respuesta + [BUSQUEDAS_SOLICITADAS]?
           |
      +----+----+
      |         |
   Sin busq.  Con busquedas
      |         |
      v         v
   FINAL   +---+---+          +--------+--------+
           | Parse |--------->|     LLM B       |
           | queries|         |  (buscador)     |
           +-------+         |  gemini + web    |
                              +--------+--------+
                                       |
                              Resultados de busqueda
                                       |
                              +--------+--------+
                              |   Merge results  |
                              |   + re-prompt    |
                              |   LLM A          |
                              +--------+--------+
                                       |
                                       v
                              Iteracion N+1...
                              (max 5 iteraciones)
```

## Codigo clave

```python
SEARCH_TAG_START = "[BUSQUEDAS_SOLICITADAS]"
SEARCH_TAG_END = "[/BUSQUEDAS_SOLICITADAS]"

def extract_searches(response: str) -> list[dict]:
    """Extraer queries de busqueda de la respuesta del LLM."""
    if SEARCH_TAG_START not in response:
        return []

    block = response.split(SEARCH_TAG_START)[1].split(SEARCH_TAG_END)[0]
    searches = []
    for line in block.strip().split("\n"):
        if "QUERY:" in line and "MOTIVO:" in line:
            parts = line.split("QUERY:")[1].split("MOTIVO:")
            searches.append({
                "query": parts[0].strip().strip("|"),
                "reason": parts[1].strip() if len(parts) > 1 else "",
            })
    return searches[:3]  # Max 3 por iteracion

async def improvement_cycle(question: str, max_iterations: int = 5):
    """Ciclo completo de auto-mejora."""
    response_a = await call_llm_a(question + SEARCH_SUFFIX)

    for iteration in range(max_iterations):
        searches = extract_searches(response_a)
        if not searches:
            break  # LLM A esta satisfecho

        # LLM B busca
        results = []
        for search in searches:
            result = await call_llm_b(search["query"], web_search=True)
            results.append(result)

        # LLM A mejora con los resultados
        response_a = await call_llm_a(
            merge_results(question, results, iteration)
        )

    return response_a
```

## Cuando usarlo

- Preguntas que requieren datos actualizados (precios, versiones, comparativas)
- Investigacion tecnica donde el LLM necesita verificar hechos
- Respuestas que mejoran significativamente con informacion de internet
- Tareas de investigacion profunda donde una sola iteracion no basta

## Cuando NO usarlo

- Preguntas simples con respuestas conocidas
- Cuando la latencia importa mas que la calidad (el ciclo toma 30-60s)
- Entornos sin acceso a busqueda web
- Preguntas de opinion o creativas (no necesitan busqueda)

## Variaciones

1. **Single-LLM**: Usar el mismo LLM para responder y buscar (mas simple, menos versatil)
2. **Parallel search**: Ejecutar las 3 busquedas en paralelo en vez de secuencial
3. **Budget-aware**: Limitar iteraciones por costo estimado
4. **Human-in-the-loop**: Mostrar busquedas propuestas al usuario antes de ejecutarlas

## Conceptos relacionados

- [Multi-AI Consensus Debate](../06-multi-ai-consensus-debate/) - Multiples IAs debaten entre si
- [Multi-Provider Router](../01-multi-provider-router/) - Router que asigna LLM A y LLM B
