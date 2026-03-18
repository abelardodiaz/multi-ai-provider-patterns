# AI Debate

Un sistema de debate multi-IA que combina 2 patterns:

- **Pattern 05**: Iterative Self-Improvement (ciclo ping-pong con busquedas)
- **Pattern 06**: Multi-AI Consensus Debate (N providers debaten con threshold)

## Ejecutar

```bash
python debate.py
```

No requiere API keys ni dependencias externas. Usa mock providers.

## Que demuestra

1. **Debate con consenso**: 3 IAs debaten hasta alcanzar threshold
2. **Auto-mejora iterativa**: LLM A responde, pide busquedas, LLM B busca, LLM A mejora
3. **Threshold dinamico**: 2 IAs=0.80, 3 IAs=0.70, 5 IAs=0.50
4. **Terminacion inteligente**: consenso, max iteraciones o estancamiento

## Modos

```
debate.py          # Ejecuta ambos modos en secuencia

Modo 1: Debate consenso (3 IAs debaten FastAPI vs Django)
Modo 2: Auto-mejora (deepseek responde, gemini busca, deepseek mejora)
```

## Adaptar a produccion

1. Reemplazar mocks con llamadas reales a APIs de providers
2. Usar similaridad semantica (embeddings) en vez de Jaccard
3. Agregar web_search real via Brave/Google para el ciclo ping-pong
4. Persistir resultados de debates para referencia futura
