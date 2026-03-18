"""AI Debate - Combina patterns 05 + 06.

Dos modos:
1. Debate con consenso: N providers debaten con threshold dinamico
2. Auto-mejora iterativa: LLM A responde, pide busquedas, LLM B busca

Ejecutar:
    python debate.py

No requiere API keys. Usa mock providers.
"""

import re
import time
from dataclasses import dataclass, field


# ============================================================
# Pattern 06: Consensus Debate
# ============================================================

def calculate_threshold(n_providers: int) -> float:
    """Threshold dinamico: mas participantes, menor threshold."""
    thresholds = {2: 0.80, 3: 0.70, 4: 0.60, 5: 0.50}
    return thresholds.get(n_providers, max(0.40, 1.0 - n_providers * 0.10))


def extract_keywords(text: str) -> set[str]:
    """Extraer keywords significativas."""
    text = text.lower()
    words = re.findall(r'\b[a-z]{3,}\b', text)
    stopwords = {
        "the", "and", "for", "are", "but", "not", "you", "all",
        "can", "had", "was", "one", "our", "out", "que", "con",
        "una", "por", "las", "los", "del", "para", "como", "mas",
        "pero", "esta", "esto", "son", "hay", "ser", "sin",
        "sobre", "entre", "cada", "otro", "otra", "muy", "tiene",
    }
    return {w for w in words if w not in stopwords}


def calculate_similarity(responses: list[str]) -> float:
    """Similitud promedio entre pares (Jaccard sobre keywords)."""
    if len(responses) < 2:
        return 1.0

    keyword_sets = [extract_keywords(r) for r in responses]
    similarities = []

    for i in range(len(keyword_sets)):
        for j in range(i + 1, len(keyword_sets)):
            inter = keyword_sets[i] & keyword_sets[j]
            union = keyword_sets[i] | keyword_sets[j]
            similarities.append(len(inter) / len(union) if union else 0.0)

    return sum(similarities) / len(similarities) if similarities else 0.0


# Mock debate responses (3 providers, 3 iterations)
DEBATE_RESPONSES = {
    "openai": [
        ("FastAPI es superior para APIs modernas: async nativo, "
         "validacion Pydantic, documentacion OpenAPI automatica. "
         "Es mas rapido que Flask y mas simple que Django REST."),
        ("Acepto que Django REST tiene ventajas para monolitos con admin. "
         "FastAPI para microservicios, Django REST para apps enterprise "
         "con ORM complejo. Flask queda obsoleto para APIs serias."),
        ("Consenso: FastAPI para APIs dedicadas y microservicios, "
         "Django REST Framework para aplicaciones enterprise con admin "
         "panel y ORM integrado. La eleccion depende del contexto."),
    ],
    "gemini": [
        ("Depende del caso. FastAPI es ideal para APIs RESTful modernas "
         "con alto rendimiento. Django REST Framework ofrece ecosistema "
         "maduro para proyectos enterprise. Flask sirve para prototipos."),
        ("De acuerdo: FastAPI para microservicios modernos, Django REST "
         "para aplicaciones full-stack con admin y ORM. FastAPI tiene "
         "ventaja clara en developer experience y rendimiento."),
        ("Conclusiones claras: FastAPI para microservicios y APIs "
         "dedicadas, Django REST Framework para monolitos enterprise. "
         "FastAPI gana en rendimiento y experiencia de desarrollo."),
    ],
    "deepseek": [
        ("FastAPI sin duda. Rapido, moderno, async nativo, docs "
         "automaticas. Django REST es pesado para APIs simples. "
         "Solo usar Django si ya tienes proyecto Django existente."),
        ("Reconozco que Django REST tiene admin panel y ORM robusto "
         "para proyectos enterprise. FastAPI sigue siendo mi "
         "recomendacion para APIs nuevas donde importa rendimiento."),
        ("Acuerdo final: FastAPI para APIs nuevas y microservicios "
         "donde importa rendimiento. Django REST para enterprise con "
         "admin, ORM complejo y ecosistema maduro."),
    ],
}


@dataclass
class DebateRound:
    iteration: int
    responses: dict[str, str]
    similarity: float
    threshold: float
    consensus: bool


@dataclass
class DebateResult:
    topic: str
    providers: list[str]
    consensus_reached: bool
    final_iteration: int
    final_similarity: float
    threshold: float
    rounds: list[DebateRound]
    synthesis: str
    time_ms: float


