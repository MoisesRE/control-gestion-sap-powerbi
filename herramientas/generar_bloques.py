"""Escribe en las páginas los bloques que se repiten, a partir de docs/assets/proyectos.json.

GitHub Pages sirve HTML tal cual, sin plantillas. Para no copiar a mano el menú, las tarjetas o
las descargas en seis páginas, cada bloque va entre dos marcas y este script rellena lo de dentro:

    <!-- bloque:cabecera -->  …lo que escribe el script…  <!-- /bloque:cabecera -->

Bloques comunes:       iconos, cabecera, pie
Solo en el hub:        filtros, tarjetas
Solo en cada caso:     migas, subnav, recursos, entre-casos, contacto

El resto de cada página se escribe a mano. No edites dentro de las marcas: se reemplaza. Si la página
tiene cambios que no están en Git, antes se guarda una copia aparte (respaldo.py).

Uso:  python herramientas/generar_bloques.py               escribe los bloques
      python herramientas/generar_bloques.py --comprobar   solo avisa si algo quedó desactualizado
"""
from __future__ import annotations

import argparse
import html
import json
import re
import sys
import unicodedata
from pathlib import Path

SITIO = Path(__file__).resolve().parents[1]
DOCS = SITIO / "docs"
REGISTRO = DOCS / "assets" / "proyectos.json"
URL_SITIO = "https://moisesre.github.io/control-gestion-sap-powerbi/"
URL_REPO = "https://github.com/MoisesRE/control-gestion-sap-powerbi/"
WHATSAPP = ("https://wa.me/51955833558?text=Hola%20Mois%C3%A9s%2C%20vi%20tu%20portafolio%20y%20me%20"
            "gustar%C3%ADa%20conversar%20contigo.")
LINKEDIN = "https://www.linkedin.com/in/moises-retuerto-b5882747/"
CV = "cv/CV_Moises_Retuerto.pdf"

COMUNES = ["iconos", "cabecera", "pie"]
DEL_HUB = ["filtros", "tarjetas"]
DEL_CASO = ["migas", "subnav", "recursos", "entre-casos", "contacto"]

e = html.escape

