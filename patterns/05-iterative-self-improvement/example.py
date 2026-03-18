"""Pattern 05: Iterative Self-Improvement (Ping-Pong)

Ciclo automatico: LLM A responde, pide busquedas si necesita,
LLM B busca, LLM A mejora. Repite hasta satisfecho (max 5).

Ejecutar:
    python example.py
"""

import re
import time
from dataclasses import dataclass, field


# --- Search Tags ---

SEARCH_TAG_START = "[BUSQUEDAS_SOLICITADAS]"
SEARCH_TAG_END = "[/BUSQUEDAS_SOLICITADAS]"

SEARCH_SUFFIX = """
---
INSTRUCCION ADICIONAL SOBRE BUSQUEDAS WEB:
Se que no tienes acceso directo a internet, pero yo si puedo buscar informacion actualizada por ti.
Si consideras que tu respuesta se beneficiaria de informacion de internet (datos recientes, documentacion actualizada, precios, versiones, benchmarks, etc.), incluye al FINAL de tu respuesta una seccion con el siguiente formato exacto:

[BUSQUEDAS_SOLICITADAS]
1. QUERY: <lo que quieres buscar> | MOTIVO: <por que necesitas esta info>
2. QUERY: <otra busqueda> | MOTIVO: <por que>
[/BUSQUEDAS_SOLICITADAS]

Reglas:
- Maximo 3 busquedas por iteracion
- Las queries deben ser especificas
- Si tu respuesta ya es completa, NO incluyas la seccion
- Nota: ya se han realizado {iteration} iteraciones de busqueda de un maximo de 5.
---
"""


# --- Search Extraction ---

@dataclass
class SearchQuery:
    """Una busqueda solicitada por LLM A."""
    query: str
    reason: str


def extract_searches(response: str) -> list[SearchQuery]:
    """Extraer queries de busqueda de la respuesta del LLM.

    Busca bloque [BUSQUEDAS_SOLICITADAS]...[/BUSQUEDAS_SOLICITADAS]
    y extrae las queries con formato:
        N. QUERY: <texto> | MOTIVO: <razon>
    """
    if SEARCH_TAG_START not in response:
        return []

    try:
        block = response.split(SEARCH_TAG_START)[1].split(SEARCH_TAG_END)[0]
    except IndexError:
        return []

    searches = []
    for line in block.strip().split("\n"):
        line = line.strip()
        if not line or "QUERY:" not in line:
            continue

        # Parsear "N. QUERY: <query> | MOTIVO: <motivo>"
        query_match = re.search(r"QUERY:\s*(.+?)(?:\s*\|\s*MOTIVO:\s*(.+))?$", line)
        if query_match:
            query = query_match.group(1).strip().rstrip("|").strip()
            reason = (query_match.group(2) or "").strip()
            searches.append(SearchQuery(query=query, reason=reason))

    return searches[:3]  # Max 3 por iteracion


def strip_search_block(response: str) -> str:
    """Remover el bloque de busquedas de la respuesta."""
    if SEARCH_TAG_START not in response:
        return response

    before = response.split(SEARCH_TAG_START)[0].rstrip()
    after_parts = response.split(SEARCH_TAG_END)
    after = after_parts[1].strip() if len(after_parts) > 1 else ""
    return (before + "\n" + after).strip()


# --- Mock LLMs ---

