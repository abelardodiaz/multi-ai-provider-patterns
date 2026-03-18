"""Pattern 06: Multi-AI Consensus Debate

N providers debaten un tema con threshold de consenso dinamico.
2 IAs=0.80, 3 IAs=0.70, 4 IAs=0.60, 5 IAs=0.50.

Ejecutar:
    python example.py
"""

import re
import time
from dataclasses import dataclass, field


# --- Threshold ---

def calculate_threshold(n_providers: int) -> float:
    """Threshold dinamico: mas participantes, menor threshold."""
    thresholds = {2: 0.80, 3: 0.70, 4: 0.60, 5: 0.50}
    if n_providers in thresholds:
        return thresholds[n_providers]
    return max(0.40, 1.0 - n_providers * 0.10)


# --- Similarity ---

def extract_keywords(text: str) -> set[str]:
    """Extraer keywords significativas de un texto."""
    # Limpiar y tokenizar
    text = text.lower()
    words = re.findall(r'\b[a-z]{3,}\b', text)

    # Filtrar stopwords basicas
    stopwords = {
        "the", "and", "for", "are", "but", "not", "you", "all",
        "can", "had", "her", "was", "one", "our", "out", "que",
        "con", "una", "por", "las", "los", "del", "para", "como",
        "mas", "pero", "esta", "esto", "ese", "eso", "son", "hay",
        "tiene", "tiene", "ser", "sin", "sobre", "entre", "cuando",
        "desde", "cada", "otro", "otra", "otros", "otras", "muy",
    }

    return {w for w in words if w not in stopwords}


def calculate_similarity(responses: list[str]) -> float:
    """Similitud promedio entre pares de respuestas (Jaccard)."""
    if len(responses) < 2:
        return 1.0

    keyword_sets = [extract_keywords(r) for r in responses]
    similarities = []

    for i in range(len(keyword_sets)):
        for j in range(i + 1, len(keyword_sets)):
            intersection = keyword_sets[i] & keyword_sets[j]
            union = keyword_sets[i] | keyword_sets[j]
            if union:
                sim = len(intersection) / len(union)
                similarities.append(sim)
            else:
                similarities.append(0.0)

    return sum(similarities) / len(similarities) if similarities else 0.0


# --- Mock Providers ---

MOCK_DEBATE_RESPONSES = {
    "openai": {
        1: (
            "FastAPI es la mejor opcion para APIs modernas en Python. "
            "Ofrece validacion automatica con Pydantic, async nativo, "
            "documentacion automatica con OpenAPI, y es mas rapido que Flask. "
            "La curva de aprendizaje es suave para desarrolladores con "
            "experiencia en type hints."
        ),
        2: (
            "Coincido con la mayoria de los puntos sobre FastAPI. "
            "Sin embargo, debo reconocer que Django REST Framework "
            "sigue siendo relevante para proyectos grandes con ORM integrado. "
            "FastAPI es ideal para microservicios y APIs dedicadas, "
            "mientras que Django es mejor para monolitos con admin."
        ),
        3: (
            "Hay consenso en que FastAPI es la mejor opcion para APIs "
            "dedicadas y microservicios en Python. Django REST Framework "
            "es preferible para aplicaciones monoliticas con admin. "
            "La eleccion depende del contexto del proyecto."
        ),
    },
    "gemini": {
        1: (
            "Depende del caso de uso. Para APIs RESTful modernas, "
            "FastAPI es excelente por su rendimiento y type safety. "
            "Pero para proyectos enterprise con ORM complejo, "
            "Django REST Framework ofrece un ecosistema mas maduro. "
            "Flask es bueno para prototipos rapidos."
        ),
        2: (
            "Estoy de acuerdo en que FastAPI es superior para APIs "
            "modernas. Flask queda descartado para proyectos serios. "
            "La diferencia clave es: FastAPI para microservicios, "
            "Django REST para aplicaciones full-stack con admin "
            "panel y ORM integrado."
        ),
        3: (
            "Consenso claro: FastAPI para microservicios y APIs "
            "dedicadas, Django REST Framework para monolitos con "
            "admin y ORM. FastAPI tiene ventaja en rendimiento "
            "y developer experience moderna."
        ),
    },
    "deepseek": {
        1: (
            "FastAPI sin duda. Es rapido, moderno, tiene async nativo "
            "y la documentacion se genera sola. Django REST es demasiado "
            "pesado para APIs simples. Flask esta obsoleto para APIs "
            "nuevas. La unica razon para usar Django REST es si ya "
            "tienes un proyecto Django existente."
        ),
        2: (
            "Acepto que fui demasiado categorico. Django REST Framework "
            "tiene ventajas claras para proyectos que necesitan admin "
            "panel, ORM robusto y ecosistema enterprise. FastAPI sigue "
            "siendo mi recomendacion para APIs nuevas y microservicios "
            "donde el rendimiento importa."
        ),
        3: (
            "Conclusion: FastAPI para APIs nuevas, microservicios y "
            "proyectos donde importa el rendimiento. Django REST "
            "Framework para aplicaciones enterprise con admin, ORM "
            "complejo y ecosistema maduro. Ambos son buenas opciones "
            "dependiendo del contexto."
        ),
    },
}


# --- Debate Engine ---

@dataclass
class DebateRound:
    """Una ronda del debate."""
    iteration: int
    responses: dict[str, str]
    similarity: float
    threshold: float
    consensus: bool


