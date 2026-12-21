"""Pruebas de sitio/herramientas/animar.py.

Cubre (especificación §6.1): validaciones, curvas, cálculo de la duración total
con transiciones y un render --borrador de 20 s con imágenes sintéticas.
Sin dependencias nuevas: usa unittest, la biblioteca estándar y ffmpeg.
"""
from __future__ import annotations

import argparse
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

# --- carpeta temporal de trabajo (dentro del workspace, escribible en sandbox) ---
_TEST_TMP = Path.cwd() / "_test_animar_tmp"
_TEST_TMP.mkdir(exist_ok=True)
os.environ["TMPDIR"] = str(_TEST_TMP)
os.environ["TEMP"] = str(_TEST_TMP)
os.environ["TMP"] = str(_TEST_TMP)
tempfile.tempdir = str(_TEST_TMP)  # fuerza gettempdir() aunque ya esté cacheado

# --- importar animar desde ../.. ---
_RUTA_ANIMAR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(_RUTA_ANIMAR))
import animar  # noqa: E402

_SITIO_RAIZ = _RUTA_ANIMAR.parent  # .../sitio
FFMPEG, FFPROBE = animar.hallar_ffmpeg()


def _ejecutar(cmd: list[str], cwd: str | None = None) -> None:
    r = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True,
                       encoding="utf-8", errors="replace")
    if r.returncode != 0:
        raise RuntimeError(f"{cmd[0]} falló: {(r.stderr or r.stdout)[-800:]}")


def _imagen_sintetica(nombre: str, ancho: int = 1920, alto: int = 1080) -> Path:
    """Imagen de prueba con ffmpeg (testsrc2 / drawgrid)."""
    ruta = _TEST_TMP / nombre
    if ruta.exists():
        return ruta
    if "grid" in nombre:
        _ejecutar(["ffmpeg", "-y", "-f", "lavfi", "-i", f"color=c=white:s={ancho}x{alto}",
                   "-vf", "drawgrid=w=64:h=64:t=2:c=black@0.6", "-frames:v", "1", str(ruta)])
    else:
        _ejecutar(["ffmpeg", "-y", "-f", "lavfi", "-i",
                   f"testsrc2=size={ancho}x{alto}:rate=1", "-frames:v", "1", str(ruta)])
    return ruta


def _guion(durs: list[float], fades: float = 0.5, slug: str = "prueba") -> dict:
    """Guion válido con `n` tomas usando las mismas imágenes sintéticas."""
    tomas = []
    for i, d in enumerate(durs):
        tomas.append({
            "id": f"toma-{i}",
            "imagen": f"capturas/img{min(i, 2)}.png",
            "duracion": d,
            "encuadre": "contener",
            "movimiento": {"tipo": "fijo"} if i == 0 else
                {"tipo": "zoom", "desde": {"x": 0.5, "y": 0.5, "escala": 1.0},
                 "hasta": {"x": 0.4, "y": 0.4, "escala": 1.5}, "curva": "suave"},
            "transicion": {"tipo": "fundido", "duracion": fades},
        })
    return {
        "contrato": "animacion-guion/1",
        "slug": slug,
        "lienzo": {"ancho": 1600, "alto": 1000, "fps": 30, "fondo": "#FAFBFC"},
        "salida": {"max_mb": 4, "crf_mp4": 28, "crf_webm": 36},
        "poster": {"toma": 0, "segundo": 0.5},
        "tomas": tomas,
    }


def _carpeta_guion(slug: str) -> Path:
    """Estructura proyectos/<slug>/animacion dentro de la carpeta temporal."""
    d = _TEST_TMP / "proyectos" / slug / "animacion"
    (d / "capturas").mkdir(parents=True, exist_ok=True)
    return d


class TestCurvas(unittest.TestCase):
    def _extremos_y_monotona(self, fn) -> None:
        pts = [fn(i / 100.0) for i in range(101)]
        self.assertAlmostEqual(pts[0], 0.0, places=9)
        self.assertAlmostEqual(pts[-1], 1.0, places=9)
        for a, b in zip(pts, pts[1:]):
            self.assertGreaterEqual(b, a - 1e-9, "la curva debe ser monótona creciente")

    def test_suave(self):
        self._extremos_y_monotona(animar.curva_suave)

    def test_lineal(self):
        self._extremos_y_monotona(animar.curva_lineal)

    def test_salida(self):
        self._extremos_y_monotona(animar.curva_salida)