# ------------------------------------------------------------ iconos (trazo 1,6 en 24 × 24)
ICONOS = {
    "flecha": '<path d="M6 9.5l6 6 6-6"/>',
    "arriba": '<path d="M12 19.2V5.4M6 11l6-6 6 6"/>',
    "anterior": '<path d="M19.2 12H5.4M11 6l-6 6 6 6"/>',
    "siguiente": '<path d="M4.8 12h13.8M13 6l6 6-6 6"/>',
    "buscar": '<circle cx="10.8" cy="10.8" r="6.4"/><path d="M15.6 15.6l4.8 4.8"/>',
    "descarga": '<path d="M12 3.8v11.4M7.6 10.8l4.4 4.4 4.4-4.4M4.8 19.6h14.4"/>',
    "externo": '<path d="M13.8 4.8h5.4v5.4M19 5l-8 8M10.2 5.8H6A1.6 1.6 0 0 0 4.4 7.4V18A1.6 1.6 0 0 0 6 19.6h10.6a1.6 1.6 0 0 0 1.6-1.6v-4.2"/>',
    "informe": '<path d="M4 20h16"/><path d="M6.6 20v-6M11 20V9M15.4 20v-8.4M19.4 20V4.4"/>',
    "datos": '<rect x="3.8" y="4.8" width="16.4" height="14.4" rx="1.6"/><path d="M3.8 9.8h16.4M3.8 14.5h16.4M9.6 9.8v9.4"/>',
    "documento": '<path d="M6 3.8h8l4.4 4.4v12H6z"/><path d="M13.8 4v4.6h4.4M9 12.6h6.4M9 16h6.4"/>',
    "imagen": '<rect x="3.8" y="4.8" width="16.4" height="14.4" rx="1.6"/><circle cx="8.8" cy="9.6" r="1.5"/><path d="M4.2 17.4l5-4.6 3.6 3.2 3-2.6 4.2 3.8"/>',
    "codigo": '<path d="M8.4 7.2 3.6 12l4.8 4.8M15.6 7.2l4.8 4.8-4.8 4.8M13.4 5.2l-2.8 13.6"/>',
    "whatsapp": '<path d="M3.6 20.4l1.2-3.9A8.6 8.6 0 1 1 8 19.3z"/><path d="M9.1 8.6c.2-.6.6-.9 1-.9h.4c.2 0 .4.1.5.4l.6 1.5c.1.2 0 .5-.1.7l-.5.6c.6 1.2 1.5 2.1 2.7 2.7l.6-.5c.2-.2.5-.2.7-.1l1.5.6c.3.1.4.3.4.5v.4c0 .4-.3.8-.9 1-.9.3-2.6.2-4.5-1.7S8.8 9.5 9.1 8.6z"/>',
    "linkedin": '<rect x="3.2" y="3.2" width="17.6" height="17.6" rx="2.4"/><path d="M7.8 10.4v6.2M7.8 7.4v.1M11.4 16.6v-6.2M11.4 13.2c0-1.6 1-2.9 2.5-2.9s2.4 1 2.4 2.8v3.5"/>',
    "correo": '<rect x="3.2" y="5.2" width="17.6" height="13.6" rx="1.6"/><path d="M3.8 6.4l8.2 6.4 8.2-6.4"/>',
    "telefono": '<path d="M6.7 3.6h2.5l1.4 4-1.9 1.3a11 11 0 0 0 6.4 6.4l1.3-1.9 4 1.4v2.5a2 2 0 0 1-2.2 2A16.4 16.4 0 0 1 4.7 5.8a2 2 0 0 1 2-2.2z"/>',
    "lugar": '<path d="M12 20.8s-6.6-5.6-6.6-10.6a6.6 6.6 0 0 1 13.2 0c0 5-6.6 10.6-6.6 10.6z"/><circle cx="12" cy="10.2" r="2.4"/>',
    "pausa": '<path d="M8.6 5.4v13.2M15.4 5.4v13.2"/>',
    "reproducir": '<path d="M8 5.2v13.6L18.8 12z"/>',
    "repetir": '<path d="M5.2 12a6.8 6.8 0 1 0 2.1-4.9M5 4.6v3.9h3.9"/>',
}
DEL_MENU = ["flecha", "arriba", "descarga"]
ICONOS_HUB = DEL_MENU + ["siguiente", "buscar", "codigo", "whatsapp", "linkedin", "correo", "lugar", "pausa", "reproducir", "repetir"]
ICONOS_CASO = DEL_MENU + ["anterior", "siguiente", "externo", "informe", "datos", "documento", "imagen",
                          "codigo", "whatsapp", "linkedin", "correo", "telefono", "pausa", "reproducir"]


def usar(icono: str, clase: str = "") -> str:
    return f'<svg{f" class={chr(34)}{clase}{chr(34)}" if clase else ""} aria-hidden="true"><use href="#i-{icono}"/></svg>'


def tamano(b: int) -> str:
    if b < 1024 * 1024:
        return f"{max(1, round(b / 1024))} KB"
    mb = b / 1024 / 1024
    return (f"{mb:.1f}".replace(".", ",") if mb < 10 else f"{mb:.0f}") + " MB"


def sin_tildes(t: str) -> str:
    n = unicodedata.normalize("NFD", t.lower())
    return re.sub(r"\s+", " ", "".join(c for c in n if not unicodedata.combining(c))).strip()


def enumerar(xs: list[str]) -> str:
    return xs[0] if len(xs) == 1 else ", ".join(xs[:-1]) + " y " + xs[-1]


# ------------------------------------------------------------ bloques comunes
class Pagina:
    def __init__(self, ruta: Path, raiz: str, slug: str | None):
        self.ruta, self.raiz, self.slug = ruta, raiz, slug

    @property
    def hub(self) -> bool:
        return self.slug is None