def run_debate(providers: list[str], topic: str,
               max_iterations: int = 3) -> DebateResult:
    """Ejecutar debate con consenso dinamico."""
    start = time.monotonic()
    threshold = calculate_threshold(len(providers))
    rounds: list[DebateRound] = []

    for i in range(max_iterations):
        # Obtener respuestas (mock)
        responses = {}
        for p in providers:
            provider_resps = DEBATE_RESPONSES.get(p, [])
            if i < len(provider_resps):
                responses[p] = provider_resps[i]
            else:
                responses[p] = f"[{p}] Sin respuesta adicional."

        similarity = calculate_similarity(list(responses.values()))
        consensus = similarity >= threshold

        rounds.append(DebateRound(
            iteration=i + 1,
            responses=responses,
            similarity=similarity,
            threshold=threshold,
            consensus=consensus,
        ))

        if consensus:
            break

    # Sintesis
    last = rounds[-1]
    if last.consensus:
        common = set()
        for r in last.responses.values():
            common |= extract_keywords(r)
        synthesis = (
            f"CONSENSO ({last.similarity:.2f} >= {threshold:.2f}): "
            f"Los {len(providers)} providers coinciden. "
            f"Temas clave: {', '.join(sorted(list(common))[:8])}."
        )
    else:
        lines = [f"- {p}: {r[:60]}..." for p, r in last.responses.items()]
        synthesis = f"SIN CONSENSO (max iter):\n" + "\n".join(lines)

    return DebateResult(
        topic=topic,
        providers=providers,
        consensus_reached=last.consensus,
        final_iteration=len(rounds),
        final_similarity=last.similarity,
        threshold=threshold,
        rounds=rounds,
        synthesis=synthesis,
        time_ms=(time.monotonic() - start) * 1000,
    )


# ============================================================
# Pattern 05: Iterative Self-Improvement
# ============================================================

SEARCH_TAG_START = "[BUSQUEDAS_SOLICITADAS]"
SEARCH_TAG_END = "[/BUSQUEDAS_SOLICITADAS]"


def extract_searches(response: str) -> list[dict]:
    """Extraer queries de busqueda de la respuesta."""
    if SEARCH_TAG_START not in response:
        return []

    try:
        block = response.split(SEARCH_TAG_START)[1].split(SEARCH_TAG_END)[0]
    except IndexError:
        return []

    searches = []
    for line in block.strip().split("\n"):
        match = re.search(
            r"QUERY:\s*(.+?)(?:\s*\|\s*MOTIVO:\s*(.+))?$", line
        )
        if match:
            searches.append({
                "query": match.group(1).strip().rstrip("|").strip(),
                "reason": (match.group(2) or "").strip(),
            })

    return searches[:3]


def strip_search_block(text: str) -> str:
    """Remover bloque de busquedas."""
    if SEARCH_TAG_START not in text:
        return text
    before = text.split(SEARCH_TAG_START)[0].rstrip()
    parts = text.split(SEARCH_TAG_END)
    after = parts[1].strip() if len(parts) > 1 else ""
    return (before + "\n" + after).strip()


# Mock LLMs para auto-mejora
IMPROVEMENT_RESPONSES = [
    # Iteracion 0: respuesta parcial + pide busquedas
    (
        "Rust vs Go para microservicios en 2026:\n\n"
        "Rust ofrece zero-cost abstractions y seguridad de memoria. "
        "Go tiene goroutines y compilacion rapida. "
        "Necesito datos actualizados para dar una recomendacion.\n\n"
        f"{SEARCH_TAG_START}\n"
        "1. QUERY: Rust vs Go microservices benchmark 2026 | "
        "MOTIVO: comparar rendimiento real\n"
        "2. QUERY: Go vs Rust adoption rate enterprise 2026 | "
        "MOTIVO: datos de adopcion actualizados\n"
        f"{SEARCH_TAG_END}"
    ),
    # Iteracion 1: mejora + pide una busqueda mas
    (
        "Con los benchmarks actualizados:\n\n"
        "- Rust: 2-3x mas rapido en CPU-bound, memory-safe, ideal para "
        "sistemas criticos. Adopcion enterprise creciendo.\n"
        "- Go: 50% mas rapido de escribir, goroutines nativas, "
        "dominante en cloud-native (Kubernetes, Docker).\n\n"
        "Falta un dato sobre tooling.\n\n"
        f"{SEARCH_TAG_START}\n"
        "1. QUERY: Rust developer experience tooling cargo 2026 | "
        "MOTIVO: comparar developer experience\n"
        f"{SEARCH_TAG_END}"
    ),
    # Iteracion 2: respuesta final sin busquedas
    (
        "RECOMENDACION FINAL - Rust vs Go para Microservicios (2026):\n\n"
        "**Usar Go si:** necesitas velocidad de desarrollo, tu equipo es "
        "nuevo en systems programming, o construyes servicios cloud-native "
        "standard. Go es el lenguaje de Kubernetes.\n\n"
        "**Usar Rust si:** necesitas maximo rendimiento, seguridad de "
        "memoria sin GC, o construyes infraestructura critica. "
        "El tooling (cargo) ha mejorado significativamente.\n\n"
        "Datos: Go tiene 3x mas adopcion enterprise, pero Rust crece "
        "30% interanual en backend. Ambos son excelentes opciones."
    ),
]

