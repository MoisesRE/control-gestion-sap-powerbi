#!/usr/bin/env python3
"""Puerta de publicación del sitio (PLAN §6). Corre antes de cada commit o push.

    python herramientas/auditar.py

Falla (sale con 1) si:
  1. revisar_terminos.py encuentra un término de la lista privada en docs/ o en el resto
     de lo que se va a publicar (los archivos de sitio/ que git no ignora).
  2. Dentro de sitio/ (fuera de _releases/, que git ignora) hay un archivo de más de 50 MB,
     un .pbix o .abf, un .env, algo que empiece por _privado, una carpeta _original, un
     PLAN_TRABAJO_*, o un archivo vetado por nombre (VETADOS: p. ej. el
     verificar_confidencialidad.py de resultados comerciales, que lleva un término real).
  3. Un JSON no parsea.
  4. Un enlace interno de docs/ está roto: href, src, poster, srcset y data-* de las
     páginas, url() de las hojas de estilo, rutas de assets/proyectos.json, cv.json y de la
     vista de cada tablero, anclas #id y enlaces absolutos al propio sitio publicado.
  5. El CV publicado (docs/cv/*.pdf) contiene la palabra «DNI» (D9). Se lee con pypdf; si
     no está instalado, solo avisa.
  6. Un bloque compartido (menú, tarjetas, descargas, migas…) no coincide con lo que
     escribe generar_bloques.py a partir de assets/proyectos.json.
  7. Un CSS o JS cambió respecto de lo publicado (origin/main) y una página lo sigue pidiendo
     con la misma versión (?v=): quien ya visitó la web vería el archivo viejo.

Sale con 2 si falta la lista privada de términos (sin lista no hay revisión). Nunca
muestra términos de la lista: eso lo hace revisar_terminos.py, que solo da ruta y columna.
"""
from __future__ import annotations

import html
import importlib.util
import json
import os
import re
import subprocess
import sys
import tempfile
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import unquote, urlsplit

SITIO = Path(__file__).resolve().parent.parent
DOCS = SITIO / "docs"
HERRAMIENTAS = SITIO / "herramientas"

URL_SITIO = "https://moisesre.github.io/control-gestion-sap-powerbi/"
URL_REPO = "https://github.com/MoisesRE/control-gestion-sap-powerbi/"
LIMITE_BYTES = 50 * 1024 * 1024
OMITIDAS = {".git", "_releases", "__pycache__", "node_modules", ".venv", "venv"}
# Archivos que nunca se publican aunque los traiga una copia del proyecto.
VETADOS = {
    "verificar_confidencialidad.py": "script de confidencialidad de resultados comerciales: lleva un término real",
}
EXTENSIONES_VETADAS = {".pbix", ".abf"}
ATRIBUTOS_RUTA = {"href", "src", "poster", "data-poster", "data-video-mp4", "data-video-webm",
                  "data-tablero", "data-src", "data-modelo", "data-echarts"}
ESQUEMAS_EXTERNOS = ("http:", "https:", "mailto:", "tel:", "data:", "javascript:", "blob:", "//")


def rel(p: Path) -> str:
    try:
        return p.resolve().relative_to(SITIO).as_posix()
    except ValueError:
        return p.as_posix()


# ------------------------------------------------------------ conjunto publicable
def publicables() -> tuple[list[str], str]:
    """Rutas (relativas a sitio/) que git subiría: versionadas + nuevas no ignoradas."""
    try:
        r = subprocess.run(["git", "-C", str(SITIO), "ls-files", "-co", "--exclude-standard", "-z"],
                           capture_output=True, check=True)
        rutas = [x for x in r.stdout.decode("utf-8", "replace").split("\0") if x]
        rutas = [x for x in rutas if (SITIO / x).is_file()]
        return sorted(rutas), "git ls-files (respeta .gitignore)"
    except (OSError, subprocess.CalledProcessError):
        rutas = []
        for d, ds, fs in os.walk(SITIO):
            ds[:] = [x for x in ds if x not in OMITIDAS]
            rutas += [(Path(d) / f).relative_to(SITIO).as_posix() for f in fs]
        return sorted(rutas), "recorrido de sitio/ sin _releases/ (git no disponible)"


