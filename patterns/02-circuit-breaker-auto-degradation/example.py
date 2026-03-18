"""Pattern 02: Circuit Breaker + Auto-Degradation

Circuit breaker por provider: 3 fallos = 5 min offline.
Incluye rate limiting y fallback automatico.

Ejecutar:
    python example.py
"""

import time
from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum


# --- Circuit Breaker ---

class CircuitState(Enum):
    CLOSED = "closed"       # Normal: requests pasan
    OPEN = "open"           # Offline: requests bloqueados
    HALF_OPEN = "half_open" # Testing: 1 request de prueba


@dataclass
class CircuitBreaker:
    """Circuit breaker para un provider individual."""
    provider: str
    max_failures: int = 3
    recovery_seconds: int = 300  # 5 minutos

    state: CircuitState = field(default=CircuitState.CLOSED, init=False)
    failure_count: int = field(default=0, init=False)
    success_count: int = field(default=0, init=False)
    last_failure_time: float = field(default=0.0, init=False)
    total_trips: int = field(default=0, init=False)

    def can_execute(self) -> bool:
        """Verificar si se puede ejecutar un request."""
        if self.state == CircuitState.CLOSED:
            return True

        if self.state == CircuitState.OPEN:
            elapsed = time.monotonic() - self.last_failure_time
            if elapsed >= self.recovery_seconds:
                self.state = CircuitState.HALF_OPEN
                return True
            return False

        # HALF_OPEN: dejar pasar 1 request de prueba
        return True

    def record_success(self):
        """Registrar request exitoso."""
        self.success_count += 1

        if self.state == CircuitState.HALF_OPEN:
            # Recovery exitoso
            self.state = CircuitState.CLOSED
            self.failure_count = 0

        elif self.state == CircuitState.CLOSED:
            self.failure_count = 0

    def record_failure(self):
        """Registrar request fallido."""
        self.failure_count += 1
        self.last_failure_time = time.monotonic()

        if self.state == CircuitState.HALF_OPEN:
            # Sigue fallando, reabrir
            self.state = CircuitState.OPEN
            self.total_trips += 1

        elif self.failure_count >= self.max_failures:
            # Limite alcanzado, abrir circuito
            self.state = CircuitState.OPEN
            self.total_trips += 1

    def time_until_recovery(self) -> float:
        """Segundos hasta que se intente recovery."""
        if self.state != CircuitState.OPEN:
            return 0.0
        elapsed = time.monotonic() - self.last_failure_time
        remaining = self.recovery_seconds - elapsed
        return max(0.0, remaining)

    def status(self) -> dict:
        return {
            "provider": self.provider,
            "state": self.state.value,
            "failures": self.failure_count,
            "successes": self.success_count,
            "trips": self.total_trips,
            "recovery_in": f"{self.time_until_recovery():.0f}s"
                           if self.state == CircuitState.OPEN else "n/a",
        }


# --- Rate Limiter ---

@dataclass
class RateLimiter:
    """Rate limiter por provider."""
    max_per_second: float = 1.0
    max_per_month: int = 2000

    _last_call: float = field(default=0.0, init=False)
    _monthly_count: int = field(default=0, init=False)
    _month_start: float = field(default_factory=time.monotonic, init=False)

    @property
    def min_interval(self) -> float:
        return 1.0 / self.max_per_second

    def acquire(self) -> tuple[bool, str]:
        """Intentar adquirir slot. Retorna (ok, razon)."""
        now = time.monotonic()

        # Reset mensual (simplificado: cada 30 dias)
        if now - self._month_start > 30 * 24 * 3600:
            self._monthly_count = 0
            self._month_start = now

        # Check rate per second
        if now - self._last_call < self.min_interval:
            wait = self.min_interval - (now - self._last_call)
            return False, f"rate_limit: esperar {wait:.2f}s"

        # Check monthly limit
        if self._monthly_count >= self.max_per_month:
            return False, f"monthly_limit: {self._monthly_count}/{self.max_per_month}"

        self._last_call = now
        self._monthly_count += 1
        return True, "ok"


# --- Provider with Circuit Breaker ---

@dataclass
class ProtectedProvider:
    """Provider protegido con circuit breaker + rate limiter."""
    name: str
    breaker: CircuitBreaker
    limiter: RateLimiter
    fallback: str | None = None  # Nombre del provider de fallback

    def execute(self, prompt: str,
                mock_fail: bool = False) -> dict:
        """Ejecutar request con proteccion.

        Args:
            prompt: El prompt a enviar
            mock_fail: Simular fallo (para demo)
        """
        # 1. Check rate limit (in production, enforce strictly)
        can_proceed, reason = self.limiter.acquire()
        if not can_proceed:
            # In demo mode, log but continue. In production: return error
            pass

        # 2. Check circuit breaker
        if not self.breaker.can_execute():
            recovery = self.breaker.time_until_recovery()
            return {
                "status": "circuit_open",
                "provider": self.name,
                "recovery_in": f"{recovery:.0f}s",
                "fallback": self.fallback,
            }

        # 3. Execute (mock)
        try:
            if mock_fail:
                raise ConnectionError(f"{self.name} timeout")

            # Simular respuesta exitosa
            result = f"[{self.name}] Respuesta a: {prompt[:40]}"
            self.breaker.record_success()
            return {"status": "ok", "provider": self.name,
                    "response": result}

        except Exception as e:
            self.breaker.record_failure()
            state = self.breaker.state.value
            return {
                "status": "error",
                "provider": self.name,
                "error": str(e),
                "circuit_state": state,
                "fallback": self.fallback,
            }


