"""Segundo camino de cálculo: rehace las cifras de control en Python, solo desde los CSV.

  python scripts/recalcular.py                 muestra las cifras de data/
  python scripts/recalcular.py --datos RUTA    lee los CSV de otra carpeta

No usa la base ni el generador. scripts/ejecutar_todo.py compara estas cifras con las de SQL (audit.vw_CifraControl).
Las reglas son las de docs/supuestos.md; el nombre de cada cifra es el mismo en los dos caminos.
"""
import argparse
import csv
from collections import Counter, defaultdict
from datetime import date
from pathlib import Path
from statistics import median

DATA = Path(__file__).resolve().parent.parent / "data"


def leer(carpeta, nombre):
    with open(Path(carpeta) / f"{nombre}.csv", encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def fin_mes(anio, mes):
    """Último día de un mes; acepta meses fuera de 1 a 12."""
    k = anio * 12 + mes                       # primer día del mes siguiente
    return date.fromordinal(date(k // 12, k % 12 + 1, 1).toordinal() - 1)


def mas_meses(d, n):
    return fin_mes(d.year, d.month + n)


class Funnel:
    def __init__(self, carpeta=DATA):
        f = date.fromisoformat
        p = leer(carpeta, "parametros")[0]
        self.corte, self.inicio = f(p["fecha_corte"]), f(p["inicio_periodo"])
        self.umbral, self.plazo = int(p["umbral_dias"]), int(p["plazo_meses"])
        self.minima, self.min_aprobadas = int(p["muestra_minima"]), int(p["minimo_aprobadas"])
        self.cob_alta, self.cob_baja = float(p["cobertura_alta"]), float(p["cobertura_baja"])
        self.p = {e["codigo"]: float(e["probabilidad"]) for e in leer(carpeta, "etapas")}
        self.abiertas = [e for e in self.p if e != "G"]
        self.clientes = {c["codigo"]: c for c in leer(carpeta, "clientes")}
        self.peso = {x["codigo"]: int(x["peso"]) for x in leer(carpeta, "prioridades")}
        self.aplica = defaultdict(list)
        for x in leer(carpeta, "servicio_segmento"):
            if x["aplica"] == "1":
                self.aplica[x["segmento"]].append(x["servicio"])
        self.ops = {o["codigo"]: o for o in leer(carpeta, "oportunidades")}
        for o in self.ops.values():
            o["creada"], o["V"] = f(o["fecha_creacion"]), 12 * float(o["valor_mensual"] or 0)
            o["mov"], o["est"] = [], []
        for m in leer(carpeta, "movimientos_etapa"):
            self.ops[m["oportunidad"]]["mov"].append((m["etapa"], f(m["fecha"])))
        for m in leer(carpeta, "cambios_estado"):
            self.ops[m["oportunidad"]]["est"].append((f(m["fecha"]), m["estado"]))
        self.contratos = [(k["cliente"], k["servicio"], k["oportunidad"], f(k["fecha_inicio"]), f(k["fecha_fin"]) if k["fecha_fin"] else None)
                          for k in leer(carpeta, "contratos")]
        self.fotos = []
        d = fin_mes(self.inicio.year, self.inicio.month)
        while d <= self.corte:
            self.fotos.append(d)
            d = mas_meses(d, 1)
        self.medir_conversion()

    def ver(self, o, d):
        """Cómo se veía una venta en la fecha d: estado, etapa y días sin mover. None si aún no existía."""
        if o["creada"] > d:
            return None
        previos = [(e, x) for e, x in o["mov"] if x <= d]
        return max(x for x in o["est"] if x[0] <= d)[1], max(e for e, _ in previos), (d - max(x for _, x in previos)).days

    def aprobada_entre(self, o, a, b):
        return any(e == "APR" and a < d <= b for d, e in o["est"])

    def medir_conversion(self):
        casos = {e: [] for e in self.abiertas}
        for foto in self.fotos:
            limite = mas_meses(foto, self.plazo)
            if limite > self.corte:
                continue
            for cod, o in self.ops.items():
                v = self.ver(o, foto)
                if v and v[0] == "PRO" and v[2] <= self.umbral:
                    casos[v[1]].append((cod, self.aprobada_entre(o, foto, limite)))
        self.casos, self.grupo, self.c = casos, {}, {}
        # Desde F hacia atrás: si un tramo no llega a la muestra mínima, se une a la etapa anterior
        hasta = len(self.abiertas) - 1
        while hasta >= 0:
            desde = hasta
            while desde > 0 and len({c for e in self.abiertas[desde:hasta + 1] for c, _ in casos[e]}) < self.minima:
                desde -= 1
            tramo = self.abiertas[desde:hasta + 1]
            junto = [r for e in tramo for _, r in casos[e]]
            for e in tramo:
                self.grupo[e], self.c[e] = tramo[0] + (f"-{tramo[-1]}" if len(tramo) > 1 else ""), sum(junto) / len(junto)
            hasta = desde - 1

    def forecast(self, d):
        """Filas (código, V, etapa, vigente, declarado, creíble) de las ventas En proceso en la fecha d."""
        filas = []
        for cod, o in self.ops.items():
            v = self.ver(o, d)
            if v and v[0] == "PRO":
                vig = v[2] <= self.umbral
                filas.append((cod, o["V"], v[1], vig, o["V"] * self.p[v[1]], o["V"] * self.c[v[1]] if vig else 0.0))
        return filas

    def activos(self, d):
        """Pares cliente-servicio activos al cierre del mes d."""
        return {(c, s) for c, s, _, a, b in self.contratos if a <= d and (b is None or b >= d)}

    def cifras(self):
        r, ops, corte = {}, self.ops, self.corte
        # --- Forecast
        f = self.forecast(corte)
        vig, est = [x for x in f if x[3]], [x for x in f if not x[3]]
        declarado, creible = sum(x[4] for x in f), sum(x[5] for x in f)
        r["forecast_declarado"] = declarado
        r["forecast_estancado"] = -sum(x[4] for x in est)
        r["forecast_ajuste"] = sum(x[5] - x[4] for x in vig)
        r["forecast_creible"] = creible
        r["faltante"] = declarado - creible
        r["creible_sobre_declarado"] = creible / declarado
        mayor_d, mayor_c = max(f, key=lambda x: x[4]), max(f, key=lambda x: x[5])
        r["mayor_venta_numero"] = int(mayor_c[0][3:])
        r["mayor_venta_valor_anual"] = mayor_c[1]
        r["mayor_venta_declarado"], r["mayor_venta_creible"] = mayor_c[4], mayor_c[5]
        r["concentracion_declarado"], r["concentracion_creible"] = mayor_d[4] / declarado, mayor_c[5] / creible
        r["estres_declarado"], r["estres_creible"] = declarado - mayor_c[4], creible - mayor_c[5]
        r["estres_caida_declarado"], r["estres_caida_creible"] = mayor_c[4] / declarado, mayor_c[5] / creible
        # --- Estados y riesgo
        n = Counter(self.ver(o, corte)[0] for o in ops.values())
        r["ventas_total"] = len(ops)
        for k, e in (("en_proceso", "PRO"), ("stand_by", "STB"), ("aprobadas", "APR"), ("rechazadas", "REC")):
            r[f"ventas_{k}"] = n[e]
        r["ventas_vigentes"], r["ventas_estancadas"] = len(vig), len(est)
        r["pct_estancadas"] = len(est) / len(f)
        r["ventas_sin_valor"] = sum(x[1] == 0 for x in f)
        r["pct_sin_valor"] = r["ventas_sin_valor"] / len(f)
        sin = [x for x in f if not ops[x[0]]["ejecutivo"]]
        r["ventas_sin_responsable"], r["pct_sin_responsable"] = len(sin), len(sin) / len(f)
        r["sin_responsable_declarado"], r["sin_responsable_creible"] = sum(x[4] for x in sin), sum(x[5] for x in sin)
        r["aprobado_valor_anual"] = sum(o["V"] for o in ops.values() if o["estado"] == "APR")
        anterior = mas_meses(corte, -self.plazo)
        r["aprobado_valor_anual_12m"] = sum(o["V"] for o in ops.values() if self.aprobada_entre(o, anterior, corte))
        r["tasa_cierre"] = n["APR"] / (n["APR"] + n["REC"])
        r["tasa_cierre_con_pausadas"] = n["APR"] / (n["APR"] + n["REC"] + n["STB"])
        r["pct_stand_by"] = n["STB"] / len(ops)
        # --- Funnel: llegadas, conversión entre etapas, mediana de días y conversión observada
        reg = {c: sorted((e, d) for e, d in o["mov"] if d <= corte) for c, o in ops.items()}
        fuera_pares, fuera_ops, dias = 0, set(), defaultdict(list)
        for c, m in reg.items():
            for (e, d), (_, d2) in zip(m, m[1:]):
                if d2 < d:
                    fuera_pares += 1
                    fuera_ops.add(c)
                else:
                    dias[e].append((d2 - d).days)
        for e in self.p:
            llegaron = [c for c, m in reg.items() if any(x == e for x, _ in m)]
            r[f"llegaron_{e}"] = len(llegaron)
            if e != "G":
                r[f"conversion_etapa_{e}"] = sum(reg[c][-1][0] > e for c in llegaron) / len(llegaron)
                r[f"dias_mediana_{e}"] = float(median(dias[e]))
        for e in self.abiertas:
            r[f"observada_ventas_{e}"] = len({c for c, _ in self.casos[e]})
            r[f"observada_casos_{e}"] = len(self.casos[e])
            r[f"observada_convertidos_{e}"] = sum(x for _, x in self.casos[e])
            r[f"observada_tasa_{e}"] = self.c[e]
        r["pares_fuera_de_orden"], r["ventas_fuera_de_orden"] = fuera_pares, len(fuera_ops)
        r["pct_fuera_de_orden"] = len(fuera_ops) / len(ops)
        r["fechas_despues_del_corte"] = sum(d > corte for o in ops.values() for _, d in o["mov"])
        ab = sum(o["estado"] == "APR" and reg[c][-1][0] in "AB" for c, o in ops.items())
        r["aprobadas_sin_avance"], r["pct_aprobadas_sin_avance"] = ab, ab / n["APR"]
        # --- Cartera
        act = self.activos(corte)
        for alcance, seg in (("", None), ("_LAB", "LAB"), ("_DIS", "DIS")):
            cs = [c for c, x in self.clientes.items() if seg in (None, x["segmento"])]
            por = [sum((c, s) in act for s in self.aplica[self.clientes[c]["segmento"]]) for c in cs]
            aplicables = sum(len(self.aplica[self.clientes[c]["segmento"]]) for c in cs)
            r[f"clientes_cartera{alcance}"], r[f"clientes_activos{alcance}"] = len(cs), sum(x > 0 for x in por)
            r[f"servicios_brindados{alcance}"], r[f"servicios_aplicables{alcance}"] = sum(por), aplicables
            r[f"brecha{alcance}"] = aplicables - sum(por)
            r[f"servicios_por_cliente{alcance}"] = sum(por) / sum(x > 0 for x in por)
            r[f"cobertura{alcance}"] = sum(por) / aplicables
            r[f"multiservicio{alcance}"] = sum(x >= 2 for x in por) / len(cs)
            r[f"tres_o_mas{alcance}"] = sum(x >= 3 for x in por) / len(cs)
        r["servicios_brindados_inicio"] = len(self.activos(self.fotos[0]))
        r["puntaje_total"] = sum((len(self.aplica[x["segmento"]]) - sum((c, s) in act for s in self.aplica[x["segmento"]])) * self.peso[x["prioridad"]]
                                 for c, x in self.clientes.items())
        for nivel, cumple in (("alta", lambda k: k < self.cob_alta), ("media", lambda k: self.cob_alta <= k <= self.cob_baja), ("baja", lambda k: k > self.cob_baja)):
            r[f"clientes_oportunidad_{nivel}"] = sum(cumple(sum((c, s) in act for s in self.aplica[x["segmento"]]) / len(self.aplica[x["segmento"]]))
                                                    for c, x in self.clientes.items())
        # --- Potencial de cartera
        tipico = {}
        for s in {o["servicio"] for o in ops.values()}:
            aprobadas = [o["V"] for o in ops.values() if o["servicio"] == s and o["estado"] == "APR" and o["V"]]
            tipico[s] = median(aprobadas if len(aprobadas) >= self.min_aprobadas else [o["V"] for o in ops.values() if o["servicio"] == s and o["V"]])
        en_funnel = {(o["cliente"], o["servicio"]) for o in ops.values() if o["estado"] in ("PRO", "STB")}
        con_contrato = {k[2] for k in self.contratos}
        por_iniciar = {(o["cliente"], o["servicio"]) for c, o in ops.items() if o["estado"] == "APR" and c not in con_contrato}
        pot = [tipico[s] * self.c["A"] for c in sorted({c for c, _ in act}) for s in self.aplica[self.clientes[c]["segmento"]]
               if (c, s) not in act | en_funnel | por_iniciar]
        r["potencial_combinaciones"], r["potencial_cartera"] = len(pot), sum(pot)
        r["potencial_sobre_faltante"] = sum(pot) / r["faltante"]
        # --- Contraste histórico: la foto de hace 12 meses frente a lo que se aprobó después
        h = self.forecast(anterior)
        r["historico_ventas"] = len(h)
        r["historico_declarado"], r["historico_creible"] = sum(x[4] for x in h), sum(x[5] for x in h)
        r["historico_aprobado"] = sum(x[1] for x in h if self.aprobada_entre(ops[x[0]], anterior, corte))
        return r


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--datos", type=Path, default=DATA)
    for k, v in Funnel(ap.parse_args().datos).cifras().items():
        print(f"{k:32s} {v:>18,.4f}" if isinstance(v, float) else f"{k:32s} {v:>18,}")
