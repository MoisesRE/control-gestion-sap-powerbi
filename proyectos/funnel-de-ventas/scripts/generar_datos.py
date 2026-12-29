"""Genera los CSV simulados del caso Vitarenor (empresa ficticia) en data/.

  python scripts/generar_datos.py                 escribe en data/
  python scripts/generar_datos.py --salida RUTA   escribe en otra carpeta (lo usa el control de repetibilidad)

- Semilla fija y un solo generador aleatorio: dos corridas dan archivos idénticos.
- Cada venta se simula hacia adelante, desde su creación hasta la fecha de corte. Lo que ocurriría después
  del corte no se escribe: por eso hay ventas abiertas.
- Aquí NO se calcula ningún indicador. Los patrones de docs/supuestos.md §7 salen de los parámetros de abajo.
- No lee ningún archivo: todo sale de catalogo.py y de la semilla.
"""
import argparse
import csv
import math
from datetime import date
from pathlib import Path

import numpy as np

import catalogo as cat

SEMILLA = 20261130
DATA = Path(__file__).resolve().parent.parent / "data"


def dia(texto):
    return date.fromisoformat(texto).toordinal()


CORTE, INICIO, SALDO = (dia(cat.PARAMETROS[k]) for k in ("fecha_corte", "inicio_periodo", "inicio_saldo"))
ABIERTAS = "ABCDEF"

# ------------------------------------------------------------------------------------------ parámetros
N_SALDO, N_PERIODO = 60, 340
CRECIMIENTO = 0.35                # al final del periodo se crean 35 % más ventas por día que al inicio

# Desenlace de cada etapa: de cada N ventas que entran, cuántas terminan de cada forma. Se reparten como una baraja
# (se mezcla, se saca una por una y se vuelve a mezclar al agotarla): así la proporción se cumple con pocas ventas.
# «detenida» sigue En proceso sin moverse; «sin_registro» se gana sin anotar más etapas.
DESENLACE = {
    # etapa:         A   B   C   D   E   F
    "avanza":       (67, 69, 38, 38, 40, 42),
    "sin_registro": (2, 3, 0, 0, 0, 0),
    "rechazo":      (10, 9, 4, 4, 4, 3),
    "pausa":        (12, 11, 4, 4, 3, 2),
    "detenida":     (9, 8, 4, 4, 3, 3),
}
# Días hasta cada desenlace: mediana de una lognormal y su dispersión
PLAZO = {
    "A": dict(avanza=31, sin_registro=70, rechazo=88, pausa=86),
    "B": dict(avanza=31, sin_registro=70, rechazo=82, pausa=80),
    "C": dict(avanza=31, rechazo=80, pausa=78),
    "D": dict(avanza=30, rechazo=80, pausa=78),
    "E": dict(avanza=25, rechazo=78, pausa=75),
    "F": dict(avanza=23, rechazo=75, pausa=75),
}
DISPERSION = 0.42
DETENIDA = dict(dias=520, dispersion=0.55, resultado=("rechazo", "pausa", "avanza"), prob=(0.44, 0.44, 0.12))
PAUSA = dict(resultado=("sigue", "vuelve", "rechazo"), prob=(0.80, 0.13, 0.07), vuelve=60, rechazo=170, dispersion=0.45)
DIAS_INICIO = (10, 41)            # de la aprobación al inicio del servicio (G)
DESCANSO_RECHAZO = 120            # días antes de volver a ofrecer lo mismo al mismo cliente

# A quién se le ofrece: peso por segmento y prioridad. Laboratorios concentra la actividad comercial.
PESO_SEGMENTO = {"LAB": 1.00, "DIS": 0.62}
PESO_PRIORIDAD = {"ALT": 2.2, "MED": 1.4, "BAJ": 1.0}
PESO_SERVICIO = {"S01": 1.0, "S02": 1.2, "S03": 1.1, "S04": 1.0, "S05": 1.0, "S06": 1.1, "S07": 1.0, "S08": 0.8, "S09": 1.1, "S10": 0.9}

