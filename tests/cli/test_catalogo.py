from pathlib import Path

from typer.testing import CliRunner

from cli.main import app
from container import Configuracion
from core.models.documento_catalogo import DocumentoCatalogo
from core.use_cases.ingestar_documento import DocumentoDuplicadoError


class Store:
    def __init__(self):
        self.documento = DocumentoCatalogo(7, "clase.pdf", "Curso", 2, (1, 3))
        self.eliminados = []

    def listar_documentos(self, curso=None):
        return [self.documento] if curso in (None, "Curso") else []

    def obtener_documento(self, documento_id):
        return self.documento if documento_id == 7 else None

    def eliminar_documento(self, documento_id):
        self.eliminados.append(documento_id)
        return True

    def listar_cursos(self):
        return ["Curso"]


def test_catalogo_filtra_y_muestra_cobertura(monkeypatch):
    store = Store()
    monkeypatch.setattr("cli.main.construir_vector_store_desde_configuracion", lambda: store)
    runner = CliRunner()
    listado = runner.invoke(app, ["documents", "--curso", "Curso"])
    assert listado.exit_code == 0 and "clase.pdf" in listado.output
    assert "No se encontraron" in runner.invoke(app, ["documents", "--curso", "Otro"]).output
    detalle = runner.invoke(app, ["inspect", "7"])
    assert detalle.exit_code == 0 and "1, 3" in detalle.output
    assert runner.invoke(app, ["inspect", "8"]).exit_code == 1


def test_delete_exige_confirmacion(monkeypatch):
    store = Store()
    monkeypatch.setattr("cli.main.construir_vector_store_desde_configuracion", lambda: store)
    runner = CliRunner()
    assert runner.invoke(app, ["delete", "7"], input="n\n").exit_code == 0
    assert store.eliminados == []
    assert runner.invoke(app, ["delete", "7"], input="y\n").exit_code == 0
    assert store.eliminados == [7]


def test_ingest_dir_continua_ante_duplicados_y_errores(monkeypatch, tmp_path: Path):
    for nombre in ("a.pdf", "b.PDF", "c.pdf", "otro.txt"):
        (tmp_path / nombre).touch()

    class Ingesta:
        def ejecutar(self, ruta, curso):
            nombre = Path(ruta).name
            if nombre == "b.PDF":
                raise DocumentoDuplicadoError()
            if nombre == "c.pdf":
                raise RuntimeError("secreto")

            class Resultado:
                paginas_omitidas = [4]

            return Resultado()

    monkeypatch.setattr("cli.main._crear_ingestar", Ingesta)
    resultado = CliRunner().invoke(app, ["ingest-dir", str(tmp_path), "--curso", "Curso"])
    assert resultado.exit_code == 2
    assert "1 ingestados, 1 duplicados, 1 errores" in resultado.output
    assert "Páginas omitidas: 4" in resultado.output
    assert "secreto" not in resultado.output


def test_doctor_no_llama_a_gemini(monkeypatch):
    monkeypatch.setattr(
        "cli.main.cargar_configuracion", lambda: Configuracion(database_url="x", gemini_api_key="x")
    )
    monkeypatch.setattr("cli.main.construir_vector_store_desde_configuracion", Store)
    resultado = CliRunner().invoke(app, ["doctor"])
    assert resultado.exit_code == 0
    assert "Supabase: conexión y consulta correctas" in resultado.output
    assert "no comprobadas" in resultado.output
