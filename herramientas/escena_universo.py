"""Dibuja las escenas de universo del sitio: el amanecer de la portada y el atardecer de los cierres.

Todo es propio y sale de ruido y geometría; no usa ninguna fotografía. Escribe en docs/assets/img/universo/:

    amanecer-ancho.webp   2560 x 800, centrada en la página (escritorio)
    amanecer-movil.webp   1024 x 1400, para móvil y tablet
    atardecer-ancho.webp, atardecer-movil.webp   el mismo planeta al ponerse el sol, para Contacto y los proyectos
    planeta.webp, luna.webp, roca.webp   con transparencia, al doble de tamaño
    estrellas-1.svg, estrellas-2.svg     las que titilan, en dos grupos

Requiere numpy y ffmpeg. Las semillas son fijas: el dibujo es siempre el mismo.

    python herramientas/escena_universo.py               # todo, en paralelo
    python herramientas/escena_universo.py ancho roca    # solo esas piezas
"""
import math
import random
import subprocess
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np

SALIDA = Path(__file__).resolve().parent.parent / "docs" / "assets" / "img" / "universo"


def color(hexa: str) -> np.ndarray:
    """De sRGB a lineal, para que las luces se sumen como en la realidad."""
    c = np.array([int(hexa[i:i + 2], 16) / 255 for i in (1, 3, 5)], np.float32)
    return np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4).astype(np.float32)


NOCHE, PETROLEO, VERDE = color("#031216"), color("#07333A"), color("#1F8580")
BLANCO, COBRE_CLARO, COBRE, CORAL, VINO = color("#FFF0DA"), color("#F7BD8C"), color("#D98A5B"), color("#D2584A"), color("#6A2540")


# ------------------------------------------------------------------------------------- ruido

def tablas(semilla: int):
    g = np.random.default_rng(semilla)
    a = g.uniform(0, 2 * math.pi, 256).astype(np.float32)
    return np.concatenate([p := g.permutation(256), p]), np.cos(a), np.sin(a)


def perlin(x, y, t):
    perm, gx, gy = t
    xi, yi = np.floor(x).astype(np.int32), np.floor(y).astype(np.int32)
    xf, yf = (x - xi).astype(np.float32), (y - yi).astype(np.float32)
    xi &= 255
    yi &= 255
    u, v = xf * xf * xf * (xf * (xf * 6 - 15) + 10), yf * yf * yf * (yf * (yf * 6 - 15) + 10)

    def esquina(i, j):
        h = perm[perm[xi + i & 255] + (yi + j & 255)]
        return gx[h] * (xf - i) + gy[h] * (yf - j)
    a, b = esquina(0, 0), esquina(0, 1)
    a = a + u * (esquina(1, 0) - a)
    b = b + u * (esquina(1, 1) - b)
    return (a + v * (b - a)) * 1.5


def fbm(x, y, t, octavas=5, caida=0.5):
    total, amplitud, norma = 0.0, 1.0, 0.0
    for i in range(octavas):
        total = total + amplitud * perlin(x * 2 ** i + 17.3 * i, y * 2 ** i - 9.1 * i, t)
        norma += amplitud
        amplitud *= caida
    return total / norma


def bultos(x, y, t, octavas=4):
    """Ruido plegado: lomos redondeados con surcos finos, como el borde de un cúmulo. Entre 0 y 1."""
    total, amplitud, norma = 0.0, 1.0, 0.0
    for i in range(octavas):
        total = total + amplitud * (1 - np.minimum(1, np.abs(perlin(x * 2.1 ** i + 5.7 * i, y * 2.1 ** i + 3.3 * i, t)) * 1.9))
        norma += amplitud
        amplitud *= 0.48
    return 1 - total / norma