CARTERA = dict(LAB=28, DIS=7, prob_baja=0.60)              # 35 servicios al inicio
BAJA_GANADO = dict(prob=0.25, dias=(150, 541))             # contratos ganados que terminan

EJECUTIVO_PESO = (0.22, 0.20, 0.18, 0.16, 0.13, 0.11)
MOTIVO_PESO = (0.28, 0.20, 0.22, 0.16, 0.08, 0.06)

# Calidad del registro (§7 y §8): errores a propósito, con su marca técnica
SIN_VALOR = {"PRO": 0.125, "STB": 0.10, "REC": 0.10}                      # parte de cada estado; nunca en aprobadas
SIN_VALOR_ETAPA = {"A": 10, "B": 5, "C": 2, "D": 0.5, "E": 0, "F": 0}     # falta más el valor en las primeras etapas
SIN_RESPONSABLE = {"PRO": 0.10, "STB": 0.06, "APR": 0.02, "REC": 0.05}
N_FUERA_DE_ORDEN, N_FECHA_FUTURA = 16, 4

# La venta que concentra el forecast: valor mensual muy por encima del usual de Almacenamiento y despacho
VENTA_GRANDE = dict(servicio="S05", valor_mensual=350000)


# ------------------------------------------------------------------------------------------ utilidades
def habil(d):
    """Pasa sábado y domingo al lunes. El corte es lunes: ninguna fecha válida se sale del periodo."""
    return d + {5: 2, 6: 1}.get((d - 1) % 7, 0)


