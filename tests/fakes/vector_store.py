from dataclasses import replace

from core.models import Documento, Fragmento, ResultadoBusqueda
from core.models.documento_catalogo import DocumentoCatalogo
from core.use_cases.ingestar_documento import DocumentoDuplicadoError


class InMemoryVectorStore:
    """``VectorStore`` en memoria con similitud coseno para tests."""

    def __init__(self) -> None:
        self._documentos: list[Documento] = []
        self._fragmentos: list[tuple[Documento, Fragmento, list[float]]] = []
        self._siguiente_id = 1

    def existe_hash(self, hash_sha256: str) -> bool:
        return any(documento.hash_sha256 == hash_sha256 for documento in self._documentos)

    def listar_cursos(self) -> list[str]:
        return sorted({documento.curso for documento, _, _ in self._fragmentos})

    def listar_documentos(self, curso: str | None = None) -> list[DocumentoCatalogo]:
        documentos = []
        for documento in self._documentos:
            if curso is not None and documento.curso != curso:
                continue
            fragmentos = [f for d, f, _ in self._fragmentos if d.id == documento.id]
            assert documento.id is not None
            documentos.append(
                DocumentoCatalogo(
                    documento.id,
                    documento.nombre,
                    documento.curso,
                    len(fragmentos),
                    tuple(sorted({f.pagina for f in fragmentos})),
                )
            )
        return sorted(documentos, key=lambda d: (d.curso, d.nombre, d.id))

    def obtener_documento(self, documento_id: int) -> DocumentoCatalogo | None:
        return next((d for d in self.listar_documentos() if d.id == documento_id), None)

    def obtener_fragmentos_documento(
        self, documento_id: int, paginas: list[int]
    ) -> list[Fragmento]:
        return sorted(
            (
                replace(f, documento_id=documento_id)
                for d, f, _ in self._fragmentos
                if d.id == documento_id and f.pagina in paginas
            ),
            key=lambda f: (f.pagina, f.chunk_index),
        )

    def eliminar_documento(self, documento_id: int) -> bool:
        if not any(d.id == documento_id for d in self._documentos):
            return False
        self._documentos = [d for d in self._documentos if d.id != documento_id]
        self._fragmentos = [(d, f, e) for d, f, e in self._fragmentos if d.id != documento_id]
        return True

    def guardar_documento_con_fragmentos(
        self,
        documento: Documento,
        fragmentos: list[Fragmento],
        embeddings: list[list[float]],
    ) -> None:
        if len(fragmentos) != len(embeddings):
            raise ValueError("fragmentos y embeddings deben tener la misma longitud")
        if self.existe_hash(documento.hash_sha256):
            raise DocumentoDuplicadoError("El documento ya fue ingestado.")

        documento = replace(documento, id=self._siguiente_id)
        self._siguiente_id += 1
        self._documentos.append(documento)
        for fragmento, embedding in zip(fragmentos, embeddings, strict=True):
            self._fragmentos.append((documento, fragmento, list(embedding)))

    def buscar(
        self,
        embedding: list[float],
        k: int = 4,
        curso: str | None = None,
        documento_id: int | None = None,
    ) -> list[ResultadoBusqueda]:
        candidatos: list[ResultadoBusqueda] = []
        for documento, fragmento, vector in self._fragmentos:
            if curso is not None and documento.curso != curso:
                continue
            if documento_id is not None and documento.id != documento_id:
                continue
            candidatos.append(
                ResultadoBusqueda(
                    texto=fragmento.texto,
                    documento=documento.nombre,
                    curso=documento.curso,
                    pagina=fragmento.pagina,
                    score=_similitud_coseno(embedding, vector),
                )
            )

        candidatos.sort(key=lambda resultado: resultado.score, reverse=True)
        return candidatos[:k]


def _similitud_coseno(a: list[float], b: list[float]) -> float:
    norma_a = sum(valor * valor for valor in a) ** 0.5
    norma_b = sum(valor * valor for valor in b) ** 0.5
    if norma_a == 0.0 or norma_b == 0.0:
        return 0.0
    producto = sum(x * y for x, y in zip(a, b, strict=True))
    return producto / (norma_a * norma_b)