def paso(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


# ------------------------------------------------------------------------------------- escena

class Limbo:
    """El borde del planeta: un arco enorme que pasa por dos puntos. x se mide desde el centro de la página."""

    def __init__(self, a, b, radio, sol_x):
        (x1, y1), (x2, y2) = a, b
        mx, my, d = (x1 + x2) / 2, (y1 + y2) / 2, math.dist(a, b)
        h = math.sqrt(radio ** 2 - (d / 2) ** 2)
        self.r, self.cx, self.cy = radio, mx + h * (y1 - y2) / d, my + h * (x2 - x1) / d
        self.ang = math.atan2(self.y(sol_x) - self.cy, sol_x - self.cx)
        self.sol = (sol_x, self.y(sol_x))

    def y(self, x):
        return self.cy - np.sqrt(self.r ** 2 - (x - self.cx) ** 2)

    def coordenadas(self, x, y):
        """(profundidad bajo el borde, distancia al sol a lo largo del borde)"""
        dx, dy = x - self.cx, y - self.cy
        return self.r - np.hypot(dx, dy), (np.arctan2(dy, dx) - self.ang) * self.r


def nubes(s, t, luz, semilla):
    """Suelo de nubes: bancos de lejos a cerca, cada uno con el borde encendido del lado del sol."""
    c3 = lambda m: m[..., None]
    suelo = VINO * 0.10 + NOCHE * 0.5 + c3(np.exp(-np.maximum(s, 0) / 26) * luz) * COBRE * 0.7
    suelo = np.broadcast_to(suelo, (*s.shape, 3)).copy()
    fondo, talla = 3.0, 13.0
    while fondo < s.max() + 60:
        tres = ((fondo * 1.42 + 5) * 1.42 + 5) * 1.42 + 5
        zona = (s > fondo - talla * 1.1) & (s < tres + talla * 2)      # más abajo ya lo tapan los bancos cercanos
        if not zona.any():
            break
        ts, ss, ls = t[zona], s[zona], luz[zona]
        nt = tablas(semilla + int(fondo * 7) + 3)
        u, v = ts / (talla * 3.1), ss / (talla * 1.5)
        forma = bultos(u, v, nt, 5)
        hacia = -np.tanh(ts / 260)                     # el lado que mira al sol
        otro = bultos(u + 0.10 * hacia, v - 0.17, nt, 5)
        dentro = (ss - fondo) / talla + (forma - 0.42) * 2.1
        tapa = paso(0.0, 0.16, dentro)
        relieve = np.clip(0.30 + (forma - otro) * 3.6, 0, 1)
        filo = np.exp(-np.maximum(dentro, 0) / 0.42)
        rasante = 0.30 + 0.70 * math.exp(-fondo / 150)  # cuanto más cerca, menos luz les queda
        cerca = 1 - math.exp(-fondo / 90)
        cuerpo = (color("#071518") * (0.7 + 0.8 * c3(relieve)) + VINO * c3(0.40 * relieve * (0.12 + ls)))
        encendido = c3((filo * 1.0 + 0.16) * relieve ** 1.9 * (0.04 + 0.96 * ls ** 1.1) * rasante)
        tono = COBRE_CLARO * (1 - cerca) + (COBRE * 0.6 + CORAL * 0.4) * cerca
        nube = cuerpo + encendido * tono * 1.55
        bruma = c3(np.exp(-fondo / 22) * (0.06 + 0.70 * ls))
        nube = nube * (1 - bruma) + (COBRE_CLARO * 0.75) * bruma
        suelo[zona] = suelo[zona] * (1 - c3(tapa)) + nube * c3(tapa)
        fondo, talla = fondo * 1.42 + 5, talla * 1.27
    return suelo


def pintar(ancho, alto, hz: Limbo, semilla, estrellas, sosiego):
    """`sosiego(x, y)` va de 0 a 1 y apaga la nebulosa y las estrellas donde irá texto."""
    y, x = np.mgrid[0:alto, 0:ancho].astype(np.float32)
    x -= ancho / 2
    s, t = hz.coordenadas(x, y)
    altura, calma = np.maximum(-s, 0), sosiego(x, y)
    luz = np.exp(-np.abs(t) / 620)                     # cuánto llega del sol a cada punto del borde
    dist = np.hypot(x - hz.sol[0], y - hz.sol[1])
    c3 = lambda m: m[..., None]

    # Cielo: noche verde petróleo que se entibia hacia el sol
    cielo = NOCHE + c3(paso(950, 150, np.abs(dist - 620) + altura * 0.3)) * (PETROLEO - NOCHE)
    n = tablas(semilla)
    dx, dy = fbm(x / 420, y / 420, n, 3) * 170, fbm(x / 420 + 40, y / 420, n, 3) * 170
    velo = fbm((x + dx) / 330, (y + dy) / 330 + 7, n, 6, 0.55)
    franja = np.exp(-((y - alto * 0.3 - 0.16 * x - dy * 0.8) / (alto * 0.17)) ** 2)     # una vía láctea en diagonal
    polvo = paso(0.02, 0.42, velo + 0.28 * franja - 0.05) * calma
    grumo = paso(0.0, 0.5, fbm((x + dx) / 90, (y + dy) / 90, n, 5, 0.6)) * polvo
    tibio = np.exp(-dist / 520)
    cielo = cielo + c3(polvo * 0.15 + grumo * 0.30) * (VERDE * c3((1 - tibio) ** 2) + (CORAL * 0.7 + VINO * 0.5) * c3(tibio * 1.8))

    # Estrellas fijas: muchas tenues y unas pocas vivas
    g = np.random.default_rng(semilla + 1)
    puntos = np.zeros((alto, ancho), np.float32)
    ex, ey = g.integers(1, ancho - 1, estrellas), g.integers(1, alto - 1, estrellas)
    brillo = (g.pareto(2.2, estrellas) * 0.10 + 0.05).clip(0, 0.9).astype(np.float32)
    for px, py, b in zip(ex, ey, brillo):
        puntos[py, px] += b
        if b > 0.28:
            for i, j in ((0, 1), (1, 0), (0, -1), (-1, 0)):
                puntos[py + j, px + i] += b * 0.3
    puntos = np.where(calma < 0.6, np.minimum(puntos, 0.07), puntos)     # bajo el texto, una estrella parecería una tilde
    cielo = cielo + c3(puntos * (0.25 + 0.75 * calma) * (1 - 0.8 * np.exp(-altura / 60) * luz)) * color("#E9F2EC")

    # Atmósfera: capas cada vez más anchas y más rojas; lejos del sol queda un hilo verde
    for ancho_capa, tono, fuerza, alcance in ((7, BLANCO, 1.5, 250), (24, COBRE_CLARO, 0.95, 380), (70, COBRE, 0.55, 520),
                                              (150, CORAL, 0.27, 520), (330, VINO, 0.30, 520)):
        cielo = cielo + c3(np.exp(-altura / ancho_capa) * np.exp(-np.abs(t) / alcance) * fuerza) * tono
    cielo = cielo + c3(np.exp(-altura / 8) * 0.55 + np.exp(-altura / 60) * 0.20) * VERDE

    suelo = nubes(s, t, luz, semilla)
    imagen = cielo * (1 - c3(paso(-0.8, 0.8, s))) + suelo * c3(paso(-0.8, 0.8, s))

    # Sol: asoma en el borde y derrama luz sobre todo lo que tiene cerca
    imagen = imagen + c3(1.6 / (1 + (dist / 13) ** 2.3)) * BLANCO + c3(0.42 * np.exp(-dist / 66)) * COBRE_CLARO + c3(0.20 * np.exp(-dist / 230)) * COBRE
    return revelar(imagen, semilla)


def revelar(lineal, semilla: int):
    """Curva de película, paso a sRGB y un grano mínimo contra las bandas."""
    c = 1 - np.exp(-np.maximum(lineal, 0) * 1.45)
    gris = (c @ np.array([0.21, 0.72, 0.07], np.float32))[..., None]
    c = np.clip(gris + (c - gris) * 1.28, 0, 1)             # color algo más vivo
    c = c * (0.62 + 0.38 * np.minimum(1, gris / 0.16))      # y sombras más hondas
    c = np.where(c <= 0.0031308, c * 12.92, 1.055 * np.power(np.maximum(c, 1e-6), 1 / 2.4) - 0.055)
    c = c * 255 + np.random.default_rng(semilla).normal(0, 0.7, c.shape[:2])[..., None]
    return np.clip(c + 0.5, 0, 255).astype(np.uint8)


def guardar(nombre: str, pixeles, calidad: int) -> str:
    alto, ancho, canales = pixeles.shape
    ruta = SALIDA / nombre
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgba" if canales == 4 else "rgb24",
                    "-s", f"{ancho}x{alto}", "-i", "-", "-c:v", "libwebp", "-q:v", str(calidad), "-compression_level", "6",
                    "-pix_fmt", "yuva420p" if canales == 4 else "yuv420p", str(ruta)], input=pixeles.tobytes(), check=True)
    return f"{nombre}: {ancho}x{alto}, {ruta.stat().st_size / 1024:.0f} KB"