def b_iconos(pag: Pagina, datos: dict) -> str:
    lineas = ['<svg width="0" height="0" style="position:absolute" aria-hidden="true" focusable="false">', "  <defs>"]
    for n in (ICONOS_HUB if pag.hub else ICONOS_CASO):
        lineas.append(f'    <symbol id="i-{n}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6" '
                      f'stroke-linecap="round" stroke-linejoin="round">{ICONOS[n]}</symbol>')
    return "\n".join(lineas + ["  </defs>", "</svg>"])


def b_cabecera(pag: Pagina, datos: dict) -> str:
    r = pag.raiz
    ancla = (lambda s: f"#{s}") if pag.hub else (lambda s: f"{r}#{s}")
    en_caso = pag.slug in [p["slug"] for p in datos["publicados"]]
    items = []
    for p in datos["publicados"]:
        actual = ' aria-current="page"' if p["slug"] == pag.slug else ""
        items.append(f"""            <li><a class="submenu__enlace" href="{r}proyectos/{p['slug']}/"{actual}>
              <span class="submenu__titulo">{e(p['titulo_corto'])}</span>
              <span class="submenu__detalle">{e(p['menu_detalle'])}</span>
            </a></li>""")
    lista = "\n".join(items)
    otros = "\n".join(f'        <li><a class="nav__enlace" href="{ancla(i)}">{t}</a></li>' for i, t in
                      [("trayectoria", "Experiencia"), ("habilidades", "Habilidades"), ("contacto", "Contacto")])
    return f"""<header class="cabecera">
  <div class="contenedor cabecera__fila">
    <a class="marca" href="{'#inicio' if pag.hub else r}">Moisés Retuerto</a>
    <nav class="nav" aria-label="Principal" data-abierto="false">
      <button class="boton boton--compacto nav__menu" type="button" aria-expanded="false" aria-controls="nav-lista">Menú{usar('flecha', 'nav__flecha')}</button>
      <ul class="nav__lista" id="nav-lista">
        <li class="nav__grupo" data-abierto="false"{' data-activo' if en_caso else ''}>
          <button class="nav__enlace" type="button" aria-expanded="false" aria-controls="menu-proyectos">Proyectos{usar('flecha', 'nav__flecha')}</button>
          <div class="submenu" id="menu-proyectos">
          <ul>
{lista}
          </ul>
          <p class="submenu__pie">
            <a href="{ancla('proyectos')}">Ver todos los proyectos</a>
            <a href="{ancla('metodo')}">Método y controles</a>
          </p>
          </div>
        </li>
{otros}
        <li class="nav__solo-movil"><a class="nav__enlace" href="{r}{CV}" download>Descargar CV{usar('descarga', 'nav__flecha')}</a></li>
      </ul>
      <a class="boton boton--compacto nav__cv" href="{r}{CV}" download>{usar('descarga')}CV</a>
    </nav>
  </div>
</header>"""


def b_pie(pag: Pagina, datos: dict) -> str:
    return f"""<footer class="pie">
  <div class="contenedor pie__fila">
    <p>© 2026 Moisés Retuerto</p>
    <p>Los casos usan empresas ficticias y datos simulados o anonimizados. <a href="{URL_REPO[:-1]}" target="_blank" rel="noopener">Código en GitHub</a></p>
  </div>
</footer>"""