# ------------------------------------------------------------ 1. términos
def revisar_terminos(rutas_publicables: list[str]) -> tuple[bool, bool, list[str]]:
    """Devuelve (ok, falta_lista, notas)."""
    script = HERRAMIENTAS / "revisar_terminos.py"
    notas = []
    ok, falta = True, False
    resto = [r for r in rutas_publicables if not r.startswith("docs/")]
    with tempfile.NamedTemporaryFile("w", encoding="utf-8", suffix=".txt", delete=False) as f:
        f.write("\n".join(resto))
        lista = f.name
    try:
        pasadas = [("docs/", [str(DOCS)]), (f"resto de lo publicable ({len(resto)} archivos)", ["--archivos-de", lista])]
        for nombre, args in pasadas:
            if nombre.startswith("resto") and not resto:
                continue
            print(f"\n--- revisar_terminos.py sobre {nombre}")
            sys.stdout.flush()
            r = subprocess.run([sys.executable, "-I", str(script)] + args)
            if r.returncode == 2:
                falta = True
                ok = False
            elif r.returncode != 0:
                ok = False
                notas.append(f"términos prohibidos en {nombre}")
    finally:
        os.unlink(lista)
    return ok, falta, notas


# ------------------------------------------------------------ 2. archivos vetados
def archivos_vetados() -> list[str]:
    fallos = []
    for d, ds, fs in os.walk(SITIO):
        base = Path(d)
        for x in list(ds):
            if x in OMITIDAS:
                ds.remove(x)
            elif x.lower().startswith("_privado") or x == "_original":
                fallos.append(f"{rel(base / x)}/: carpeta que nunca se publica")
                ds.remove(x)
        for f in fs:
            p = base / f
            n = f.lower()
            if n.startswith("_privado"):
                fallos.append(f"{rel(p)}: archivo _privado*")
            if p.suffix.lower() in EXTENSIONES_VETADAS:
                fallos.append(f"{rel(p)}: {p.suffix.lower()} dentro de sitio/ (los .pbix demo van a _releases/)")
            if n == ".env" or n.startswith(".env."):
                fallos.append(f"{rel(p)}: archivo .env")
            if f.startswith("PLAN_TRABAJO_"):
                fallos.append(f"{rel(p)}: PLAN_TRABAJO_* no se publica")
            if f in VETADOS:
                fallos.append(f"{rel(p)}: {VETADOS[f]}")
            try:
                tam = p.stat().st_size
            except OSError:
                continue
            if tam > LIMITE_BYTES:
                fallos.append(f"{rel(p)}: pesa {tam / 1048576:.1f} MB (máximo 50 MB; súbelo a Releases)")
    return fallos


# ------------------------------------------------------------ 3. JSON
def json_rotos(rutas_publicables: list[str]) -> tuple[list[str], int]:
    candidatos = {SITIO / r for r in rutas_publicables if r.lower().endswith(".json")}
    candidatos |= set(DOCS.rglob("*.json"))
    fallos = []
    for p in sorted(candidatos):
        try:
            json.loads(p.read_text(encoding="utf-8"))
        except UnicodeDecodeError as e:
            fallos.append(f"{rel(p)}: no es UTF-8 ({e.reason})")
        except json.JSONDecodeError as e:
            fallos.append(f"{rel(p)}:{e.lineno}:{e.colno}: JSON inválido ({e.msg})")
    return fallos, len(candidatos)