LIMBO_ANCHO = Limbo((-230, 640), (712, 215), 2700, 735)
LIMBO_ALTO = Limbo((-512, 1235), (512, 850), 1900, 250)


def ancho() -> str:
    calma = lambda x, y: 0.22 + 0.78 * paso(-330, -90, x)          # la columna de texto queda a la izquierda
    return guardar("amanecer-ancho.webp", pintar(2560, 800, LIMBO_ANCHO, 12, 2600, calma), 84)


def alto() -> str:
    calma = lambda x, y: 0.18 + 0.82 * np.maximum(paso(700, 860, y), paso(90, 0, y))
    return guardar("amanecer-movil.webp", pintar(1024, 1400, LIMBO_ALTO, 29, 1500, calma), 82)


# ------------------------------------------------------------------------------------- planetas

def esfera(nombre: str, radio: int, semilla: int, luz, claro: str, oscuro: str, bandas: float, crateres: int) -> str:
    lado = int(radio * 2.36)
    y, x = (np.mgrid[0:lado, 0:lado].astype(np.float32) - (lado - 1) / 2) / radio
    r = np.hypot(x, y)
    z = np.sqrt(np.maximum(1 - r * r, 0))
    n, azar = tablas(semilla), random.Random(semilla)
    lx, ly, lz = (v / math.hypot(*luz) for v in luz)
    # Se proyecta como si fuera un globo inclinado, para que el dibujo se curve con la esfera
    lat, lon = np.arcsin(np.clip(y * 0.93 - x * 0.36, -1, 1)), np.arctan2(x * 0.93 + y * 0.36, z + 1e-4)
    alabeo = fbm(lon * 1.3 + 9, lat * 1.8, n, 3) * 0.7
    piel = fbm(lon * 1.1 + 3 + alabeo, lat * 2.4 * (1 + bandas) + alabeo, n, 5, 0.52) * 1.5 + fbm(lon * 0.3, lat * 6 + alabeo, n, 3) * bandas
    alturas = piel * 0.42
    for _ in range(crateres):
        a, b = azar.uniform(0, 2 * math.pi), math.sqrt(azar.random()) * 0.92
        px, py, tam = b * math.cos(a), b * math.sin(a), 0.025 + 0.085 * azar.random() ** 2.2
        aplaste = math.sqrt(max(0.1, 1 - b * b))
        du = ((x - px) * math.cos(a) + (y - py) * math.sin(a)) / aplaste
        d = np.hypot(du, -(x - px) * math.sin(a) + (y - py) * math.cos(a)) / tam
        alturas = alturas + tam * (0.9 * np.exp(-((d - 1) / 0.30) ** 2) - 1.1 * (1 - paso(0.35, 1.0, d)))
    gy, gx = np.gradient(alturas * radio * 0.085)
    nx, ny = x - gx, y - gy
    norma = np.sqrt(nx * nx + ny * ny + z * z) + 1e-6
    difusa = np.clip((nx * lx + ny * ly + z * lz) / norma, 0, 1) * paso(-0.10, 0.22, x * lx + y * ly + z * lz)
    borde = np.clip(x * lx + y * ly + 0.25, 0, 1) * (1 - z) ** 2.4
    c3 = lambda m: m[..., None]
    tono = color(oscuro) + c3(paso(-0.5, 0.6, piel)) * (color(claro) - color(oscuro))
    imagen = tono * c3(difusa ** 1.25 * 1.9) + tono * 0.012 + color("#0E3A3E") * c3(0.30 + 0.9 * (1 - z) ** 2) * 0.34 + COBRE_CLARO * c3(borde * 0.9)
    disco = np.clip((1 - r) * radio + 0.5, 0, 1)
    # Halo muy corto en el lado iluminado
    halo = np.exp(-np.maximum(r - 1, 0) * 15) * np.clip(x * lx + y * ly, 0, 1) ** 1.5 * 0.30 * paso(1.17, 1.04, r)
    rgb = revelar(imagen * c3(disco) + COBRE * c3((1 - disco) * np.clip(x * lx + y * ly, 0, 1)) * 0.9, semilla)
    alfa = np.clip((disco + (1 - disco) * halo) * 255, 0, 255).astype(np.uint8)
    return guardar(nombre, np.dstack([rgb, alfa]), 86)


