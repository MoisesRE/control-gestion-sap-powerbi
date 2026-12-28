"""La auditoria minima de `herramientas/auditar.py` y la puerta de `publicar.py`.

Se prueban con ficheros temporales y una lista de terminos inventada: la lista
real es local, git la ignora y estas pruebas no pueden depender de ella.
"""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

import pytest

HERRAMIENTAS = Path(__file__).resolve().parents[3] / "herramientas"

# `auditar.py` y `publicar.py` eran del repositorio anterior. El sitio actual tiene otro
# `auditar.py`, con otra interfaz, y no tiene `publicar.py`: sin el no hay nada que probar.
if not (HERRAMIENTAS / "publicar.py").is_file():
    pytest.skip("la puerta de publicacion anterior ya no existe", allow_module_level=True)


def _cargar(nombre: str):
    sys.path.insert(0, str(HERRAMIENTAS))
    try:
        spec = importlib.util.spec_from_file_location(nombre, HERRAMIENTAS / f"{nombre}.py")
        modulo = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(modulo)
        return modulo
    finally:
        sys.path.remove(str(HERRAMIENTAS))


auditar = _cargar("auditar")
publicar = _cargar("publicar")


def test_encuentra_un_termino_prohibido_con_su_linea(tmp_path, monkeypatch):
    monkeypatch.setattr(auditar, "RAIZ", tmp_path)
    fichero = tmp_path / "pagina.html"
    fichero.write_text("uno\nel centro Zulu Tres factura\n", encoding="utf-8")
    fugas = auditar.buscar_terminos([fichero], ["Zulu Tres", "Otro"])
    assert fugas == ["pagina.html:2: 'Zulu Tres'"]


def test_no_da_falsos_positivos(tmp_path, monkeypatch):
    monkeypatch.setattr(auditar, "RAIZ", tmp_path)
    fichero = tmp_path / "a.md"
    fichero.write_text("nada sensible aqui\n", encoding="utf-8")
    assert auditar.buscar_terminos([fichero], ["Zulu Tres"]) == []


def test_la_lista_ignora_comentarios_y_lineas_vacias(tmp_path):
    lista = tmp_path / "t.txt"
    lista.write_text("# cabecera\n\n  Zulu Tres  \n", encoding="utf-8")
    assert auditar.leer_terminos(lista) == ["Zulu Tres"]


def test_un_binario_desconocido_no_queda_cubierto(tmp_path, monkeypatch):
    monkeypatch.setattr(auditar, "RAIZ", tmp_path)
    (tmp_path / "foto.png").write_bytes(b"\0\1\2")
    (tmp_path / "datos.parquet").write_bytes(b"\0\1\2")
    (tmp_path / "ok.txt").write_text("hola", encoding="utf-8")
    texto, sin_cubrir = auditar.clasificar(
        [tmp_path / "foto.png", tmp_path / "datos.parquet", tmp_path / "ok.txt"]
    )
    assert [p.name for p in texto] == ["ok.txt"]
    assert sin_cubrir == ["datos.parquet"]


def test_una_particion_que_lee_fuera_de_los_esquemas_se_denuncia(tmp_path):
    tablas = tmp_path / "definition" / "tables"
    tablas.mkdir(parents=True)
    (tablas / "X.tmdl").write_text(
        'Origen = Sql.Database(S, B, [Query="select a from dbo.secreto"])\n', encoding="utf-8"
    )
    assert len(auditar.auditar_origenes(tmp_path)) == 1


def test_el_modelo_real_solo_lee_de_los_esquemas_auditados():
    for modelo in auditar.MODELOS:
        assert auditar.auditar_origenes(modelo) == []


@pytest.mark.parametrize(
    "ruta, prohibido",
    [
        ("proyectos/pl-sap-costes/datos/fuente_simulada.xlsx", False),
        ("proyectos/pl-sap-costes/datos/otro.xlsx", True),
        ("Resultado_Financiero.xlsx", True),
        ("proyectos/datos/processed/dim_centro.parquet", True),
        ("herramientas/terminos_prohibidos.txt", True),
        ("proyectos/pl-sap-costes/data/raw/Presupuesto 2025.xlsx", True),
        (".env", True),
        (".env.example", False),
        ("docs/index.html", False),
    ],
)
def test_la_lista_de_prohibidos_de_publicar(ruta, prohibido):
    assert publicar.esta_prohibido(ruta) is prohibido


def test_las_notas_internas_no_entran_en_el_payload():
    rutas = publicar.payload()
    assert not set(rutas) & set(publicar.NO_SE_PUBLICAN)
    assert "docs/index.html" in rutas