# ------------------------------------------------------------ hub
def b_filtros(pag: Pagina, datos: dict) -> str:
    botones = "\n".join(f'    <button class="filtro" type="button" aria-pressed="false" data-categoria="{e(c)}">{e(c)}</button>'
                        for c in datos["categorias"])
    return f"""<form class="buscador" role="search" data-buscador hidden>
  <div class="buscador__campo">
    <label class="solo-lectores" for="buscar-proyecto">Buscar por nombre o palabra clave</label>
    {usar('buscar')}
    <input type="search" id="buscar-proyecto" placeholder="Buscar: EBITDA, forecast, rutas…" autocomplete="off" aria-controls="lista-casos">
  </div>
  <div class="buscador__filtros" role="group" aria-label="Categoría de análisis">
    <button class="filtro" type="button" aria-pressed="true" data-categoria="">Todos</button>
{botones}
  </div>
  <p class="buscador__cuenta" aria-live="polite" data-cuenta></p>
</form>"""


def b_tarjetas(pag: Pagina, datos: dict) -> str:
    salida = []
    for p in datos["publicados"]:
        url = f"proyectos/{p['slug']}/"
        busca = sin_tildes(" ".join([p["titulo"], p["titulo_corto"], p["menu_detalle"], p["sector"], p["categoria"], p["descripcion"], p["problema"],
                                     p["pregunta"], *p["etiquetas"], *p["stack"], *p["palabras_clave"]]))
        dato = p["hallazgo"]
        video = f' data-video="{e(p["media"]["video_mp4"])}"' if p["media"].get("video_mp4") else ""
        salida.append(f"""<li class="tarjeta" id="caso-{p['slug']}" data-categoria="{e(p['categoria'])}" data-busca="{e(busca)}">
  <div class="tarjeta__vista"{video}>
    <img src="{e(p['media']['vista'])}" width="960" height="600" loading="lazy" decoding="async" alt="{e(p['vista_alt'])}">
  </div>
  <div class="tarjeta__texto">
    <h3 class="tarjeta__titulo"><a href="{url}">{e(p['titulo_corto'])}</a></h3>
    <p class="tarjeta__sector">{e(p['sector'])}</p>
    <p class="tarjeta__problema">{e(p['problema'])}</p>
  </div>
  <p class="tarjeta__hallazgo"><span class="cifra">{e(dato['valor'])}</span> <span>{e(dato['texto'])}</span></p>
  <p class="tarjeta__herramientas"><span class="solo-lectores">Herramientas: </span>{e(enumerar(p['stack']))}</p>
  <a class="boton tarjeta__boton" href="{url}" aria-label="Explorar proyecto: {e(p['titulo_corto'])}">Explorar proyecto{usar('siguiente')}</a>
</li>""")
    return "\n".join(salida)


# ------------------------------------------------------------ casos
def b_migas(pag: Pagina, datos: dict) -> str:
    p = datos["por_slug"][pag.slug]
    ld = {"@context": "https://schema.org", "@type": "BreadcrumbList", "itemListElement": [
        {"@type": "ListItem", "position": 1, "name": "Inicio", "item": URL_SITIO},
        {"@type": "ListItem", "position": 2, "name": "Proyectos", "item": URL_SITIO + "#proyectos"},
        {"@type": "ListItem", "position": 3, "name": p["titulo"], "item": f"{URL_SITIO}proyectos/{p['slug']}/"}]}
    return f"""<nav class="migas" aria-label="Ruta de navegación">
  <ol>
    <li><a href="{pag.raiz}">Inicio</a></li>
    <li><a href="{pag.raiz}#proyectos">Proyectos</a></li>
    <li><span aria-current="page">{e(p['titulo_corto'])}</span></li>
  </ol>
</nav>
<script type="application/ld+json">{json.dumps(ld, ensure_ascii=False)}</script>"""


def b_subnav(pag: Pagina, datos: dict) -> str:
    enlaces = "\n".join(f'      <li><a href="#{i}">{t}</a></li>' for i, t in [
        ("resumen", "Resumen"), ("tablero", "Tablero"), ("hallazgos", "Lectura del controller"),
        ("recomendaciones", "Recomendaciones"), ("descargas", "Descargas"), ("como-esta-hecho", "Cómo está hecho")])
    return f"""<nav class="subnav" aria-label="Secciones del proyecto">
  <div class="contenedor">
    <ul class="subnav__lista">
{enlaces}
    </ul>
  </div>
</nav>"""