# --- Gateway with Fallback ---

class ResilientGateway:
    """Gateway que maneja fallos con circuit breaker y fallback."""

    def __init__(self):
        self._providers: dict[str, ProtectedProvider] = {}

    def add_provider(self, name: str, fallback: str | None = None,
                     max_failures: int = 3,
                     recovery_seconds: int = 300):
        breaker = CircuitBreaker(
            provider=name,
            max_failures=max_failures,
            recovery_seconds=recovery_seconds,
        )
        limiter = RateLimiter(max_per_second=100.0, max_per_month=20000)
        self._providers[name] = ProtectedProvider(
            name=name, breaker=breaker, limiter=limiter,
            fallback=fallback,
        )

    def call(self, provider: str, prompt: str,
             mock_fail: bool = False) -> dict:
        """Llamar provider con fallback automatico."""
        p = self._providers.get(provider)
        if not p:
            return {"status": "error", "error": f"Provider {provider} no registrado"}

        result = p.execute(prompt, mock_fail=mock_fail)

        # Auto-fallback si el circuito esta abierto o hay error
        if result["status"] in ("circuit_open", "error") and p.fallback:
            fallback_provider = self._providers.get(p.fallback)
            if fallback_provider and fallback_provider.breaker.can_execute():
                fb_result = fallback_provider.execute(prompt)
                fb_result["original_provider"] = provider
                fb_result["fallback_used"] = True
                return fb_result

        return result

    def status(self) -> list[dict]:
        return [p.breaker.status() for p in self._providers.values()]


# --- Demo ---

def main():
    print("=== Circuit Breaker + Auto-Degradation Demo ===\n")

    # Setup gateway con recovery rapido para demo (5 seg en vez de 5 min)
    gw = ResilientGateway()
    gw.add_provider("deepseek", fallback="gemini",
                    max_failures=3, recovery_seconds=5)
    gw.add_provider("gemini", fallback="openai",
                    max_failures=3, recovery_seconds=5)
    gw.add_provider("openai", fallback=None,
                    max_failures=3, recovery_seconds=5)

    # Fase 1: Requests normales
    print("--- Fase 1: Requests normales ---")
    for i in range(3):
        result = gw.call("deepseek", f"Pregunta {i+1}")
        print(f"  Request {i+1}: {result['status']} ({result['provider']})")

    # Fase 2: DeepSeek empieza a fallar
    print("\n--- Fase 2: DeepSeek falla 3 veces ---")
    for i in range(3):
        result = gw.call("deepseek", f"Pregunta fallida {i+1}",
                         mock_fail=True)
        breaker_state = gw._providers["deepseek"].breaker.state.value
        fb = result.get("fallback_used", False)
        provider = result["provider"]
        print(f"  Fallo {i+1}: deepseek circuit={breaker_state}, "
              f"response via {provider}"
              f"{' (fallback)' if fb else ''}")

    # Fase 3: Siguiente request usa fallback automatico
    print("\n--- Fase 3: Fallback automatico a Gemini ---")
    result = gw.call("deepseek", "Pregunta despues del fallo")
    print(f"  Status: {result['status']}")
    print(f"  Provider usado: {result['provider']}")
    print(f"  Fallback: {result.get('fallback_used', False)}")
    print(f"  Original: {result.get('original_provider', 'n/a')}")

    # Status general
    print("\n--- Status de circuitos ---")
    for s in gw.status():
        print(f"  {s['provider']:<12} state={s['state']:<10} "
              f"failures={s['failures']} trips={s['trips']} "
              f"recovery={s['recovery_in']}")

    # Fase 4: Recovery despues de esperar
    print("\n--- Fase 4: Esperando recovery (5 seg para demo) ---")
    time.sleep(5.5)
    result = gw.call("deepseek", "Pregunta post-recovery")
    print(f"  Status: {result['status']}")
    print(f"  Provider: {result['provider']}")

    breaker_status = gw._providers["deepseek"].breaker.status()
    print(f"  Circuit state: {breaker_status['state']}")

    print("\n--- Status final ---")
    for s in gw.status():
        print(f"  {s['provider']:<12} state={s['state']:<10} "
              f"successes={s['successes']} trips={s['trips']}")


if __name__ == "__main__":
    main()