# ------------------------------------------------------------ 4. enlaces
class Enlaces(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.rutas: list[tuple[int, str, str]] = []  # (línea, atributo, valor)
        self.ids: set[str] = set()

    def handle_starttag(self, tag, attrs):
        linea = self.getpos()[0]
        a = dict(attrs)
        for k, v in attrs:
            if v is None:
                continue
            if k in ("id", "name") and (k == "id" or tag == "a"):
                self.ids.add(v)
            if k in ATRIBUTOS_RUTA:
                self.rutas.append((linea, k, v))
            elif k == "srcset" or k == "imagesrcset":
                for parte in v.split(","):
                    url = parte.strip().split(" ")[0]
                    if url:
                        self.rutas.append((linea, k, url))
            elif k == "data-controles" and v.startswith("#"):
                self.rutas.append((linea, k, v))
        # Enlaces absolutos al propio sitio en <meta content> (og:image, og:url)
        if tag == "meta" and (a.get("content") or "").startswith(URL_SITIO):
            self.rutas.append((linea, "content", a["content"]))


def _sin_comentarios(texto: str) -> str:
    # Se reemplazan por saltos de línea equivalentes para conservar los números de línea
    return re.sub(r"<!--.*?-->", lambda m: "\n" * m.group(0).count("\n"), texto, flags=re.S)


_cache_ids: dict[Path, set[str]] = {}


def ids_de(p: Path) -> set[str]:
    if p not in _cache_ids:
        e = Enlaces()
        e.feed(_sin_comentarios(p.read_text(encoding="utf-8", errors="replace")))
        _cache_ids[p] = e.ids
    return _cache_ids[p]


def resolver(origen: Path, valor: str, base: Path | None = None) -> tuple[Path | None, str, str]:
    """(destino o None si es externo, fragmento, motivo si no es comprobable)."""
    v = html.unescape(valor.strip())
    if not v:
        return None, "", "vacío"
    if v.startswith(URL_SITIO):
        v = "/" + v[len(URL_SITIO):]
        raiz = True
    elif v.startswith(URL_REPO):
        m = re.match(re.escape(URL_REPO) + r"(?:tree|blob)/main/(.*)", v)
        if not m:
            return None, "", "externo"
        return SITIO / unquote(m.group(1)).rstrip("/"), "", "repo"
    elif v.lower().startswith(ESQUEMAS_EXTERNOS):
        return None, "", "externo"
    else:
        raiz = v.startswith("/")
    partes = urlsplit(v)
    ruta = unquote(partes.path)
    if raiz:
        destino = DOCS / ruta.lstrip("/")
    elif not ruta:
        destino = origen
    else:
        destino = (base or origen.parent) / ruta
    if ruta.endswith("/") or (destino.is_dir() and destino != origen):
        destino = destino / "index.html"
    return destino, partes.fragment, ""


def comprobar(origen: Path, donde: str, valor: str, fallos: list[str], base: Path | None = None) -> bool:
    destino, frag, motivo = resolver(origen, valor, base)
    if destino is None:
        # Un data-* vacío es «sin animación» o similar; un href o src vacío es un error
        if motivo == "vacío" and ("[href]" in donde or "[src]" in donde):
            fallos.append(f"{donde}: enlace vacío")
        return False
    destino = destino.resolve()
    # GitHub Pages sirve docs/; los enlaces al código del repo (github.com/…/tree/main/…) van a sitio/
    raiz = SITIO if motivo == "repo" else DOCS
    if not str(destino).startswith(str(raiz.resolve())):
        fallos.append(f"{donde}: «{valor}» apunta fuera de {raiz.name}/ (no se publica en esa ruta)")
        return True
    if not destino.exists():
        fallos.append(f"{donde}: «{valor}» no existe ({rel(destino)})")
        return True
    if frag and destino.suffix.lower() in (".html", ".htm") and frag not in ids_de(destino):
        fallos.append(f"{donde}: «{valor}»: no hay ningún id=\"{frag}\" en {rel(destino)}")
    return True


def enlaces_rotos() -> tuple[list[str], int]:
    fallos: list[str] = []
    n = 0
    for p in sorted(DOCS.rglob("*.htm*")):
        e = Enlaces()
        e.feed(_sin_comentarios(p.read_text(encoding="utf-8", errors="replace")))
        _cache_ids[p] = e.ids
        for linea, atributo, valor in e.rutas:
            n += comprobar(p, f"{rel(p)}:{linea} [{atributo}]", valor, fallos)
    for p in sorted(DOCS.rglob("*.css")):
        for i, linea in enumerate(p.read_text(encoding="utf-8", errors="replace").splitlines(), 1):
            for m in re.finditer(r"url\(\s*['\"]?([^'\")]+)['\"]?\s*\)", linea):
                n += comprobar(p, f"{rel(p)}:{i} [url()]", m.group(1), fallos)
    # Rutas dentro de los JSON que pintan las páginas
    proyectos = DOCS / "assets" / "proyectos.json"
    try:
        datos = json.loads(proyectos.read_text(encoding="utf-8"))
        for i, pr in enumerate(datos.get("proyectos", [])):
            for k, v in (pr.get("media") or {}).items():
                if isinstance(v, str) and v:
                    n += comprobar(proyectos, f"{rel(proyectos)} proyectos[{i}].media.{k}", v, fallos, base=DOCS)
            slug = pr.get("slug")
            if slug and pr.get("estado") == "publicado" and not (DOCS / "proyectos" / slug / "index.html").is_file():
                fallos.append(f"{rel(proyectos)} proyectos[{i}]: «{slug}» está publicado pero no existe docs/proyectos/{slug}/index.html")
    except (OSError, ValueError, AttributeError):
        pass  # el JSON roto ya lo informa la regla 3
    cv = DOCS / "assets" / "cv.json"
    try:
        archivo = json.loads(cv.read_text(encoding="utf-8")).get("archivo")
        if archivo:
            n += comprobar(cv, f"{rel(cv)} archivo", archivo, fallos, base=DOCS)
    except (OSError, ValueError, AttributeError):
        pass
    for vista in sorted((DOCS / "proyectos").glob("*/tablero.json")):
        try:
            modelo = json.loads(vista.read_text(encoding="utf-8")).get("modelo")
            if modelo:
                n += comprobar(vista, f"{rel(vista)} modelo", modelo, fallos)
        except (OSError, ValueError, AttributeError):
            pass
    return fallos, n


# ------------------------------------------------------------ 5. CV
def revisar_cv() -> tuple[list[str], list[str]]:
    fallos, avisos = [], []
    pdfs = sorted((DOCS / "cv").glob("*.pdf")) if (DOCS / "cv").is_dir() else []
    if not pdfs:
        return fallos, avisos
    try:
        from pypdf import PdfReader
    except ImportError:
        return fallos, ["pypdf no está instalado: no pude comprobar que el CV no diga «DNI»"]
    for p in pdfs:
        try:
            lector = PdfReader(str(p))
            for i, pagina in enumerate(lector.pages, 1):
                if re.search(r"\bDNI\b", pagina.extract_text() or "", re.IGNORECASE):
                    fallos.append(f"{rel(p)}: la página {i} contiene «DNI» (¿certificado escaneado?)")
        except Exception as e:  # noqa: BLE001 - un PDF ilegible se informa, no se ignora
            fallos.append(f"{rel(p)}: no pude leer el PDF ({e})")
    return fallos, avisos


# ------------------------------------------------------------ 6. bloques generados
def revisar_bloques() -> list[str]:
    ruta = Path(__file__).resolve().parent / "generar_bloques.py"
    # Con -I la carpeta del script no está en sys.path: se carga por ruta
    spec = importlib.util.spec_from_file_location("generar_bloques", ruta)
    modulo = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = modulo
    try:
        spec.loader.exec_module(modulo)
        return modulo.revisar()
    except Exception as e:  # noqa: BLE001 - si no se puede revisar, se informa y bloquea
        return [f"generar_bloques.py no pudo revisar las páginas: {e}"]


# ------------------------------------------------------------ 7. versión de CSS y JS
PUBLICADO = "origin/main"


def _git(*args: str) -> str | None:
    try:
        r = subprocess.run(["git", "--no-optional-locks", "-C", str(SITIO), *args], capture_output=True, check=True)
        return r.stdout.decode("utf-8", "replace")
    except (OSError, subprocess.CalledProcessError):
        return None


def _versiones(pagina: Path, texto: str) -> dict[Path, str]:
    """{CSS o JS que pide la página: su parámetro de versión, vacío si no lleva}."""
    e = Enlaces()
    e.feed(_sin_comentarios(texto))
    pedidos = {}
    for _, atributo, valor in e.rutas:
        if atributo in ("href", "src") and urlsplit(valor).path.lower().endswith((".css", ".js")):
            destino, _, _ = resolver(pagina, valor)
            if destino is not None:
                pedidos[destino.resolve()] = urlsplit(valor).query
    return pedidos


def versiones_viejas() -> tuple[list[str], list[str]]:
    fallos: list[str] = []
    # Solo los que ya estaban publicados: un archivo nuevo no está en la caché de nadie
    lista = _git("diff", "--name-only", "--diff-filter=M", "-z", PUBLICADO, "--", "docs/assets/")
    if lista is None:
        return fallos, [f"no pude comparar con {PUBLICADO}: no revisé la versión de los CSS y JS"]
    cambiados = {(SITIO / x).resolve(): x for x in lista.split("\0") if x.lower().endswith((".css", ".js"))}
    if not cambiados:
        return fallos, []
    for p in sorted(DOCS.rglob("*.htm*")):
        publicada = _git("show", f"{PUBLICADO}:{rel(p)}")
        if publicada is None:
            continue   # página nueva o que no se publica
        antes = _versiones(p, publicada)
        for destino, version in _versiones(p, p.read_text(encoding="utf-8", errors="replace")).items():
            if destino in cambiados and antes.get(destino) == version:
                fallos.append(f"{rel(p)}: {cambiados[destino]} cambió, pero la página lo pide con la misma versión "
                              f"({'?' + version if version else 'sin ?v='}); súbela")
    return fallos, []


# ------------------------------------------------------------ principal
def main() -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    print(f"Auditoría de publicación de {SITIO}")
    rutas, metodo = publicables()
    print(f"Lo publicable: {len(rutas)} archivos, según {metodo}.")

    resultados: list[tuple[str, list[str]]] = []
    ok_terminos, falta_lista, notas = revisar_terminos(rutas)
    resultados.append(("1. Términos de la lista privada", notas if not falta_lista else ["falta la lista privada de términos"]))

    resultados.append(("2. Archivos que no se publican (> 50 MB, .pbix, .env, _privado*, vetados)", archivos_vetados()))
    fallos_json, n_json = json_rotos(rutas)
    resultados.append((f"3. JSON ({n_json} archivos)", fallos_json))
    fallos_enl, n_enl = enlaces_rotos()
    resultados.append((f"4. Enlaces internos de docs/ ({n_enl} comprobados)", fallos_enl))
    fallos_cv, avisos_cv = revisar_cv()
    resultados.append(("5. CV publicado sin «DNI»", fallos_cv))
    resultados.append(("6. Bloques compartidos al día (generar_bloques.py)", revisar_bloques()))
    fallos_ver, avisos_ver = versiones_viejas()
    resultados.append(("7. CSS y JS cambiados, con versión nueva en las páginas", fallos_ver))

    print("\n=== Resumen")
    total = 0
    for nombre, fallos in resultados:
        print(f"  {'FALLA' if fallos else 'OK   '} {nombre}")
        for f in fallos[:50]:
            print(f"         - {f}")
        if len(fallos) > 50:
            print(f"         … y {len(fallos) - 50} más")
        total += len(fallos)
    for a in avisos_cv + avisos_ver:
        print(f"  AVISO {a}")
    if falta_lista:
        print("\n✗ Sin la lista privada de términos no hay auditoría (código 2).")
        return 2
    if total or not ok_terminos:
        print(f"\n✗ La publicación queda bloqueada: {total} problema(s).")
        return 1
    print("\n✓ Auditoría en verde: se puede publicar.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