class TestDuracion(unittest.TestCase):
    def test_cuatro_tomas(self):
        guion = _guion([6, 7, 7, 8], fades=0.6)
        # (6+7+7+8) - 4 fundidos de 0.6 = 28 - 2.4 = 25.6
        self.assertAlmostEqual(animar.duracion_total(guion), 25.6, places=9)

    def test_con_corte(self):
        guion = _guion([6, 7, 7, 8], fades=0.6)
        guion["tomas"][1]["transicion"] = {"tipo": "corte"}  # no resta
        # 28 - 3 fundidos (0.6) - 0 corte = 28 - 1.8 = 26.2
        self.assertAlmostEqual(animar.duracion_total(guion), 26.2, places=9)


class TestValidaciones(unittest.TestCase):
    def setUp(self):
        self.dir = _carpeta_guion("prueba")
        for i in range(3):
            _imagen_sintetica(f"img{i}.png")
            shutil.copy(str(_TEST_TMP / f"img{i}.png"), str(self.dir / "capturas" / f"img{i}.png"))

    def test_duracion_fuera_de_rango(self):
        guion = _guion([4, 4, 4, 4])  # 16 - 4*0.5 = 14 s (< 20)
        errores = animar.validar(guion, self.dir)
        self.assertTrue(any("duración total" in e for e in errores), errores)

    def test_imagen_inexistente(self):
        guion = _guion([6, 7, 7, 8])
        guion["tomas"][0]["imagen"] = "capturas/no_existe.png"
        errores = animar.validar_imagenes(guion, self.dir, FFPROBE)
        self.assertTrue(any("no existe" in e for e in errores), errores)

    def test_vista_fuera_de_la_imagen(self):
        guion = _guion([6, 7, 7, 8])
        # y=0.1 con escala 2.0 deja la vista fuera (rango válido [0.25, 0.75])
        guion["tomas"][1]["movimiento"]["hasta"] = {"x": 0.5, "y": 0.1, "escala": 2.0}
        errores = animar.validar(guion, self.dir)
        self.assertTrue(any("sale de la imagen" in e for e in errores), errores)

    def test_rotulo_fuera_de_tiempo(self):
        guion = _guion([6, 7, 7, 8])
        guion["tomas"][0]["rotulo"] = {"texto": "hola", "aparece": 5.0, "desaparece": 6.0}
        errores = animar.validar(guion, self.dir)
        self.assertTrue(any("1,5 s" in e for e in errores), errores)

    def test_texto_con_salto_de_linea(self):
        guion = _guion([6, 7, 7, 8])
        guion["tomas"][0]["rotulo"] = {"texto": "dos\nlineas", "aparece": 0.5, "desaparece": 5.0}
        errores = animar.validar(guion, self.dir)
        self.assertTrue(any("salto" in e for e in errores), errores)


class TestRenderBorrador(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.dir = _carpeta_guion("prueba-render")
        for i in range(3):
            _imagen_sintetica(f"img{i}.png")
            shutil.copy(str(_TEST_TMP / f"img{i}.png"), str(cls.dir / "capturas" / f"img{i}.png"))
        cls.salida = _TEST_TMP / "salida_borrador"
        cls.salida.mkdir(exist_ok=True)

    def test_borrador_20s(self):
        # 4 tomas de 5.4 s con fundidos de 0.4: 21.6 - 4*0.4 = 20.0 s (cuadros exactos a 15 fps)
        guion = _guion([5.4, 5.4, 5.4, 5.4], fades=0.4, slug="prueba-render")
        args = argparse.Namespace(borrador=True, solo_poster=False, salida=str(self.salida),
                                  conservar=False)
        resultado = animar.render(guion, self.dir, args, _SITIO_RAIZ)
        ruta = Path(resultado["archivos"][0])
        self.assertTrue(ruta.is_file(), ruta)
        info = animar.info_video(str(ruta), FFPROBE)
        self.assertAlmostEqual(info["duracion"], 20.0, delta=0.4)
        self.assertEqual((info["ancho"], info["alto"]), (800, 500))


def tearDownModule():
    shutil.rmtree(_TEST_TMP, ignore_errors=True)


if __name__ == "__main__":
    unittest.main(verbosity=2)
