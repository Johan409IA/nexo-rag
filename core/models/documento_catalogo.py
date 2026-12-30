from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class DocumentoCatalogo:
    """Metadatos y cobertura disponible de un documento ingestado."""

    id: int
    nombre: str
    curso: str
    fragmentos: int
    paginas: tuple[int, ...]