@dataclass
class DebateResult:
    """Resultado completo del debate."""
    topic: str
    providers: list[str]
    threshold: float
    consensus_reached: bool
    final_iteration: int
    final_similarity: float
    rounds: list[DebateRound]
    synthesis: str
    total_time_ms: float


class DebateEngine:
    """Motor de debate multi-IA con consenso dinamico."""

    def __init__(self, max_iterations: int = 3):
        self.max_iterations = max_iterations

    def run(self, providers: list[str], topic: str) -> DebateResult:
        """Ejecutar debate completo."""
        start = time.monotonic()
        threshold = calculate_threshold(len(providers))
        rounds: list[DebateRound] = []

        for iteration in range(1, self.max_iterations + 1):
            # Obtener respuestas (mock)
            responses = {}
            for provider in providers:
                provider_responses = MOCK_DEBATE_RESPONSES.get(provider, {})
                responses[provider] = provider_responses.get(
                    iteration,
                    f"[{provider}] Respuesta generica iteracion {iteration}"
                )

            # Calcular similitud
            similarity = calculate_similarity(list(responses.values()))
            consensus = similarity >= threshold

            rnd = DebateRound(
                iteration=iteration,
                responses=responses,
                similarity=similarity,
                threshold=threshold,
                consensus=consensus,
            )
            rounds.append(rnd)

            if consensus:
                break

        # Generar sintesis
        last_responses = rounds[-1].responses
        synthesis = self._synthesize(topic, last_responses,
                                     rounds[-1].consensus)

        elapsed = (time.monotonic() - start) * 1000

        return DebateResult(
            topic=topic,
            providers=providers,
            threshold=threshold,
            consensus_reached=rounds[-1].consensus,
            final_iteration=len(rounds),
            final_similarity=rounds[-1].similarity,
            rounds=rounds,
            synthesis=synthesis,
            total_time_ms=elapsed,
        )

    def _synthesize(self, topic: str, responses: dict[str, str],
                    consensus: bool) -> str:
        """Generar sintesis final del debate."""
        if consensus:
            # Combinar puntos en comun
            all_keywords = set()
            for r in responses.values():
                all_keywords |= extract_keywords(r)

            return (
                f"CONSENSO ALCANZADO sobre '{topic}':\n"
                f"Los {len(responses)} providers coinciden en los puntos clave. "
                f"Temas comunes: {', '.join(sorted(list(all_keywords))[:10])}."
            )
        else:
            # Sintesis sin consenso
            positions = []
            for provider, response in responses.items():
                positions.append(f"- {provider}: {response[:80]}...")

            return (
                f"SIN CONSENSO sobre '{topic}' "
                f"(max iteraciones alcanzado):\n"
                + "\n".join(positions)
            )


# --- Demo ---

def main():
    print("=== Multi-AI Consensus Debate Demo ===\n")

    engine = DebateEngine(max_iterations=3)

    # Mostrar thresholds
    print("Thresholds dinamicos:")
    for n in range(2, 6):
        print(f"  {n} IAs -> threshold = {calculate_threshold(n):.2f}")
    print()

    # Debate con 3 providers
    providers = ["openai", "gemini", "deepseek"]
    topic = "Mejor framework para APIs en Python en 2026"

    print(f"Debate: '{topic}'")
    print(f"Providers: {', '.join(providers)}")
    print(f"Threshold: {calculate_threshold(len(providers)):.2f}\n")

    result = engine.run(providers, topic)

    # Mostrar rondas
    for rnd in result.rounds:
        print(f"--- Ronda {rnd.iteration} ---")
        for provider, response in rnd.responses.items():
            print(f"  [{provider}]: {response[:80]}...")
        print(f"  Similitud: {rnd.similarity:.3f} "
              f"(threshold: {rnd.threshold:.2f}) "
              f"{'-> CONSENSO' if rnd.consensus else ''}")
        print()

    # Resultado
    print("=== Resultado ===")
    print(f"Consenso: {'SI' if result.consensus_reached else 'NO'}")
    print(f"Iteraciones: {result.final_iteration}")
    print(f"Similitud final: {result.final_similarity:.3f}")
    print(f"Tiempo: {result.total_time_ms:.0f}ms")
    print(f"\nSintesis:\n{result.synthesis}")

    # Test: debate con 2 IAs (threshold mas alto)
    print("\n\n=== Debate con 2 IAs ===")
    result2 = engine.run(["openai", "deepseek"],
                         "FastAPI vs Django REST Framework")
    print(f"Threshold: {result2.threshold:.2f}")
    print(f"Consenso: {'SI' if result2.consensus_reached else 'NO'}")
    print(f"Similitud final: {result2.final_similarity:.3f}")
    print(f"Iteraciones: {result2.final_iteration}")

    # Test: similitud
    print("\n\n=== Test de Similitud ===")
    test_pairs = [
        (
            "Python es rapido y moderno para APIs",
            "Python es eficiente y moderno para APIs REST",
        ),
        (
            "FastAPI es la mejor opcion para microservicios",
            "Django REST Framework es mejor para aplicaciones enterprise",
        ),
        (
            "Ambos frameworks son buenos, depende del contexto",
            "La eleccion depende del caso de uso, ambos son validos",
        ),
    ]

    for a, b in test_pairs:
        sim = calculate_similarity([a, b])
        print(f"  '{a[:40]}...' vs '{b[:40]}...'")
        print(f"    Similitud: {sim:.3f}")


if __name__ == "__main__":
    main()
