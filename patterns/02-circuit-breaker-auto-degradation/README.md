# Pattern 02: Circuit Breaker + Auto-Degradation

## Problema

Un provider de IA se cae o empieza a responder con errores. Tu gateway sigue mandando requests, acumulando timeouts y degradando la experiencia de todos los usuarios. Rate limits se desperdician en un provider muerto.

## Solucion

Circuit breaker por provider con 3 estados:

1. **CLOSED** (normal): Requests pasan, se cuentan fallos
2. **OPEN** (offline): 3 fallos consecutivos = 5 minutos offline automatico. Requests se redirigen al fallback
3. **HALF-OPEN** (testing): Despues de 5 min, deja pasar 1 request de prueba. Si funciona -> CLOSED. Si falla -> OPEN otra vez

Cada provider tiene su circuito independiente. Rate limiting integrado como sub-pattern.

## Diagrama

```
                    +------------------+
                    |     Request      |
                    +--------+---------+
                             |
                    +--------+---------+
                    | Circuit Breaker  |
                    | State Check      |
                    +--------+---------+
                             |
              +--------------+--------------+
              |              |              |
        +-----+----+  +-----+-----+  +-----+-----+
        |  CLOSED  |  |   OPEN    |  | HALF-OPEN |
        | (normal) |  | (offline) |  | (testing) |
        +-----+----+  +-----+-----+  +-----+-----+
              |              |              |
              v              v              v
         Call provider  Use fallback   Try 1 request
              |              |              |
         +----+----+        |         +----+----+
         | Success |        |         |  Result |
         | / Fail  |        |         +----+----+
         +----+----+        |              |
              |             |         +----+----+
         Update             |         | OK=CLOSE|
         failure            |         | FAIL=   |
         counter            |         |   OPEN  |
                            |         +---------+

  Timeline:
  --------
  [ok][ok][FAIL][FAIL][FAIL] -> OPEN (5 min)
                                  |
                                  +-> HALF-OPEN -> [ok] -> CLOSED
                                  |
                                  +-> HALF-OPEN -> [FAIL] -> OPEN (5 min mas)
```

## Codigo clave

```python
class CircuitBreaker:
    CLOSED = "closed"
    OPEN = "open"
    HALF_OPEN = "half_open"

    def __init__(self, provider: str, max_failures: int = 3,
                 recovery_seconds: int = 300):
        self.provider = provider
        self.max_failures = max_failures
        self.recovery_seconds = recovery_seconds
        self.state = self.CLOSED
        self.failure_count = 0
        self.last_failure_time = 0.0

    def can_execute(self) -> bool:
        if self.state == self.CLOSED:
            return True
        if self.state == self.OPEN:
            elapsed = time.monotonic() - self.last_failure_time
            if elapsed >= self.recovery_seconds:
                self.state = self.HALF_OPEN
                return True
            return False
        if self.state == self.HALF_OPEN:
            return True
        return False

    def record_success(self):
        self.failure_count = 0
        self.state = self.CLOSED

    def record_failure(self):
        self.failure_count += 1
        self.last_failure_time = time.monotonic()
        if self.failure_count >= self.max_failures:
            self.state = self.OPEN
```

## Rate Limiting (sub-pattern)

Complemento del circuit breaker: previene que el propio gateway genere los fallos por exceder rate limits.

```python
class RateLimiter:
    def __init__(self, max_per_second: float = 1.0,
                 max_per_month: int = 2000):
        self.min_interval = 1.0 / max_per_second
        self.monthly_limit = max_per_month
        self.monthly_count = 0
        self.last_call = 0.0

    def acquire(self) -> bool:
        now = time.monotonic()
        if now - self.last_call < self.min_interval:
            return False
        if self.monthly_count >= self.monthly_limit:
            return False
        self.last_call = now
        self.monthly_count += 1
        return True
```

## Cuando usarlo

- Gateway multi-provider donde la disponibilidad importa
- Providers con rate limits estrictos
- Necesitas degradacion graceful (no crash total)
- Quieres evitar cascada de errores por un provider caido

## Cuando NO usarlo

- Solo usas un provider sin alternativa
- Los fallos son aceptables (scripts batch, no real-time)
- El provider tiene su propio retry/fallback built-in

## Variaciones

1. **Weighted fallback**: Elegir fallback por prioridad (no solo "el siguiente")
2. **Exponential backoff**: Duplicar recovery_seconds en cada apertura consecutiva
3. **Metrics-based**: Abrir circuito por latencia alta (p99 > 5s), no solo errores
4. **Distributed state**: Compartir estado del breaker entre instancias (Redis)
5. **Alert integration**: Notificar cuando un circuito se abre/cierra

## Conceptos relacionados

- [Multi-Provider Router](../01-multi-provider-router/) - Router que usa el breaker para fallback
- [Context Window Routing](../04-context-window-routing/) - Puede servir como criterio de fallback
