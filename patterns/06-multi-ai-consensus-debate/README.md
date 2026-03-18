# Pattern 06: Multi-AI Consensus Debate

## Problema

Una sola IA puede tener sesgos o limitaciones. Para preguntas complejas necesitas multiples perspectivas. Pero simplemente pedir a 3 IAs y promediar no funciona -- necesitas que debatan, contrasten y converjan.

## Solucion

N providers debaten sobre un tema con un threshold dinamico de consenso:

1. Cada provider responde al prompt inicial
2. Cada provider ve las respuestas de los otros y contraargumenta
3. Un moderador calcula similitud entre posiciones
4. Si similitud >= threshold -> consenso alcanzado, termina
5. Si no hay consenso y se agotan iteraciones -> genera sintesis automatica

**Threshold dinamico** (a mas participantes, menor el threshold porque es mas dificil que todos coincidan):
- 2 IAs = 0.80
- 3 IAs = 0.70
- 4 IAs = 0.60
- 5 IAs = 0.50

## Diagrama

```
  Prompt inicial
       |
       +-----------+-----------+
       |           |           |
  +----+---+  +----+---+  +---+----+
  | IA #1  |  | IA #2  |  | IA #3  |
  | OpenAI |  | Gemini |  |DeepSeek|
  +----+---+  +----+---+  +---+----+
       |           |           |
       v           v           v
  Respuesta 1  Respuesta 2  Respuesta 3
       |           |           |
       +-----+-----+-----+----+
             |           |
             v           v
  +----------+-----------+--------+
  |       Moderador               |
  |  1. Calcular similitud        |
  |  2. threshold = f(N_ias)      |
  |  3. similitud >= threshold?   |
  +----------+--------------------+
             |
        +----+----+
        |         |
     >= th     < th
        |         |
        v         v
    CONSENSO   Siguiente iteracion
    (terminar) (cada IA ve las otras)
        |         |
        v         v
    Resultado  ... hasta max_iter
    final      o estancamiento
               -> Sintesis forzada
```

## Codigo clave

```python
def calculate_threshold(n_providers: int) -> float:
    """Threshold dinamico basado en numero de participantes."""
    thresholds = {2: 0.80, 3: 0.70, 4: 0.60, 5: 0.50}
    return thresholds.get(n_providers, max(0.40, 1.0 - n_providers * 0.10))

def calculate_similarity(responses: list[str]) -> float:
    """Similitud entre respuestas usando Jaccard sobre keywords."""
    if len(responses) < 2:
        return 1.0

    keyword_sets = [extract_keywords(r) for r in responses]
    similarities = []
    for i in range(len(keyword_sets)):
        for j in range(i + 1, len(keyword_sets)):
            intersection = keyword_sets[i] & keyword_sets[j]
            union = keyword_sets[i] | keyword_sets[j]
            if union:
                similarities.append(len(intersection) / len(union))

    return sum(similarities) / len(similarities) if similarities else 0.0

async def run_debate(providers: list[str], prompt: str,
                     max_iterations: int = 3) -> DebateResult:
    threshold = calculate_threshold(len(providers))

    # Ronda inicial
    responses = {p: await call(p, prompt) for p in providers}

    for iteration in range(max_iterations):
        similarity = calculate_similarity(list(responses.values()))
        if similarity >= threshold:
            return DebateResult(consensus=True, ...)

        # Siguiente ronda: cada IA ve las respuestas de las otras
        for provider in providers:
            others = {k: v for k, v in responses.items() if k != provider}
            responses[provider] = await call(provider,
                f"Otras posiciones: {others}. Responde/contrasta.")

    return DebateResult(consensus=False, synthesis=synthesize(responses))
```

## Cuando usarlo

- Decisiones tecnicas donde necesitas multiples perspectivas
- Verificacion de hechos: si 3 IAs coinciden, mayor confianza
- Code review multi-IA: cada una revisa desde angulo distinto
- Preguntas controversiales o con multiples respuestas validas

## Cuando NO usarlo

- Preguntas con respuesta unica y objetiva (no necesitas debate)
- Cuando la latencia importa (un debate toma 3-5x mas que una consulta)
- Presupuesto limitado (multiplica tokens por numero de IAs * iteraciones)

## Variaciones

1. **Weighted votes**: Dar mas peso a providers que historicamente son mas precisos
2. **Expert roles**: Asignar roles especificos (optimista, critico, neutral)
3. **Early termination**: Detectar estancamiento (mismos argumentos) y forzar sintesis
4. **File-augmented**: Enviar archivos como contexto a todos los participantes
5. **Web-augmented**: Busqueda web inicial, resultados inyectados a todos los providers

## Conceptos relacionados

- [Iterative Self-Improvement](../05-iterative-self-improvement/) - Auto-mejora con busquedas
- [Response Normalization](../03-response-normalization/) - Formato uniforme para comparar respuestas