SEARCH_RESULTS = {
    "benchmark": "Benchmarks 2026: Rust 2.3x mas rapido en HTTP handling, "
                 "Go 1.5x mas rapido en desarrollo. Latencia p99: "
                 "Rust 1.2ms, Go 2.8ms.",
    "adoption": "Stack Overflow 2026: Go 15% uso, Rust 8% uso. "
                "Enterprise: Go en 45% de Fortune 500, Rust en 15%. "
                "Rust crece 30% interanual.",
    "tooling": "Cargo rated 9.2/10 en DX. rust-analyzer lider en LSP. "
               "Go tooling estable pero menos innovador.",
}


@dataclass
class ImprovementResult:
    final_response: str
    iterations: int
    searches_executed: int
    time_ms: float
    history: list[dict]


def run_improvement(question: str,
                    max_iterations: int = 5) -> ImprovementResult:
    """Ciclo de auto-mejora con mock LLMs."""
    start = time.monotonic()
    history = []
    total_searches = 0

    for i, response in enumerate(IMPROVEMENT_RESPONSES):
        time.sleep(0.02)  # Simular latencia

        searches = extract_searches(response)
        clean = strip_search_block(response)

        history.append({
            "iteration": i,
            "actor": "LLM_A (deepseek)",
            "response": clean[:80],
            "searches_requested": len(searches),
        })

        if not searches:
            # Satisfecho
            break

        # Ejecutar busquedas con LLM B
        for search in searches:
            total_searches += 1
            # Buscar resultado mock
            result = "Resultado generico."
            for key, value in SEARCH_RESULTS.items():
                if key in search["query"].lower():
                    result = value
                    break

            history.append({
                "iteration": i,
                "actor": "LLM_B (gemini)",
                "query": search["query"],
                "result": result[:60],
            })

    final = strip_search_block(IMPROVEMENT_RESPONSES[-1])

    return ImprovementResult(
        final_response=final,
        iterations=len([h for h in history if h["actor"].startswith("LLM_A")]),
        searches_executed=total_searches,
        time_ms=(time.monotonic() - start) * 1000,
        history=history,
    )


# ============================================================
# Demo
# ============================================================

def main():
    # ---- Mode 1: Consensus Debate ----
    print("=" * 60)
    print("  MODO 1: DEBATE CON CONSENSO")
    print("=" * 60)

    print("\nThresholds dinamicos:")
    for n in range(2, 6):
        print(f"  {n} IAs -> {calculate_threshold(n):.2f}")

    providers = ["openai", "gemini", "deepseek"]
    topic = "Mejor framework para APIs en Python 2026"

    print(f"\nDebate: '{topic}'")
    print(f"Providers: {', '.join(providers)}")
    print(f"Threshold: {calculate_threshold(len(providers)):.2f}\n")

    result = run_debate(providers, topic)

    for rnd in result.rounds:
        print(f"--- Ronda {rnd.iteration} ---")
        for p, r in rnd.responses.items():
            print(f"  [{p}]: {r[:70]}...")
        print(f"  Similitud: {rnd.similarity:.3f} "
              f"(threshold: {rnd.threshold:.2f})"
              f"{' -> CONSENSO' if rnd.consensus else ''}")
        print()

    print(f"Resultado: {'CONSENSO' if result.consensus_reached else 'SIN CONSENSO'}")
    print(f"Iteraciones: {result.final_iteration}")
    print(f"Similitud final: {result.final_similarity:.3f}")
    print(f"Tiempo: {result.time_ms:.0f}ms")
    print(f"\n{result.synthesis}")

    # ---- Mode 2: Iterative Self-Improvement ----
    print("\n" + "=" * 60)
    print("  MODO 2: AUTO-MEJORA ITERATIVA (PING-PONG)")
    print("=" * 60)

    question = "Rust vs Go para microservicios en 2026?"
    print(f"\nPregunta: {question}")
    print("LLM A (respondedor): deepseek")
    print("LLM B (buscador): gemini + web_search\n")

    imp = run_improvement(question)

    print("--- Historial ---")
    for entry in imp.history:
        actor = entry["actor"]
        if "query" in entry:
            print(f"  [{entry['iteration']}] {actor}: "
                  f"busco '{entry['query']}'")
            print(f"         -> {entry['result']}...")
        else:
            print(f"  [{entry['iteration']}] {actor}: "
                  f"{entry['response']}...")
            if entry["searches_requested"] > 0:
                print(f"         (pidio {entry['searches_requested']} busquedas)")

    print(f"\n--- Resultado ---")
    print(f"Iteraciones: {imp.iterations}")
    print(f"Busquedas: {imp.searches_executed}")
    print(f"Tiempo: {imp.time_ms:.0f}ms")
    print(f"\nRespuesta final:\n{imp.final_response}")


if __name__ == "__main__":
    main()