def fin_de_mes(d):
    f = date.fromordinal(d)
    return (date(f.year + f.month // 12, f.month % 12 + 1, 1)).toordinal() - 1


def iso(d):
    return "" if d is None else date.fromordinal(int(d)).isoformat()


class Azar:
    """Un único generador: el orden de las llamadas es parte del resultado."""

    def __init__(self, semilla):
        self.g = np.random.default_rng(semilla)
        self.barajas = {}

    def elegir(self, opciones, pesos):
        p = np.array(pesos, dtype=float)
        return opciones[int(self.g.choice(len(opciones), p=p / p.sum()))]

    def desenlace(self, etapa):
        if not self.barajas.get(etapa):
            cartas = [r for r, n in DESENLACE.items() for _ in range(n[ABIERTAS.index(etapa)])]
            self.barajas[etapa] = [cartas[k] for k in self.g.permutation(len(cartas))]
        return self.barajas[etapa].pop()

    def dias(self, mediana, dispersion):
        return max(2, int(round(math.exp(self.g.normal(math.log(mediana), dispersion)))))

    def entre(self, a, b):
        return int(self.g.integers(a, b))

    def ocurre(self, p):
        return bool(self.g.random() < p)


# ------------------------------------------------------------------------------------------ simulación
def trayectoria(az, creada):
    """Recorre una venta desde su creación. Devuelve fechas de etapa y cambios de estado hasta el corte."""
    etapas, estados = {"A": creada}, [(creada, "PRO")]
    i, desde = 0, creada

    def aprobar(d):
        estados.append((d, "APR"))

    while True:
        e = ABIERTAS[i]
        r = az.desenlace(e)
        if r == "detenida":
            d = habil(desde + az.dias(DETENIDA["dias"], DETENIDA["dispersion"]))
            r = az.elegir(DETENIDA["resultado"], DETENIDA["prob"])
        else:
            d = habil(desde + az.dias(PLAZO[e][r], DISPERSION))
        if d > CORTE:
            break
        if r == "avanza" and e != "F":
            i, desde = i + 1, d
            etapas[ABIERTAS[i]] = d
        elif r == "avanza":
            aprobar(d)
            inicio = habil(d + az.entre(*DIAS_INICIO))
            if inicio <= CORTE:
                etapas["G"] = inicio
            break
        elif r == "sin_registro":
            aprobar(d)
            break
        elif r == "rechazo":
            estados.append((d, "REC"))
            break
        else:                                                       # pausa
            estados.append((d, "STB"))
            v = az.elegir(PAUSA["resultado"], PAUSA["prob"])
            if v == "sigue":
                break
            d2 = habil(d + az.dias(PAUSA[v], PAUSA["dispersion"]))
            if d2 > CORTE:
                break
            if v == "rechazo":
                estados.append((d2, "REC"))
                break
            estados.append((d2, "PRO"))                             # vuelve a la misma etapa, sin nueva fecha
            desde = d2
    return etapas, estados


def generar(semilla=SEMILLA):
    az = Azar(semilla)

    # --- Clientes: la prioridad y el contacto se reparten al azar
    prioridades = [p[0] for p in cat.PRIORIDADES for _ in range(p[3])]
    prioridades = [prioridades[k] for k in az.g.permutation(60)]
    contactos = [cat.CONTACTOS[k] for k in az.g.permutation(60)]
    clientes = {}
    for n, (nombre, segmento) in enumerate([(c, "LAB") for c in cat.CLIENTES_LAB] + [(c, "DIS") for c in cat.CLIENTES_DIS]):
        clientes[f"CL-{n + 1:02d}"] = dict(nombre=nombre, segmento=segmento, prioridad=prioridades[n], contacto=contactos[n],
                                          cargo=az.elegir(cat.CARGOS, [1] * len(cat.CARGOS)))
    peso_cliente = {c: PESO_SEGMENTO[x["segmento"]] * PESO_PRIORIDAD[x["prioridad"]] for c, x in clientes.items()}

    ocupado = {}                                                     # (cliente, servicio) -> tramos en que no se puede ofrecer
    contratos = []

    def libre(c, s, d):
        return all(not a <= d <= b for a, b in ocupado.get((c, s), ()))

    def ocupar(c, s, a, b):
        ocupado.setdefault((c, s), []).append((a, b if b is not None else 10 ** 9))

    # --- Cartera inicial: contratos anteriores al periodo; algunos terminan durante los 24 meses
    for segmento in ("LAB", "DIS"):
        grupo = [c for c, x in clientes.items() if x["segmento"] == segmento]
        for _ in range(CARTERA[segmento]):
            c = az.elegir(grupo, [PESO_PRIORIDAD[clientes[k]["prioridad"]] for k in grupo])
            s = az.elegir(*(lambda op: (op, [PESO_SERVICIO[k] for k in op]))([k for k in cat.APLICA[segmento] if libre(c, k, SALDO)]))
            inicio = habil(az.entre(dia("2022-01-03"), dia("2024-06-29")))
            fin = fin_de_mes(az.entre(INICIO + 31, CORTE - 30)) if az.ocurre(CARTERA["prob_baja"]) else None
            contratos.append(dict(cliente=c, servicio=s, oportunidad=None, inicio=inicio, fin=fin))
            ocupar(c, s, inicio, fin)

    # --- Oportunidades, en orden de creación, solo en días hábiles
    def fechas(a, b, n, crecimiento=0.0):
        dias = [d for d in range(a, b + 1) if (d - 1) % 7 < 5]
        p = 1 + crecimiento * np.arange(len(dias)) / (len(dias) - 1)
        return sorted(dias[k] for k in az.g.choice(len(dias), n, p=p / p.sum()))

    ventas = []
    for n, creada in enumerate(fechas(SALDO, INICIO - 1, N_SALDO) + fechas(INICIO, CORTE, N_PERIODO, CRECIMIENTO)):
        op = f"OP-{n + 1:03d}"
        disponibles = {c: [s for s in cat.APLICA[x["segmento"]] if libre(c, s, creada)] for c, x in clientes.items()}
        cs = [c for c in clientes if disponibles[c]]
        c = az.elegir(cs, [peso_cliente[k] for k in cs])
        s = az.elegir(disponibles[c], [PESO_SERVICIO[k] for k in disponibles[c]])
        etapas, estados = trayectoria(az, creada)
        fecha_estado, estado = estados[-1]
        ultima = max(etapas)
        if estado == "APR":
            f = date.fromordinal(fecha_estado)
            inicio = etapas["G"] if "G" in etapas else date(f.year + f.month // 12, f.month % 12 + 1, 1).toordinal()
            fin = None
            if az.ocurre(BAJA_GANADO["prob"]):
                fin = fin_de_mes(inicio + az.entre(*BAJA_GANADO["dias"]))
                fin = fin if fin <= CORTE else None
            if ultima == "F" or inicio > CORTE:                      # vendido y por iniciar: aún no hay contrato
                ocupar(c, s, creada, None)
            else:
                contratos.append(dict(cliente=c, servicio=s, oportunidad=op, inicio=inicio, fin=fin))
                ocupar(c, s, creada, fin)
        elif estado == "REC":
            ocupar(c, s, creada, fecha_estado + DESCANSO_RECHAZO)
        else:
            ocupar(c, s, creada, None)
        minimo, maximo = next((x[4], x[5]) for x in cat.SERVICIOS if x[0] == s)
        valor = int(round(math.exp(az.g.uniform(math.log(minimo), math.log(maximo))) / 100)) * 100
        ejecutivo = az.elegir([e[0] for e in cat.EJECUTIVOS[1:]], EJECUTIVO_PESO)
        motivo = az.elegir([m[0] for m in cat.MOTIVOS], MOTIVO_PESO)
        ventas.append(dict(op=op, cliente=c, servicio=s, creada=creada, etapas=etapas, estados=estados, estado=estado, etapa=ultima,
                           valor=valor, ejecutivo=ejecutivo, motivo=motivo if estado == "REC" else None,
                           sin_valor=False, sin_responsable=False, fuera_de_orden=False, fecha_futura=False))

    # --- La venta grande: una vigente en E (si no hay, en D) del servicio elegido
    def vigente(v):
        return v["estado"] == "PRO" and CORTE - max(v["etapas"].values()) <= cat.PARAMETROS["umbral_dias"]

    candidatas = [v for e in "ED" for v in ventas if vigente(v) and v["etapa"] == e and v["servicio"] == VENTA_GRANDE["servicio"]]
    if not candidatas:
        raise SystemExit("No hay una venta vigente en D o E del servicio elegido para la venta grande: ajustar los parámetros.")
    grande = candidatas[0]
    grande["valor"] = VENTA_GRANDE["valor_mensual"]

    # --- Ventas sin valor y sin responsable: una cuota de cada estado, elegida al azar
    for campo, marca, cuota, peso in (("valor", "sin_valor", SIN_VALOR, SIN_VALOR_ETAPA), ("ejecutivo", "sin_responsable", SIN_RESPONSABLE, {})):
        for estado, parte in cuota.items():
            grupo = [v for v in ventas if v["estado"] == estado and v is not grande]
            p = np.array([peso.get(v["etapa"], 1) for v in grupo], dtype=float)
            for k in sorted(az.g.choice(len(grupo), round(parte * len(grupo)), replace=False, p=p / p.sum())):
                grupo[k][campo], grupo[k][marca] = None, True

    # --- Errores de fecha: dos etapas seguidas con las fechas cruzadas (entre B y F; A es la creación y G el inicio)
    posibles = [v for v in ventas if v is not grande and sum(e in "BCDEF" for e in v["etapas"]) >= 2]
    for k in sorted(az.g.choice(len(posibles), N_FUERA_DE_ORDEN, replace=False)):
        v = posibles[k]
        pares = [(a, b) for a, b in zip("BCDE", "CDEF") if b in v["etapas"]]
        a, b = pares[az.entre(0, len(pares))]
        v["etapas"][a], v["etapas"][b] = v["etapas"][b], v["etapas"][a]
        v["fuera_de_orden"] = True
    # --- Fecha prevista escrita como si ya hubiera ocurrido: queda después del corte y no se usa
    posibles = [v for v in ventas if v is not grande and v["estado"] == "PRO" and v["etapa"] in "ABCD" and not v["fuera_de_orden"]]
    for k in sorted(az.g.choice(len(posibles), N_FECHA_FUTURA, replace=False)):
        v = posibles[k]
        v["etapas"][ABIERTAS[ABIERTAS.index(v["etapa"]) + 1]] = habil(CORTE + az.entre(7, 50))
        v["fecha_futura"] = True

    return clientes, contratos, ventas


# ------------------------------------------------------------------------------------------ archivos
def guardar(carpeta, nombre, columnas, filas):
    with open(carpeta / f"{nombre}.csv", "w", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(f, lineterminator="\r\n")
        w.writerow(columnas)
        w.writerows(["" if x is None else x for x in fila] for fila in filas)
    print(f"  {nombre}.csv: {len(filas)} filas")


def escribir(carpeta, clientes, contratos, ventas):
    carpeta.mkdir(parents=True, exist_ok=True)
    g = lambda *a: guardar(carpeta, *a)
    g("parametros", list(cat.PARAMETROS), [list(cat.PARAMETROS.values())])
    g("etapas", ["codigo", "nombre", "probabilidad", "orden"], cat.ETAPAS)
    g("estados", ["codigo", "nombre", "peso", "orden"], cat.ESTADOS)
    g("segmentos", ["codigo", "nombre", "orden"], cat.SEGMENTOS)
    g("servicios", ["codigo", "nombre", "valor_minimo", "valor_maximo", "orden"],
      [(s[0], s[1], s[4], s[5], n + 1) for n, s in enumerate(cat.SERVICIOS)])
    g("servicio_segmento", ["servicio", "segmento", "aplica"], [(s[0], seg, s[2 + k]) for s in cat.SERVICIOS for k, seg in enumerate(("LAB", "DIS"))])
    g("prioridades", ["codigo", "nombre", "peso", "orden"], [(p[0], p[1], p[2], n + 1) for n, p in enumerate(cat.PRIORIDADES)])
    g("motivos_perdida", ["codigo", "nombre", "orden"], [(*m, n + 1) for n, m in enumerate(cat.MOTIVOS)])
    g("metas_cartera", ["codigo", "nombre", "meta", "orden"], [(*m, n + 1) for n, m in enumerate(cat.METAS)])
    g("ejecutivos", ["codigo", "nombre"], cat.EJECUTIVOS)
    g("clientes", ["codigo", "nombre", "segmento", "prioridad", "contacto", "contacto_cargo"],
      [(c, x["nombre"], x["segmento"], x["prioridad"], x["contacto"], x["cargo"]) for c, x in clientes.items()])
    g("oportunidades", ["codigo", "cliente", "servicio", "ejecutivo", "fecha_creacion", "valor_mensual", "estado", "etapa", "motivo_perdida",
                       "marca_sin_valor", "marca_sin_responsable", "marca_fuera_de_orden", "marca_fecha_futura"],
      [(v["op"], v["cliente"], v["servicio"], v["ejecutivo"], iso(v["creada"]), v["valor"], v["estado"], v["etapa"], v["motivo"],
        int(v["sin_valor"]), int(v["sin_responsable"]), int(v["fuera_de_orden"]), int(v["fecha_futura"])) for v in ventas])
    g("movimientos_etapa", ["oportunidad", "etapa", "fecha"], [(v["op"], e, iso(v["etapas"][e])) for v in ventas for e in sorted(v["etapas"])])
    g("cambios_estado", ["oportunidad", "fecha", "estado"], [(v["op"], iso(d), e) for v in ventas for d, e in v["estados"]])
    orden = sorted(contratos, key=lambda k: (k["inicio"], k["cliente"], k["servicio"]))
    g("contratos", ["codigo", "cliente", "servicio", "oportunidad", "fecha_inicio", "fecha_fin"],
      [(f"CT-{n + 1:03d}", k["cliente"], k["servicio"], k["oportunidad"], iso(k["inicio"]), iso(k["fin"])) for n, k in enumerate(orden)])


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--salida", type=Path, default=DATA, help="carpeta de destino (por defecto, data/)")
    escribir(ap.parse_args().salida, *generar())


if __name__ == "__main__":
    main()