class MockLLM_A:
    """Simula el LLM respondedor (LLM A).

    Iteracion 0: Responde parcialmente, pide busquedas
    Iteracion 1: Mejora con resultados, pide mas
    Iteracion 2+: Respuesta final sin busquedas
    """

    def __init__(self, name: str = "deepseek"):
        self.name = name
        self._call_count = 0

    def call(self, prompt: str) -> str:
        self._call_count += 1
        time.sleep(0.05)  # Simular latencia

        if self._call_count == 1:
            return (
                "Python 3.12 introdujo mejoras de performance. "
                "Los benchmarks muestran ~5% de mejora en general.\n\n"
                "Sin embargo, necesito datos mas recientes para darte "
                "informacion precisa sobre Python 3.13.\n\n"
                f"{SEARCH_TAG_START}\n"
                "1. QUERY: Python 3.13 new features changelog | "
                "MOTIVO: necesito las features exactas de 3.13\n"
                "2. QUERY: Python 3.13 vs 3.12 performance benchmarks 2026 | "
                "MOTIVO: comparar performance entre versiones\n"
                f"{SEARCH_TAG_END}"
            )
        elif self._call_count == 2:
            return (
                "Gracias por los resultados. Ahora puedo confirmar:\n\n"
                "Python 3.13 incluye un JIT experimental y mejoras en el GIL. "
                "Los benchmarks muestran 10-15% de mejora en workloads CPU-bound.\n\n"
                "Me falta un dato sobre la adopcion actual.\n\n"
                f"{SEARCH_TAG_START}\n"
                "1. QUERY: Python 3.13 adoption rate pypi stats 2026 | "
                "MOTIVO: completar con datos de adopcion\n"
                f"{SEARCH_TAG_END}"
            )
        else:
            return (
                "RESPUESTA FINAL:\n\n"
                "Python 3.13 (octubre 2024) trae:\n"
                "- JIT compiler experimental (15% mas rapido en CPU-bound)\n"
                "- Free-threaded mode (sin GIL)\n"
                "- Mejoras en mensajes de error\n"
                "- 43% de adopcion en PyPI (marzo 2026)\n\n"
                "Recomendacion: actualizar si tu workload es CPU-bound."
            )


class MockLLM_B:
    """Simula el LLM buscador (LLM B) con acceso a web."""

    def __init__(self, name: str = "gemini"):
        self.name = name

    def search(self, query: str) -> str:
        time.sleep(0.03)  # Simular latencia
        # Simular resultados de busqueda
        results = {
            "Python 3.13": (
                "Python 3.13 (oct 2024): JIT experimental, free-threaded "
                "mode, improved error messages, typing enhancements."
            ),
            "benchmarks": (
                "Benchmarks muestran 10-15% mejora en CPU-bound tasks. "
                "JIT compiler activo en modo experimental."
            ),
            "adoption": (
                "PyPI stats marzo 2026: Python 3.13 tiene 43% de adoption. "
                "3.12 sigue siendo la mas usada con 38%."
            ),
        }

        for key, result in results.items():
            if key.lower() in query.lower():
                return result

        return f"Resultados para '{query}': informacion general disponible."


# --- Improvement Cycle ---

@dataclass
class CycleResult:
    """Resultado del ciclo de auto-mejora."""
    final_response: str
    iterations: int
    searches_executed: int
    total_time_ms: float
    history: list[dict] = field(default_factory=list)


