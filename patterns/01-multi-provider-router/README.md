# Pattern 01: Multi-Provider Router

## Problema

Tu aplicacion necesita consumir multiples providers de IA (OpenAI, Gemini, DeepSeek, Groq, etc.) pero no quieres acoplar la logica de negocio a un provider especifico. Cambiar de provider requiere tocar codigo en multiples lugares.

## Solucion

Un router centralizado con un registry de providers. Cada provider se registra con su configuracion (URL, modelos, defaults). Las consultas usan formato `provider:modelo` y el router resuelve todo:

1. Parsea el formato `provider:modelo` (o usa defaults)
2. Busca el provider en el registry
3. Delega la llamada al adaptador correcto
4. Normaliza la respuesta (ver Pattern 03)

## Diagrama

```
  Input: "gemini:gemini-3.1-pro-preview"
                    |
                    v
           +--------+--------+
           |  Provider Router |
           |  (registry +     |
           |   format parser) |
           +--------+--------+
                    |
        +-----------+-----------+
        |           |           |
   +----+----+ +----+----+ +---+-----+
   | OpenAI  | | Gemini  | | DeepSeek|
   | Adapter | | Adapter | | Adapter |
   +---------+ +---------+ +---------+
        |           |           |
   +----+----+ +----+----+ +---+-----+
   | gpt-5.3 | | 3.1-pro | | ds-chat |
   | gpt-5.4 | | 3-flash | | reasoner|
   | gpt-4.1 | | 2.5-pro | |         |
   +---------+ +---------+ +---------+
```

## Codigo clave

```python
@dataclass
class ProviderConfig:
    name: str
    default_model: str
    models: list[str]
    base_url: str = ""
    context_window: int = 128_000

class ProviderRouter:
    def __init__(self):
        self._providers: dict[str, ProviderConfig] = {}

    def register(self, config: ProviderConfig):
        self._providers[config.name] = config

    def resolve(self, spec: str) -> tuple[str, str]:
        """Parsea 'provider:modelo' -> (provider, modelo)."""
        if ":" in spec:
            provider, model = spec.split(":", 1)
        else:
            provider, model = spec, None

        config = self._providers.get(provider)
        if not config:
            raise ValueError(f"Provider no registrado: {provider}")

        model = model or config.default_model
        if model not in config.models:
            raise ValueError(f"Modelo {model} no disponible en {provider}")

        return provider, model

    def route(self, spec: str, prompt: str) -> NormalizedResponse:
        provider, model = self.resolve(spec)
        adapter = self._get_adapter(provider)
        raw = adapter.call(model, prompt)
        return self.normalizer.normalize(provider, raw, ...)
```

## Cuando usarlo

- Gateway que soporta multiples providers
- App donde el usuario elige provider/modelo
- Necesitas cambiar providers sin tocar logica de negocio
- Quieres un punto central para agregar nuevos providers

## Cuando NO usarlo

- Solo usas un provider y no planeas cambiar
- La API de cada provider tiene features tan distintas que no se pueden abstraer

## Variaciones

1. **Weighted routing**: Distribuir carga entre providers por peso (`openai: 60%, gemini: 40%`)
2. **Cost-aware routing**: Elegir provider mas barato que cumpla requisitos minimos
3. **Alias registry**: Mapear nombres cortos (`fast` -> `groq:llama-3.3-70b`)
4. **Hot reload**: Cargar providers desde config file sin reiniciar

## Conceptos relacionados

- [Response Normalization](../03-response-normalization/) - Formato uniforme de salida
- [Context Window Routing](../04-context-window-routing/) - Routing automatico por tamano
- [Circuit Breaker](../02-circuit-breaker-auto-degradation/) - Proteccion contra fallos