def planeta() -> str:
    return esfera("planeta.webp", 180, 5, (0.88, 0.40, 0.12), "#DDA27A", "#6B3A34", 0.7, 22)


def luna() -> str:
    return esfera("luna.webp", 64, 8, (0.90, 0.36, 0.05), "#C9A48A", "#6A463E", 0.0, 14)


def roca() -> str:
    return esfera("roca.webp", 40, 21, (0.92, 0.42, -0.22), "#C08E70", "#553530", 0.0, 6)


def titilantes() -> str:
    """Las estrellas que cambian de brillo: vectoriales y nítidas en cualquier pantalla."""
    azar, notas = random.Random(4), []
    for grupo in (1, 2):
        partes: dict[float, str] = {}
        puestas = 0
        while puestas < 95:
            x, y = azar.uniform(0, 2560), azar.uniform(4, 700)
            if y > LIMBO_ANCHO.y(x - 1280) - 34 or math.dist((x - 1280, y), LIMBO_ANCHO.sol) < 190:
                continue
            if -720 < x - 1280 < -40 and 110 < y < 590:       # la columna de texto queda libre
                continue
            tam = azar.choice((1.2, 1.2, 1.6, 1.6, 2.2, 2.8))
            partes[tam] = partes.get(tam, "") + f"M{x:.0f} {y:.0f}h0"
            puestas += 1
        cuerpo = "".join(f'<path stroke-width="{g}" d="{d}"/>' for g, d in sorted(partes.items()))
        texto = (f'<svg xmlns="http://www.w3.org/2000/svg" width="2560" height="800" viewBox="0 0 2560 800">'
                 f'<g fill="none" stroke="#F3EADB" stroke-linecap="round">{cuerpo}</g></svg>\n')
        (SALIDA / f"estrellas-{grupo}.svg").write_text(texto, encoding="utf-8", newline="\n")
        notas.append(f"estrellas-{grupo}.svg: {len(texto) / 1024:.0f} KB")
    return ", ".join(notas)