def run_improvement_cycle(question: str,
                          llm_a: MockLLM_A,
                          llm_b: MockLLM_B,
                          max_iterations: int = 5) -> CycleResult:
    """Ejecutar ciclo completo de auto-mejora.

    1. LLM A responde con sufijo de busqueda
    2. Si pide busquedas, LLM B las ejecuta
    3. LLM A recibe resultados y mejora
    4. Repite hasta satisfecho o max_iterations
    """
    start = time.monotonic()
    history = []
    total_searches = 0

    # Iteracion 0: respuesta inicial
    suffix = SEARCH_SUFFIX.format(iteration=0)
    response_a = llm_a.call(question + suffix)

    history.append({
        "iteration": 0,
        "actor": f"LLM_A ({llm_a.name})",
        "action": "respuesta_inicial",
        "response_preview": strip_search_block(response_a)[:100],
    })

    for iteration in range(1, max_iterations + 1):
        # Extraer busquedas solicitadas
        searches = extract_searches(response_a)

        if not searches:
            # LLM A esta satisfecho
            history.append({
                "iteration": iteration,
                "actor": "sistema",
                "action": "ciclo_completo",
                "reason": "sin busquedas solicitadas",
            })
            break

        # Ejecutar busquedas con LLM B
        search_results = []
        for i, search in enumerate(searches):
            result = llm_b.search(search.query)
            search_results.append(result)
            total_searches += 1

            history.append({
                "iteration": iteration,
                "actor": f"LLM_B ({llm_b.name})",
                "action": f"busqueda_{i+1}",
                "query": search.query,
                "reason": search.reason,
                "result_preview": result[:80],
            })

        # Merge resultados y re-llamar LLM A
        merged = "\n\n".join(
            f"Resultado busqueda {i+1}: {r}"
            for i, r in enumerate(search_results)
        )

        suffix = SEARCH_SUFFIX.format(iteration=iteration)
        re_prompt = (
            f"Resultados de las busquedas que solicitaste:\n\n{merged}\n\n"
            f"Con esta informacion, mejora tu respuesta a: {question}\n"
            f"{suffix}"
        )

        response_a = llm_a.call(re_prompt)

        history.append({
            "iteration": iteration,
            "actor": f"LLM_A ({llm_a.name})",
            "action": "respuesta_mejorada",
            "response_preview": strip_search_block(response_a)[:100],
        })

    # Si alcanzo max sin terminar, forzar respuesta final
    if extract_searches(response_a):
        response_a = llm_a.call(
            "Da tu respuesta FINAL. NO solicites mas busquedas."
        )
        history.append({
            "iteration": max_iterations,
            "actor": "sistema",
            "action": "forzar_final",
            "reason": "max iteraciones alcanzado",
        })

    elapsed = (time.monotonic() - start) * 1000
    final = strip_search_block(response_a)

    return CycleResult(
        final_response=final,
        iterations=len([h for h in history if h["actor"].startswith("LLM_A")]),
        searches_executed=total_searches,
        total_time_ms=elapsed,
        history=history,
    )


# --- Demo ---

def main():
    print("=== Iterative Self-Improvement (Ping-Pong) Demo ===\n")

    llm_a = MockLLM_A(name="deepseek")
    llm_b = MockLLM_B(name="gemini")

    question = "Que hay de nuevo en Python 3.13 y vale la pena actualizar?"

    print(f"Pregunta: {question}")
    print(f"LLM A (respondedor): {llm_a.name}")
    print(f"LLM B (buscador): {llm_b.name}")
    print(f"Max iteraciones: 5\n")

    result = run_improvement_cycle(question, llm_a, llm_b)

    # Mostrar historial del ciclo
    print("--- Historial del ciclo ---")
    for entry in result.history:
        actor = entry["actor"]
        action = entry["action"]
        iteration = entry["iteration"]

        if action == "busqueda_1" or action.startswith("busqueda_"):
            print(f"  [{iteration}] {actor}: busco '{entry['query']}'")
            print(f"       -> {entry['result_preview']}")
        elif "response_preview" in entry:
            print(f"  [{iteration}] {actor}: {action}")
            print(f"       {entry['response_preview']}...")
        else:
            reason = entry.get("reason", "")
            print(f"  [{iteration}] {actor}: {action} ({reason})")
        print()

    # Resultado final
    print("--- Resultado ---")
    print(f"Iteraciones: {result.iterations}")
    print(f"Busquedas ejecutadas: {result.searches_executed}")
    print(f"Tiempo total: {result.total_time_ms:.0f}ms")
    print(f"\nRespuesta final:\n{result.final_response}")

    # Test: pregunta simple sin busquedas
    print("\n\n=== Test: Pregunta sin necesidad de busqueda ===")
    print("(Usando LLM que responde directo sin pedir busquedas)\n")

    # Simular LLM que no pide busquedas
    class DirectLLM:
        name = "direct"
        def call(self, prompt):
            return "Python es un lenguaje interpretado de alto nivel."

    result2 = run_improvement_cycle(
        "Que es Python?",
        DirectLLM(),
        llm_b,
    )
    print(f"Iteraciones: {result2.iterations}")
    print(f"Busquedas: {result2.searches_executed}")
    print(f"Respuesta: {result2.final_response}")


if __name__ == "__main__":
    main()
