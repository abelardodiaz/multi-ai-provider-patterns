# Multi-AI Provider Patterns

**Patterns de produccion para gateways multi-IA con multiples providers.**

> Production patterns for multi-AI gateways with multiple providers.

---

## Que es esto?

Una coleccion de 6 patterns extraidos de un gateway multi-AI en produccion que maneja 7+ providers de IA. Cada pattern incluye documentacion detallada, diagramas ASCII y ejemplos funcionales que puedes copiar y adaptar.

Estos patterns resuelven problemas concretos que aparecen cuando construyes un gateway que:
- Conecta multiples providers (OpenAI, Gemini, DeepSeek, Groq, Grok, etc.)
- Necesita routing inteligente por tamano y costo
- Debe sobrevivir caidas de providers sin afectar al usuario
- Coordina multiples IAs para debates y auto-mejora

## Patterns

| # | Pattern | Descripcion |
|---|---------|-------------|
| 01 | [Multi-Provider Router](patterns/01-multi-provider-router/) | Registry de providers, formato `provider:modelo`, defaults |
| 02 | [Circuit Breaker + Auto-Degradation](patterns/02-circuit-breaker-auto-degradation/) | 3 fallos = 5 min offline, fallback automatico, rate limiting |
| 03 | [Response Normalization](patterns/03-response-normalization/) | Formato uniforme `{id, response, tokens, provider}` para cualquier provider |
| 04 | [Context Window-Aware Routing](patterns/04-context-window-routing/) | Routing por tamano real: <64K->DeepSeek, 64-400K->OpenAI, >400K->Gemini |
| 05 | [Iterative Self-Improvement](patterns/05-iterative-self-improvement/) | Ciclo ping-pong: LLM A responde, LLM B busca, LLM A mejora (max 5 iter) |
| 06 | [Multi-AI Consensus Debate](patterns/06-multi-ai-consensus-debate/) | N providers debaten, threshold dinamico (2 IAs=0.80, 5 IAs=0.50) |

## Ejemplos integrados

| Ejemplo | Patterns | Descripcion |
|---------|----------|-------------|
| [Minimal Gateway](examples/minimal-gateway/) | 01 + 02 + 03 + 04 | Gateway funcional con routing, circuit breaker y normalizacion |
| [AI Debate](examples/ai-debate/) | 05 + 06 | Debate multi-IA con consenso y auto-mejora iterativa |

## Context Windows: Marketing vs Realidad

Datos verificados en produccion (marzo 2026). El marketing miente:

| Provider | Modelo | Marketing | Real | Output Max |
|----------|--------|-----------|------|------------|
| DeepSeek | deepseek-chat (V3) | 128K | **64K** | 8K |
| OpenAI | gpt-5.3 | 400K | 400K | 128K |
| OpenAI | gpt-4.1 | 1M | 1M | 128K |
| Gemini | gemini-3.1-pro | 1M | 1M | 64K |
| Groq | llama-3.3-70b | 128K | 128K | 8K |
| Grok | grok-4-1 | 131K | 131K | ~4K |

**DeepSeek** anuncia 128K pero input+output juntos no pueden exceder ~64K.

## Por que estos patterns?

La mayoria de la documentacion sobre IA se enfoca en un solo provider. Pero cuando operas un gateway multi-provider en produccion, los problemas reales son:

- **Como evitar que un provider caido tumbe todo?** (Pattern 02)
- **Como unificar respuestas de 7 providers distintos?** (Pattern 03)
- **Como elegir provider sin exceder el context window real?** (Pattern 04)
- **Como hacer que dos IAs colaboren para mejorar una respuesta?** (Pattern 05)
- **Como obtener consenso de multiples IAs sobre un tema?** (Pattern 06)

Estos patterns vienen de un gateway corriendo en produccion real, no de demos.

## Como usar

1. **Navega** los patterns que te interesen
2. **Lee** el README de cada uno para entender problema, solucion y variaciones
3. **Copia** los `example.py` como punto de partida
4. **Adapta** a tu stack y necesidades

Los ejemplos usan solo la stdlib de Python. No requieren dependencias externas ni API keys.

## Stack

- **Python 3.12+** - type hints, dataclasses
- **Solo stdlib** - sin dependencias externas en los ejemplos
- **YAML opcional** - para configuracion del gateway (PyYAML)

## Contribuir

Contribuciones bienvenidas. Si tienes patterns de gateways multi-IA en produccion:

1. Fork el repo
2. Agrega tu pattern en `patterns/NN-nombre/`
3. Incluye README.md con: Problema, Solucion, Diagrama, Ejemplo
4. Asegurate que los ejemplos son ejecutables standalone
5. Abre un PR

## Licencia

MIT - ver [LICENSE](LICENSE)
