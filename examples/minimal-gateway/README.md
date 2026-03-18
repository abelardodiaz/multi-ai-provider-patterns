# Minimal Gateway

Un gateway multi-AI funcional que combina 4 patterns:

- **Pattern 01**: Multi-Provider Router (registro y seleccion de providers)
- **Pattern 02**: Circuit Breaker (3 fallos = 5 min offline + fallback)
- **Pattern 03**: Response Normalization (formato uniforme)
- **Pattern 04**: Context Window-Aware Routing (seleccion por tamano)

## Ejecutar

```bash
python gateway.py
```

No requiere API keys ni dependencias externas. Usa mock providers para demostrar el flujo completo.

## Que demuestra

1. Registro de 5 providers desde `config.yaml`
2. Routing por formato `provider:modelo`
3. Routing automatico por tamano del prompt
4. Circuit breaker con fallback cuando un provider falla
5. Normalizacion de respuestas al mismo formato
6. Rate limiting por provider

## Arquitectura

```
  Input (prompt + optional provider:model)
                    |
                    v
  +-----------------+------------------+
  |          Rate Limiter              |
  +-----------------+------------------+
                    |
  +-----------------+------------------+
  |       Context Window Router        |
  |   (auto-select if no provider)     |
  +-----------------+------------------+
                    |
  +-----------------+------------------+
  |        Circuit Breaker             |
  |   (check state, fallback if open)  |
  +-----------------+------------------+
                    |
  +-----------------+------------------+
  |        Provider Adapter            |
  |   (mock: simula API call)          |
  +-----------------+------------------+
                    |
  +-----------------+------------------+
  |     Response Normalizer            |
  |   {id, response, provider, model,  |
  |    tokens, latency, metadata}      |
  +------------------------------------+
```

## Adaptar a produccion

1. Reemplazar `MockAdapter.call()` con `httpx.post()` a las APIs reales
2. Agregar API keys desde variables de entorno
3. Agregar persistencia del circuit breaker state (Redis)
4. Configurar rate limits reales por provider