# ------------------------------------------------------------------------------------- atardecer de Contacto

def difuminar(m, sigma: float):
    fy, fx = np.fft.fftfreq(m.shape[0])[:, None], np.fft.rfftfreq(m.shape[1])[None]
    return np.fft.irfft2(np.fft.rfft2(m) * np.exp(-2 * (math.pi * sigma) ** 2 * (fx * fx + fy * fy)), m.shape).astype(np.float32)


def cumbre(x: float, y: float, radio: float, sol_x: float) -> Limbo:
    """Un borde con su punto más alto en (x, y)."""
    baja = y + radio - math.sqrt(radio ** 2 - 300 ** 2)
    return Limbo((x - 300, baja), (x + 300, baja), radio, sol_x)


def ciudades(ancho, alto, hz: Limbo, semilla, separacion):
    """Luces sobre la esfera: ciudades y las rutas que las unen. Cerca del borde se aplastan por la perspectiva."""
    g, lienzo = np.random.default_rng(semilla), np.zeros((alto, ancho), np.float32)
    hondo = hz.r * math.acos((hz.cy - alto) / hz.r) * 1.15
    centros = []
    for _ in range(9000):
        c = g.uniform((-ancho * 0.62, 6), (ancho * 0.62, hondo))
        if all((c[0] - o[0]) ** 2 + (c[1] - o[1]) ** 2 > separacion ** 2 for o in centros):
            centros.append(c)
    c = np.array(centros)
    peso = np.minimum(1, g.pareto(1.4, len(c)) * 0.15 + 0.02)
    grupos, fuerzas = [], []
    for (q, d), w in zip(c, peso):
        n = int(10 + 340 * w)
        grupos.append(np.array((q, d)) + g.normal(0, 1, (n, 2)) * (3 + 22 * math.sqrt(w)) * g.uniform(0.2, 1.5, (n, 1)))
        fuerzas.append(g.uniform(0.10, 0.75, n) * (0.5 + 0.6 * w))
    lejos = np.hypot(c[:, None, 0] - c[None, :, 0], c[:, None, 1] - c[None, :, 1])
    vecinas = np.argsort(lejos, 1)[:, 1:4]
    for i in range(len(c)):
        for j in vecinas[i]:
            if i < j or i not in vecinas[j]:
                n = int(lejos[i, j] / 4)
                u = np.linspace(0, 1, n)[:, None]
                normal = np.array((c[i, 1] - c[j, 1], c[j, 0] - c[i, 0])) * g.uniform(-0.16, 0.16)
                grupos.append(c[i] + (c[j] - c[i]) * u + normal * np.sin(u * math.pi) + g.normal(0, 1.6, (n, 2)))
                fuerzas.append(np.full(n, 0.06) * g.uniform(0.1, 1.7, n))
    q, f = np.concatenate(grupos), np.concatenate(fuerzas)
    q, f = q[q[:, 1] > 2], f[q[:, 1] > 2]
    rad = hz.r * np.cos(q[:, 1] / hz.r)
    px, py = hz.cx + rad * np.sin(q[:, 0] / hz.r) + ancho / 2, hz.cy - rad * np.cos(q[:, 0] / hz.r)
    f = f * paso(0, 110, q[:, 1])
    dentro = (px > 1) & (px < ancho - 2) & (py > 1) & (py < alto - 2)
    px, py, f = px[dentro], py[dentro], f[dentro]
    xi, yi = px.astype(int), py.astype(int)
    for i, j in ((0, 0), (1, 0), (0, 1), (1, 1)):
        np.add.at(lienzo, (yi + j, xi + i), f * np.abs(1 - i - (px - xi)) * np.abs(1 - j - (py - yi)))
    return lienzo