def _grupo(icono: str, titulo: str, nota: str, cuerpo: str) -> str:
    return f"""  <section class="recursos__grupo">
    <h3 class="recursos__titulo">{usar(icono)}{titulo}</h3>
    <p class="recursos__nota">{nota}</p>
{cuerpo}
  </section>"""


def b_recursos(pag: Pagina, datos: dict) -> str:
    p = datos["por_slug"][pag.slug]
    r = p["recursos"]
    release = f"{URL_REPO}releases/download/{p['slug']}-v1/"
    carpeta = f"{URL_REPO}tree/main/proyectos/{p['slug']}"
    fichero = f"{URL_REPO}blob/main/proyectos/{p['slug']}/"

    def fila(nombre, texto, tipo, meta, accion):
        t = f'\n        <p class="recurso__texto">{e(texto)}</p>' if texto else ""
        return f"""      <li class="recurso">
        <span class="recurso__tipo">{e(tipo)}</span>
        <div>
        <p class="recurso__nombre">{e(nombre)}</p>{t}
        <p class="recurso__meta">{e(meta)}</p>
        </div>
        {accion}
      </li>"""

    def descarga(x):
        tipo = x["archivo"].rsplit(".", 1)[1].upper()
        meta = f"{x['archivo']}, {tamano(x['bytes'])}"
        boton = (f'<a class="boton boton--compacto" href="{release}{x["archivo"]}" aria-label="Descargar {e(x["archivo"])}, {tamano(x["bytes"])}">'
                 f'{usar("descarga")}Descargar</a>')
        return fila(x["nombre"], x.get("texto"), tipo, meta, boton)

    def lista(filas, clase=""):
        return f'    <ul class="recursos__lista{clase}">\n' + "\n".join(filas) + "\n    </ul>"

    grupos = [
        _grupo("informe", "Archivos de Power BI", "Se abren con Power BI Desktop, gratis en Windows.", lista([descarga(x) for x in r["powerbi"]])),
        _grupo("datos", "Datos", "Para cargarlos en la plantilla o usarlos en otra herramienta.", lista([descarga(x) for x in r["datos"]])),
    ]
    docs = [f"""      <li class="recurso recurso--linea">
        <span class="recurso__tipo">{e(x['ruta'].rsplit('.', 1)[1].upper())}</span>
        <p class="recurso__nombre">{e(x['nombre'])}</p>
        <a class="recurso__enlace" href="{fichero}{x['ruta']}" target="_blank" rel="noopener" aria-label="Abrir {e(x['nombre'])} en GitHub">Abrir{usar('externo')}</a>
      </li>""" for x in r["documentacion"]]
    grupos.append(_grupo("documento", "Documentación", "Se lee en GitHub, sin descargar nada.", lista(docs, " recursos__lista--columnas")))

    capturas = []
    for x in r["capturas"]:
        ruta = f"media/{p['slug']}/capturas/{x['archivo']}"
        peso = tamano((DOCS / ruta).stat().st_size)
        capturas.append(f"""      <li class="captura">
        <a class="captura__imagen" href="{pag.raiz}{ruta}" target="_blank" rel="noopener"><img src="{pag.raiz}{ruta}" width="1600" height="900" loading="lazy" decoding="async" alt="Ampliar la captura: {e(x['nombre'])}"></a>
        <div class="captura__pie">
          <p><span class="recurso__nombre">{e(x['nombre'])}</span> <span class="recurso__meta">WEBP, {peso}</span></p>
          <a class="captura__descarga" href="{pag.raiz}{ruta}" download aria-label="Descargar la captura {e(x['nombre'])}, {peso}">{usar('descarga')}</a>
        </div>
      </li>""")
    grupos.append(_grupo("imagen", "Capturas del informe", "Páginas del archivo de Power BI, para verlo sin instalar nada.",
                         '    <ul class="capturas">\n' + "\n".join(capturas) + "\n    </ul>"))
    cod = [fila(x["nombre"], x["texto"], "Git", "Carpeta en GitHub",
                f'<a class="boton boton--compacto" href="{carpeta}" target="_blank" rel="noopener">{usar("codigo")}Ver el código</a>')
           for x in r["codigo"]]
    grupos.append(_grupo("codigo", "Código", "Todo el recorrido, del dato al informe.", lista(cod)))
    return '<div class="recursos">\n' + "\n".join(grupos) + "\n</div>"