def pintar_atardecer(ancho, alto, hz: Limbo, semilla, estrellas, separacion, escala):
    """El sol se pone por la izquierda sobre las mismas nubes; a la derecha ya es de noche. `escala` ajusta los alcances."""
    y, x = np.mgrid[0:alto, 0:ancho].astype(np.float32)
    x -= ancho / 2
    s, t = hz.coordenadas(x, y)                        # t = 0 en el sol y crece hacia la noche
    altura, n, c3 = np.maximum(-s, 0), tablas(semilla), lambda m: m[..., None]
    dist = np.hypot(x - hz.sol[0], y - hz.sol[1]) / escala
    luz = np.exp(-np.abs(t) / (430 * escala))

    # Cielo: arriba termina en un color liso, porque la sección puede ser más alta que la imagen
    abierto = paso(0, 170, y)
    cielo = NOCHE + c3(abierto * (0.20 + 0.80 * np.exp(-altura / 260))) * (PETROLEO - NOCHE)
    dx = fbm(x / 420, y / 420, n, 3) * 170
    velo = paso(0.02, 0.45, fbm((x + dx) / 330, (y + dx) / 240 + 7, n, 6, 0.55)) * abierto
    tibio = np.exp(-dist / 480)
    cielo = cielo + c3(velo * 0.055) * (VERDE * c3((1 - tibio) * 0.35) + (CORAL * 0.7 + VINO * 0.5) * c3(tibio * 1.8))
    g = np.random.default_rng(semilla + 1)
    puntos = np.zeros((alto, ancho), np.float32)
    puntos[g.integers(1, alto - 1, estrellas), g.integers(1, ancho - 1, estrellas)] = (g.pareto(2.2, estrellas) * 0.09 + 0.04).clip(0, 0.5)
    cielo = cielo + c3(puntos * abierto * paso(20, 140, altura) * (1 - tibio) * 0.6) * color("#E9F2EC")

    # Atmósfera: la misma receta de la portada, algo más baja; de noche queda un hilo verde
    for capa, tono, fuerza, alcance in ((7, BLANCO, 1.3, 230), (22, COBRE_CLARO, 0.85, 330), (60, COBRE, 0.48, 430),
                                        (120, CORAL, 0.26, 470), (210, VINO, 0.24, 460)):
        cielo = cielo + c3(np.exp(-altura / capa) * np.exp(-np.abs(t) / (alcance * escala)) * fuerza) * tono
    cielo = cielo + c3(np.exp(-altura / 6) * 0.60 + np.exp(-altura / 40) * 0.17) * VERDE * c3(1 - 0.6 * luz)

    # Suelo: nubes encendidas junto al sol que se abren hacia la noche y dejan ver las ciudades
    angulo = np.arccos(np.clip((hz.r - np.maximum(s, 0)) / hz.r, -1, 1)) * hz.r
    tierra = paso(-0.06, 0.12, fbm(t / 420, angulo / 420, n, 6, 0.55))
    jiron = paso(0.02, 0.5, fbm(t / 240 + 9, angulo / 170, n, 6, 0.6))
    oscuro = color("#04171C") * c3(1 - tierra * 0.4) + color("#0B3336") * c3(tierra * 0.5 + jiron * 0.6)
    oscuro = oscuro + c3(luz * jiron * 0.5) * CORAL
    luces = ciudades(ancho, alto, hz, semilla, separacion) * (1 - 0.7 * jiron)
    oscuro = oscuro + c3(luces * 2.0) * color("#FFD9A6") + c3(difuminar(luces, 1.5) * 2.6) * color("#F2A766") + c3(difuminar(luces, 9) * 2.2) * color("#C96F3C")
    corte = c3(paso(620 * escala, 180 * escala, t + 230 * escala * fbm(t / 170, angulo / 200 + 3, n, 5, 0.6)))
    suelo = nubes(s, t, luz, semilla) * corte + oscuro * (1 - corte)

    borde = c3(paso(-0.8, 0.8, s))
    imagen = cielo * (1 - borde) + suelo * borde
    imagen = imagen + c3(1.5 / (1 + (dist / 12) ** 2.3)) * BLANCO + c3(0.36 * np.exp(-dist / 60)) * COBRE_CLARO + c3(0.14 * np.exp(-dist / 200)) * COBRE
    return revelar(imagen, semilla)


def atardecer() -> str:
    # El sol queda a 735 px a la izquierda del centro: el espejo exacto del de la portada
    return guardar("atardecer-ancho.webp", pintar_atardecer(2560, 720, cumbre(-260, 555, 6000, -735), 63, 1500, 118, 1.0), 84)


def atardecer_movil() -> str:
    return guardar("atardecer-movil.webp", pintar_atardecer(900, 760, cumbre(40, 600, 1900, -212), 63, 420, 78, 0.42), 82)


PIEZAS = {f.__name__: f for f in (ancho, alto, atardecer, atardecer_movil, planeta, luna, roca, titilantes)}


def hacer(nombre: str) -> str:
    return PIEZAS[nombre]()


def main() -> None:
    SALIDA.mkdir(parents=True, exist_ok=True)
    pedidas = [p for p in sys.argv[1:] if p in PIEZAS] or list(PIEZAS)
    with ProcessPoolExecutor(min(6, len(pedidas))) as grupo:
        for nota in grupo.map(hacer, pedidas):
            print(nota)


if __name__ == "__main__":
    main()