def b_entre_casos(pag: Pagina, datos: dict) -> str:
    lista = datos["publicados"]
    i = [p["slug"] for p in lista].index(pag.slug)
    ant, sig = lista[(i - 1) % len(lista)], lista[(i + 1) % len(lista)]
    return f"""<nav class="entre-casos" aria-label="Otros proyectos">
  <div class="contenedor entre-casos__fila">
    <a class="entre-casos__enlace" href="../{ant['slug']}/" rel="prev">{usar('anterior')}<span><small>Proyecto anterior</small>{e(ant['titulo_corto'])}</span></a>
    <a class="entre-casos__todos" href="{pag.raiz}#proyectos">Todos los proyectos</a>
    <a class="entre-casos__enlace entre-casos__enlace--sig" href="../{sig['slug']}/" rel="next"><span><small>Proyecto siguiente</small>{e(sig['titulo_corto'])}</span>{usar('siguiente')}</a>
  </div>
</nav>"""


def b_contacto(pag: Pagina, datos: dict) -> str:
    return f"""<section class="caso-cierre con-atardecer sobre-petroleo" id="contacto" aria-labelledby="titulo-contacto">
  <div class="universo" aria-hidden="true"><i class="universo__estrellas"></i><i class="universo__estrellas universo__estrellas--2"></i><i class="universo__fugaz"></i><i class="universo__fugaz universo__fugaz--2"></i><i class="universo__alba"></i><i class="universo__astro universo__astro--planeta"></i><i class="universo__astro universo__astro--roca"></i></div>
  <div class="contenedor caso-cierre__rejilla">
    <div>
      <h2 id="titulo-contacto">Conversemos sobre este caso</h2>
      <p class="caso-cierre__entrada">Escríbeme si tienes preguntas sobre el análisis o quieres intercambiar ideas sobre Control de Gestión, Finanzas, Costos y Business Intelligence.</p>
    </div>
    <div>
      <div class="acciones">
        <a class="boton boton--principal" href="{WHATSAPP}" target="_blank" rel="noopener">{usar('whatsapp')}WhatsApp</a>
        <a class="boton" href="{LINKEDIN}" target="_blank" rel="noopener">{usar('linkedin')}LinkedIn</a>
        <a class="boton" href="{pag.raiz}{CV}" download>{usar('descarga')}Descargar CV</a>
      </div>
      <p class="caso-cierre__datos">
        <a href="mailto:moisesretuertoe@hotmail.com">{usar('correo')}moisesretuertoe@hotmail.com</a>
        <a href="tel:+51955833558">{usar('telefono')}+51 955 833 558</a>
      </p>
    </div>
    <button class="pausa-cielo" type="button" data-pausa-cielo aria-label="Pausar el movimiento del fondo" title="Pausar el movimiento del fondo">{usar('pausa')}</button>
  </div>
</section>"""


BLOQUES = {"iconos": b_iconos, "cabecera": b_cabecera, "pie": b_pie, "filtros": b_filtros, "tarjetas": b_tarjetas,
           "migas": b_migas, "subnav": b_subnav, "recursos": b_recursos, "entre-casos": b_entre_casos, "contacto": b_contacto}


# ------------------------------------------------------------ principal
def leer_registro() -> dict:
    datos = json.loads(REGISTRO.read_text(encoding="utf-8"))
    proyectos = sorted(datos["proyectos"], key=lambda p: p["orden"])
    for p in proyectos:
        if p["categoria"] not in datos["categorias"]:
            raise SystemExit(f"proyectos.json: «{p['slug']}» usa la categoría «{p['categoria']}», que no está en «categorias»")
    datos["publicados"] = [p for p in proyectos if p["estado"] == "publicado"]
    datos["por_slug"] = {p["slug"]: p for p in proyectos}
    return datos


def paginas(datos: dict) -> list[tuple[Pagina, list[str]]]:
    lista = [(Pagina(DOCS / "index.html", "", None), COMUNES + DEL_HUB)]
    for p in datos["publicados"]:
        lista.append((Pagina(DOCS / "proyectos" / p["slug"] / "index.html", "../../", p["slug"]), COMUNES + DEL_CASO))
    ejemplo = DOCS / "proyectos" / "_ejemplo" / "index.html"   # solo en local (está en .gitignore)
    if ejemplo.is_file():
        lista.append((Pagina(ejemplo, "../../", "_ejemplo"), COMUNES + ["subnav", "contacto"]))
    return lista


def rellenar(pag: Pagina, nombres: list[str], datos: dict) -> tuple[str, str, list[str]]:
    """(texto actual, texto nuevo, problemas)."""
    original = pag.ruta.read_bytes().decode("utf-8")
    fin_linea = "\r\n" if "\r\n" in original else "\n"
    texto = original.replace("\r\n", "\n")
    problemas = []
    for n in nombres:
        patron = re.compile(rf"^([ \t]*)<!-- bloque:{n} -->.*?<!-- /bloque:{n} -->", re.S | re.M)
        halladas = patron.findall(texto)
        if len(halladas) != 1:
            problemas.append(f"{pag.ruta.relative_to(SITIO).as_posix()}: {'falta' if not halladas else 'se repite'} la marca «bloque:{n}»")
            continue
        sangria = halladas[0]
        cuerpo = "\n".join(sangria + x if x else x for x in BLOQUES[n](pag, datos).split("\n"))
        nuevo = f"{sangria}<!-- bloque:{n} -->\n{cuerpo}\n{sangria}<!-- /bloque:{n} -->"
        texto = patron.sub(lambda _: nuevo, texto)
    return original, texto.replace("\n", fin_linea), problemas


def revisar() -> list[str]:
    """Problemas y páginas desactualizadas, sin escribir nada (lo usa auditar.py)."""
    datos = leer_registro()
    avisos = []
    for pag, nombres in paginas(datos):
        antes, despues, problemas = rellenar(pag, nombres, datos)
        avisos += problemas
        if antes != despues:
            avisos.append(f"{pag.ruta.relative_to(SITIO).as_posix()}: bloques desactualizados; corre herramientas/generar_bloques.py")
    return avisos


def main() -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser(description="Escribe el menú, las tarjetas, las descargas y demás bloques repetidos.")
    ap.add_argument("--comprobar", action="store_true", help="no escribe; falla si algo quedó desactualizado")
    args = ap.parse_args()
    if args.comprobar:
        avisos = revisar()
        print("\n".join(f"✗ {a}" for a in avisos) or "✓ Todas las páginas están al día.")
        return 1 if avisos else 0
    import respaldo   # aquí y no arriba: auditar.py carga este archivo sin su carpeta en sys.path

    datos = leer_registro()
    fallo = 0
    for pag, nombres in paginas(datos):
        antes, despues, problemas = rellenar(pag, nombres, datos)
        for p in problemas:
            print(f"✗ {p}")
            fallo = 1
        if antes != despues:
            respaldo.respaldar([pag.ruta], pag.ruta)
            pag.ruta.write_bytes(despues.encode("utf-8"))
        print(f"{'escrita ' if antes != despues else 'sin cambios'}  {pag.ruta.relative_to(SITIO).as_posix()}")
    return fallo


if __name__ == "__main__":
    sys.exit(main())
