"""Genera los CSV sintéticos de Grupo Qori Valle (caso ficticio) en data/.

- Semilla fija: dos ejecuciones producen archivos idénticos.
- Los hechos base (resultados, capital de trabajo, operación) se simulan de forma
  encadenada: producción y ventas mueven el inventario, el inventario determina el
  costo de ventas, y ventas y compras mueven las cuentas por cobrar y por pagar.
- Los KPI NO se calculan aquí: los calcula SQL desde estos hechos.
Uso: python scripts/generar_datos.py
"""
import csv
from datetime import date
from decimal import Decimal
from pathlib import Path

import numpy as np

import catalogo as cat

SEMILLA = 20261227
DATA = Path(__file__).resolve().parent.parent / "data"
MESES = [date(a, m, 1) for a in (2025, 2026) for m in range(1, 13)]
N = len(MESES)
rng = np.random.default_rng(SEMILLA)


# --------------------------------------------------------------------- utilidades
def r2(x):
    """Redondea a céntimos con Decimal para que las sumas cuadren exactas."""
    return Decimal(str(x)).quantize(Decimal("0.01"))


def guardar(nombre, columnas, filas):
    DATA.mkdir(exist_ok=True)
    with open(DATA / f"{nombre}.csv", "w", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(f, lineterminator="\r\n")
        w.writerow(columnas)
        w.writerows(filas)
    print(f"  {nombre}.csv: {len(filas)} filas")


def ruta(v0, v1, v2):
    """Trayectoria lineal por tramos: enero 2025 → diciembre 2025 → diciembre 2026."""
    return np.concatenate([np.linspace(v0, v1, 12), v1 + (v2 - v1) * np.arange(1, 13) / 12])


def ajustar(serie, cambios):
    s = np.array(serie, dtype=float)
    for i, delta in cambios.items():
        s[i] += delta
    return s


def ruido(desv, n=N):
    return np.clip(rng.normal(0, desv, n), -2 * desv, 2 * desv)


def repartir(total, pesos):
    """Reparte un total entero entre meses según pesos, sin perder unidades."""
    p = np.array(pesos, dtype=float) / np.sum(pesos)
    acum = np.round(np.cumsum(p) * total).astype(int)
    return np.diff(np.concatenate([[0], acum]))


def norm(lista):
    a = np.array(lista, dtype=float)
    return a / a.mean()


# --------------------------------------------------------------------- parámetros
# Índices de mes: 0 = ene-25 … 11 = dic-25, 12 = ene-26 … 23 = dic-26
ESTAC = {  # estacionalidad de la venta (promedio 1)
    "ALI": norm([.94, .92, 1.00, .98, 1.00, 1.00, 1.07, 1.00, .98, 1.00, 1.03, 1.08]),
    "BEB": norm([1.22, 1.20, 1.12, .98, .88, .82, .85, .88, .94, 1.00, 1.05, 1.16]),
    "HOG": norm([.97, .95, 1.02, .98, 1.00, .98, 1.02, 1.00, .98, 1.00, 1.02, 1.08]),
}
P = {
    "ALI": dict(
        v24=452e6, g25=.045, g26=[.075, .078, .080, .083, .086, .088, .088, .090, .092, .094, .094, .094], gp=(.060, .070),
        precio=62.0, kg=12.0, dias_inv=ruta(39, 37, 34), cob=ruta(46, 44, 41), pago=ruta(51, 53, 57),
        venc=ruta(.092, .083, .070), mat=33.3, ind=5.3, hh_caja=ruta(8.3, 8.7, 9.3), merma=ruta(.0300, .0270, .0225),
        insumo=[0, 0, .005, .010, .020, .030, .038, .045, .048, .048, .045, .042, .038, .034, .028, .024, .020, .016, .014, .012, .010, .010, .008, .008],
        cap=905000, oee=ruta(.735, .752, .785), kwh=ruta(212, 206, 192), agua=ruta(1.66, 1.60, 1.46), rec=ruta(.62, .68, .76),
        mbp=(.327, .327), op=(.127, .060, .024), dev=(.018, .004), nuevos=ruta(.050, .072, .110), canal=ruta(.055, .072, .098),
        expo=ruta(.060, .068, .076), mexp=ruta(.270, .275, .292), top=ruta(.415, .402, .382), cuota=ruta(.1700, .1728, .1785)),
    "BEB": dict(
        v24=288e6, g25=.068, g26=[-.030, -.035, -.010, .030, .055, .070, .085, .095, .100, .100, .102, .105], gp=(.075, .080),
        precio=24.0, kg=12.0, dias_inv=ajustar(ruta(26, 25, 25), {10: -2, 11: -6, 12: -8, 13: -8, 14: -6, 15: -3}), cob=ruta(36, 35, 34), pago=ruta(49, 51, 54),
        venc=ruta(.072, .068, .063), mat=10.1, ind=2.35, hh_caja=ajustar(ruta(13.6, 13.9, 15.0), {12: -1.5, 13: -1.6, 14: -1.2, 15: -.6}), merma=ajustar(ruta(.0240, .0230, .0205), {12: .010, 13: .011, 14: .007, 15: .003}),
        insumo=[0, 0, 0, .005, .005, .010, .010, .012, .015, .015, .018, .020, .022, .022, .022, .020, .018, .018, .016, .016, .015, .015, .015, .015],
        cap=1560000, oee=ajustar(ruta(.712, .715, .772), {11: -.025, 12: -.075, 13: -.080, 14: -.055, 15: -.025}), kwh=ajustar(ruta(97, 95, 89), {12: 6, 13: 6, 14: 4}), agua=ajustar(ruta(2.62, 2.55, 2.32), {12: .15, 13: .15}), rec=ruta(.66, .70, .77),
        mbp=(.385, .388), op=(.140, .075, .022), dev=(.012, .012), nuevos=ruta(.058, .064, .074), canal=ruta(.050, .064, .088),
        expo=ruta(.015, .017, .022), mexp=ruta(.300, .305, .310), top=ruta(.332, .330, .322), cuota=ajustar(ruta(.1165, .1170, .1190), {12: -.008, 13: -.009, 14: -.007, 15: -.003})),
    "HOG": dict(
        v24=196e6, g25=.034, g26=[.045, .045, .042, .040, .036, .032, .030, .030, .032, .036, .040, .042], gp=(.070, .075),
        precio=48.0, kg=10.0, dias_inv=ajustar(ruta(48, 53, 57), {15: 3, 16: 5, 17: 6, 18: 6, 19: 5, 20: 3}), cob=ajustar(ruta(55, 60, 64), {15: 2, 16: 4, 17: 5, 18: 5, 19: 4, 20: 2}), pago=ruta(54, 55, 56),
        venc=ajustar(ruta(.130, .160, .172), {15: .010, 16: .018, 17: .022, 18: .020, 19: .012}), mat=24.0, ind=3.9, hh_caja=ruta(9.8, 9.7, 10.1), merma=ruta(.0215, .0210, .0200),
        insumo=[0, 0, 0, .005, .010, .010, .015, .015, .020, .020, .020, .020, .022, .022, .025, .025, .025, .025, .022, .022, .020, .020, .020, .020],
        cap=575000, oee=ruta(.690, .694, .715), kwh=ruta(142, 140, 134), agua=ruta(1.22, 1.20, 1.13), rec=ruta(.54, .58, .64),
        mbp=(.358, .358), op=(.135, .058, .026), dev=(.022, .020), nuevos=ruta(.040, .046, .052), canal=ruta(.060, .072, .090),
        expo=ruta(.030, .031, .034), mexp=ruta(.255, .250, .248), top=ruta(.470, .468, .462), cuota=ruta(.1325, .1310, .1285)),
}
COR_GASTO = (24.6e6, 25.8e6)     # gasto administrativo corporativo presupuestado por año
COR_DEV = (.020, .006)
TARIFA_HH = ruta(22.0, 22.6, 23.6)
TARIFA_KWH = ruta(.335, .342, .350)


# --------------------------------------------------------------------- hechos base
def simular_base():
    res, ape, his, kt, ope = [], [], [], [], []
    ventas_real, gasto_real = {}, {}
    for u in cat.NEG:
        p, est = P[u], ESTAC[u]
        v24 = p["v24"] / 12 * est * (1 + ruido(.012, 12))
        g = np.concatenate([p["g25"] * np.linspace(.85, 1.15, 12), np.array(p["g26"])])
        base25 = p["v24"] / 12 * est * (1 + g[:12])
        v = np.concatenate([base25, base25 * (1 + g[12:])]) * (1 + ruido(.014))
        precio = p["precio"] * (1.028 ** (np.arange(N) / 12))
        cajas = np.round(v / precio).astype(int)
        ventas = [r2(c * round(float(x), 4)) for c, x in zip(cajas, precio)]
        vf = np.array([float(x) for x in ventas])
        ventas_real[u] = vf
        for i in range(12):
            his.append((date(2024, i + 1, 1), u, r2(v24[i])))

        # Presupuesto: crecimiento sobre el año anterior real y margen con costo fijo estacional
        pv = np.concatenate([v24.sum() * (1 + p["gp"][0]) / 12 * est, vf[:12].sum() * (1 + p["gp"][1]) / 12 * est])
        mbp = np.array([p["mbp"][i // 12] + .05 * (est[i % 12] - 1) for i in range(N)])
        pcosto = pv * (1 - mbp)
        medio = np.repeat([pv[:12].mean(), pv[12:].mean()], 12)
        gp = [pct * (fijo * medio + (1 - fijo) * pv) for pct, fijo in zip(p["op"], (.45, .20, .90))]

        # Operación: la producción repone la cobertura de inventario objetivo
        venta_media = np.array([cajas[max(0, i - 1):i + 2].mean() for i in range(N)])
        inv_obj = np.round(p["dias_inv"] / 30 * venta_media * (1 + ruido(.015))).astype(int)
        inv_cj = int(round(p["dias_inv"][0] / 30 * venta_media[0] * 1.01))
        cu0 = p["mat"] + p["ind"] + 22 / p["hh_caja"][0] + p["kg"] * p["kwh"][0] / 1000 * .335
        inv_val = r2(inv_cj * cu0)
        cxc = r2(p["cob"][0] / 30 * vf[0] * 1.02)
        cxp = r2(p["pago"][0] / 30 * vf[0] * .66)
        nr = {k: ruido(d) for k, d in dict(oee=.008, hh=.010, merma=.03, kwh=.012, agua=.015, rec=.015, mat=.004, ind=.012,
                                          cob=.012, pago=.012, venc=.03, nuevos=.03, canal=.03, expo=.04, mexp=.015, top=.010, cuota=.006).items()}
        er_fc = ruido(1.0) * np.where(np.arange(N) < 12, .085, .062) + (np.isin(np.arange(N), [12, 13, 14]) * .09 if u == "BEB" else 0)
        dev = [np.array([p["dev"][i // 12] for i in range(N)]) + ruido(s) for s in (.026, .030, .015)]
        if u == "BEB":                       # fletes urgentes por falta de producto
            dev[1] = ajustar(dev[1], {11: .05, 12: .13, 13: .15, 14: .12, 15: .07, 16: .03})
        g_u = np.zeros(N)
        for i, mes in enumerate(MESES):
            vend = int(cajas[i])
            prod = max(int(inv_obj[i]) - inv_cj + vend, int(.45 * p["cap"]))
            cap = p["cap"] if not (u == "BEB" and i >= 20) else int(p["cap"] * 1.08)   # nueva línea desde setiembre de 2026
            ton = r2(prod * p["kg"] / 1000)
            tasa_m = p["merma"][i] * (1 + nr["merma"][i])
            merma = r2(float(ton) * tasa_m / (1 - tasa_m))
            hh = r2(prod / (p["hh_caja"][i] * (1 + nr["hh"][i])))
            estandar = cap / (624 * .85)     # cajas por hora a ritmo ideal
            h_std = r2(prod / estandar)
            h_plan = r2(float(h_std) / (p["oee"][i] * (1 + nr["oee"][i])))
            kwh = r2(float(ton) * p["kwh"][i] * (1 + nr["kwh"][i]))
            agua = r2(float(ton) * p["agua"][i] * (1 + nr["agua"][i]))
            residuos = r2(float(merma) * .80 + float(ton) * .008)
            recic = r2(float(residuos) * p["rec"][i] * (1 + nr["rec"][i]))
            infl = 1.022 ** (i / 12)
            c_mat = r2(prod * p["mat"] * infl * (1 + p["insumo"][i] + nr["mat"][i]) * (1 - .024) / (1 - tasa_m))
            c_mo = r2(float(hh) * TARIFA_HH[i])
            c_en = r2(float(kwh) * TARIFA_KWH[i])
            c_ind = r2(p["ind"] * infl * (1 + nr["ind"][i]) * (.65 * p["v24"] * 1.05 / 12 / p["precio"] + .35 * prod))
            c_prod = c_mat + c_mo + c_en + c_ind
            cu = (inv_val + c_prod) / (inv_cj + prod)
            costo = r2(vend * cu)
            inv_fin_cj, inv_fin = inv_cj + prod - vend, inv_val + c_prod - costo
            ope.append((mes, u, inv_cj, prod, vend, inv_fin_cj, cap, ton, merma, hh, h_std, h_plan, c_mat, c_mo, c_en, c_ind,
                        kwh, agua, residuos, recic))
            cxc_f = r2(p["cob"][i] * (1 + nr["cob"][i]) / 30 * vf[i])
            venc = r2(float(cxc_f) * p["venc"][i] * (1 + nr["venc"][i]))
            cxp_f = r2(p["pago"][i] * (1 + nr["pago"][i]) / 30 * float(costo))
            compras = r2(float(c_mat) + float(c_en) + .6 * float(c_ind))
            kt.append((mes, u, cxc, ventas[i], cxc + ventas[i] - cxc_f, cxc_f, venc,
                       inv_val, c_prod, costo, inv_fin, cxp, compras, cxp + compras - cxp_f, cxp_f))
            gastos = [r2(gp[k][i] * (1 + dev[k][i])) for k in range(3)]
            g_u[i] = float(sum(gastos))
            res.append((mes, u, "REAL", ventas[i], costo, *gastos))
            res.append((mes, u, "PPTO", r2(pv[i]), r2(pcosto[i]), *[r2(gp[k][i]) for k in range(3)]))
            vexp = r2(vf[i] * p["expo"][i] * (1 + nr["expo"][i]))
            cexp = r2(float(vexp) * (1 - p["mexp"][i] * (1 + nr["mexp"][i])))
            ape.append((mes, u, r2(vf[i] * p["nuevos"][i] * (1 + nr["nuevos"][i])), r2(vf[i] * p["canal"][i] * (1 + nr["canal"][i])),
                        vexp, cexp, r2(vf[i] * p["top"][i] * (1 + nr["top"][i])), r2(vf[i] * (1 + er_fc[i])),
                        r2((vf[i] - float(vexp)) / (p["cuota"][i] * (1 + nr["cuota"][i])))))
            inv_cj, inv_val, cxc, cxp = inv_fin_cj, inv_fin, cxc_f, cxp_f
        gasto_real[u] = g_u
    dc = ruido(.022)
    for i, mes in enumerate(MESES):
        gpc = COR_GASTO[i // 12] / 12 * (1.10 if i % 12 in (6, 11) else .98)      # gratificaciones de julio y diciembre
        res.append((mes, "COR", "REAL", r2(0), r2(0), r2(0), r2(0), r2(gpc * (1 + COR_DEV[i // 12] + dc[i]))))
        res.append((mes, "COR", "PPTO", r2(0), r2(0), r2(0), r2(0), r2(gpc)))
    orden = {u[0]: u[3] for u in cat.UNIDADES}
    for t in (res, ape, kt, ope):
        t.sort(key=lambda f: (f[0], orden[f[1]]))
    his.sort(key=lambda f: (f[0], orden[f[1]]))
    guardar("resultados", ["mes", "unidad", "escenario", "ventas_netas", "costo_ventas", "gasto_ventas", "gasto_distribucion", "gasto_administrativo"], res)
    guardar("ventas_apertura", ["mes", "unidad", "ventas_productos_nuevos", "ventas_canales_nuevos", "ventas_exportacion", "costo_exportacion",
                               "ventas_top10", "forecast_ventas", "mercado_nacional"], ape)
    guardar("ventas_historicas", ["mes", "unidad", "ventas_netas"], his)
    guardar("capital_trabajo", ["mes", "unidad", "cxc_inicial", "ventas_credito", "cobranzas", "cxc_final", "cxc_vencida", "inventario_inicial",
                               "costo_produccion", "costo_ventas", "inventario_final", "cxp_inicial", "compras", "pagos", "cxp_final"], kt)
    guardar("operacion", ["mes", "unidad", "inventario_inicial_cajas", "produccion_cajas", "ventas_cajas", "inventario_final_cajas", "capacidad_cajas",
                         "produccion_ton", "merma_ton", "horas_hombre", "horas_estandar", "horas_planificadas", "costo_materiales", "costo_mano_obra",
                         "costo_energia", "costo_indirecto", "energia_kwh", "agua_m3", "residuos_ton", "residuos_reciclados_ton"], ope)


# --------------------------------------------------------------------- KPI medidos fuera de los sistemas base
COLAB = {"ALI": 900, "BEB": 820, "HOG": 480, "COR": 210}
PEDIDOS = {"ALI": 14500, "BEB": 17800, "HOG": 8200}
Q1_26 = lambda d: {12: d, 13: d, 14: d * .7, 15: d * .3}
# KPI -> unidad -> (denominador típico, ruta del valor, ruido relativo)
RATIOS = {
    "CLI-01": {"ALI": (420, ruta(38, 42, 49), .02), "BEB": (380, ajustar(ruta(40, 40, 43), {14: -9, 17: -5}), .02), "HOG": (300, ruta(32, 33, 35), .02)},
    "CLI-02": {"ALI": (2600, ruta(.860, .880, .905), .004), "BEB": (3100, ajustar(ruta(.850, .855, .862), Q1_26(-.02)), .004), "HOG": (1700, ruta(.820, .800, .775), .005)},
    "CLI-03": {"ALI": (14500, ruta(5.2, 4.7, 3.7), .04), "BEB": (17800, ajustar(ruta(4.8, 4.8, 4.1), Q1_26(4.6)), .04), "HOG": (8200, ruta(5.8, 5.5, 4.8), .04)},
    "CLI-11": {"ALI": (62000, ruta(.585, .635, .700), .002), "BEB": (78000, ruta(.660, .690, .725), .002), "HOG": (54000, ruta(.480, .492, .505), .002)},
    "CLI-12": {"ALI": (12000, ruta(.061, .054, .044), .03), "BEB": (9000, ajustar(ruta(.066, .064, .054), Q1_26(.066)), .03), "HOG": (7000, ruta(.066, .061, .054), .03)},
    "PRO-01": {"ALI": (14500, ruta(.905, .925, .952), .004), "BEB": (17800, ajustar(ruta(.900, .905, .942), Q1_26(-.115)), .004), "HOG": (8200, ruta(.885, .895, .918), .004)},
    "APR-02": {u: (int(COLAB[u] * .25), r, .012) for u, r in dict(ALI=ruta(.82, .89, .95), BEB=ruta(.78, .84, .88), HOG=ruta(.79, .85, .90), COR=ruta(.86, .92, .96)).items()},
    "APR-04": {u: (int(COLAB[u] * .84), r, .004) for u, r in dict(ALI=ruta(.68, .71, .76), BEB=ruta(.66, .66, .68), HOG=ruta(.67, .68, .70), COR=ruta(.72, .75, .79)).items()},
    "APR-06": {u: (COLAB[u] * 200, r, .02) for u, r in dict(ALI=ruta(.0345, .0325, .0290), BEB=ruta(.0400, .0410, .0375), HOG=ruta(.0365, .0355, .0335), COR=ruta(.0215, .0205, .0190)).items()},
}
ESCALA = {"CLI-01": 100, "CLI-03": 1000}
ACCIDENTES = {"ALI": (14, 7), "BEB": (15, 13), "HOG": (8, 6), "COR": (1, 0)}
SUMAS = {  # total real por año y perfil mensual
    "CLI-04": {"ALI": (318, 432), "BEB": (352, 401), "HOG": (187, 162)},
    "APR-01": {"ALI": (17600, 23900), "BEB": (14900, 18200), "HOG": (8700, 10900), "COR": (4700, 5900)},
    "APR-07": {"ALI": (2350000, 4700000), "BEB": (1500000, 2350000), "HOG": (780000, 1150000), "COR": (420000, 900000)},
    "APR-08": {"ALI": (44, 85), "BEB": (28, 47), "HOG": (17, 29), "COR": (11, 25)},
    "APR-09": {"COR": (7, 17)},
}


def toca(frecuencia, i):
    return {"Mensual": True, "Trimestral": i % 3 == 2, "Semestral": i % 6 == 5}[frecuencia]


def simular_medidos():
    frec = {k["codigo"]: k["frecuencia"] for k in cat.INDICADORES}
    filas = []
    for kpi, us in RATIOS.items():
        esc = ESCALA.get(kpi, 1)
        for u, (den, serie, desv) in us.items():
            dens = np.round(den * (1 + ruido(.03))).astype(int)
            val = serie * (1 + ruido(desv))
            for i in range(N):
                if toca(frec[kpi], i):
                    filas.append((MESES[i], kpi, u, round(val[i] / esc * dens[i]) * esc, dens[i]))
    for kpi, us in SUMAS.items():
        for u, totales in us.items():
            for a, total in enumerate(totales):
                pesos = np.linspace(.85, 1.15, 12) * (1 + ruido(.15, 12))
                for m, x in enumerate(repartir(total, pesos)):
                    filas.append((MESES[a * 12 + m], kpi, u, int(x), ""))
    for u, totales in ACCIDENTES.items():
        for a, total in enumerate(totales):
            cuenta = np.bincount(rng.choice(12, size=total, replace=total > 12), minlength=12)
            horas = np.round(COLAB[u] * 200 * (1 + ruido(.02, 12))).astype(int)
            filas += [(MESES[a * 12 + m], "PRO-04", u, int(cuenta[m]) * 1000000, int(horas[m])) for m in range(12)]
    hall = {"ALI": (6, ruta(.80, .88, .96)), "BEB": (6, ruta(.72, .80, .90)), "HOG": (5, ruta(.70, .76, .84)), "COR": (8, ruta(.84, .92, .98))}
    ren = {"ALI": ruta(.130, .120, .102), "BEB": ajustar(ruta(.165, .185, .205), {i: .04 for i in range(12, 18)}), "HOG": ruta(.150, .145, .140), "COR": ruta(.105, .098, .088)}
    suc = {"ALI": (14, (5, 6, 7, 8, 8, 9, 9, 10)), "BEB": (12, (4, 4, 5, 5, 6, 6, 7, 7)), "HOG": (9, (3, 3, 4, 4, 4, 5, 5, 5)), "COR": (16, (7, 8, 8, 10, 10, 11, 12, 12))}
    for u in cat.TODAS:
        den = rng.integers(hall[u][0] - 2, hall[u][0] + 4, N)
        exacto = np.cumsum(den * hall[u][1])
        cerr = np.minimum(np.diff(np.concatenate([[0], np.floor(exacto)])).astype(int), den)
        filas += [(MESES[i], "PRO-05", u, int(cerr[i]), int(den[i])) for i in range(N)]
        col = np.round(COLAB[u] * (1 + ruido(.012))).astype(int)
        r = np.diff(np.concatenate([[0], np.floor(np.cumsum(col * ren[u] / 12 * (1 + ruido(.25))))])).astype(int)
        filas += [(MESES[i], "APR-05", u, int(r[i]) * 12, int(col[i])) for i in range(N)]
        filas += [(MESES[t * 3 + 2], "APR-03", u, x, suc[u][0]) for t, x in enumerate(suc[u][1])]
    paises = [5] * 5 + [6] * 12 + [7] * 7
    cierre = [9, 9, 9, 8, 9, 8, 8, 8, 8, 7, 8, 8, 7, 7, 7, 6, 6, 6, 6, 5, 5, 5, 5, 5]
    filas += [(MESES[i], "CLI-08", "COR", paises[i], 1) for i in range(N)]
    filas += [(MESES[i], "PRO-12", "COR", cierre[i], 1) for i in range(N)]
    filas.sort(key=lambda f: (f[1], f[0], cat.TODAS.index(f[2])))
    guardar("indicadores_medidos", ["mes", "indicador", "unidad", "numerador", "denominador"], filas)


# --------------------------------------------------------------------- metas
# Metas de nivel (ratio, promedio, último valor): unidad -> (2025, 2026)
METAS = {
    "FIN-07": dict(ALI=(44, 42), BEB=(35, 34), HOG=(54, 52)),
    "FIN-08": dict(ALI=(37, 35), BEB=(25, 24), HOG=(46, 45)),
    "FIN-09": dict(ALI=(52, 55), BEB=(50, 53), HOG=(55, 57)),
    "CLI-01": dict(ALI=(41, 45), BEB=(42, 45), HOG=(35, 38)),
    "CLI-02": dict(ALI=(.875, .890), BEB=(.870, .880), HOG=(.840, .850)),
    "CLI-03": dict(ALI=(4.8, 4.3), BEB=(4.6, 4.3), HOG=(5.4, 5.0)),
    "CLI-05": dict(ALI=(.405, .390), BEB=(.330, .322), HOG=(.455, .440)),
    "CLI-09": dict(ALI=(.275, .280), BEB=(.300, .305), HOG=(.265, .275)),
    "CLI-10": dict(ALI=(.1720, .1750), BEB=(.1180, .1210), HOG=(.1345, .1375)),
    "CLI-11": dict(ALI=(.620, .670), BEB=(.690, .735), HOG=(.515, .550)),
    "CLI-12": dict(ALI=(.055, .048), BEB=(.060, .055), HOG=(.061, .055)),
    "PRO-01": dict(ALI=(.930, .945), BEB=(.920, .940), HOG=(.920, .930)),
    "PRO-02": dict(ALI=(42.4, 43.4), BEB=(14.9, 15.2), HOG=(31.1, 31.9)),
    "PRO-03": dict(ALI=(.0275, .0255), BEB=(.0225, .0215), HOG=(.0205, .0195)),
    "PRO-04": dict(ALI=(6.0, 4.5), BEB=(7.0, 5.5), HOG=(6.0, 5.0), COR=(0, 0)),
    "PRO-05": dict(ALI=(.88, .92), BEB=(.88, .92), HOG=(.88, .92), COR=(.90, .95)),
    "PRO-06": dict(ALI=(.085, .078), BEB=(.070, .066), HOG=(.125, .120)),
    "PRO-07": dict(ALI=(.750, .770), BEB=(.730, .760), HOG=(.710, .730)),
    "PRO-08": dict(ALI=(.740, .770), BEB=(.720, .740), HOG=(.700, .720)),
    "PRO-09": dict(ALI=(8.6, 8.9), BEB=(14.0, 14.6), HOG=(10.0, 10.3)),
    "PRO-10": dict(ALI=(.025, .022), BEB=(.025, .022), HOG=(.025, .022), COR=(.022, .020)),
    "PRO-11": dict(ALI=(.930, .945), BEB=(.930, .940), HOG=(.930, .940)),
    "PRO-12": dict(COR=(8, 6)),
    "APR-02": dict(ALI=(.90, .92), BEB=(.90, .92), HOG=(.90, .92), COR=(.92, .94)),
    "APR-03": dict(ALI=(.55, .70), BEB=(.50, .70), HOG=(.50, .70), COR=(.60, .75)),
    "APR-04": dict(ALI=(.71, .74), BEB=(.71, .74), HOG=(.71, .74), COR=(.75, .78)),
    "APR-05": dict(ALI=(.125, .115), BEB=(.150, .140), HOG=(.140, .130), COR=(.100, .095)),
    "APR-06": dict(ALI=(.033, .031), BEB=(.037, .035), HOG=(.035, .033), COR=(.021, .020)),
    "APR-10": dict(ALI=(210, 204), BEB=(96, 94), HOG=(141, 138)),
    "APR-11": dict(ALI=(.65, .70), BEB=(.68, .72), HOG=(.58, .64)),
    "APR-12": dict(ALI=(1.62, 1.56), BEB=(2.58, 2.48), HOG=(1.21, 1.17)),
}
# Metas de flujo (suma): total anual por unidad, repartido con la estacionalidad de la venta o en partes iguales
METAS_SUMA = {
    "FIN-03": dict(ALI=(30.5e6, 41.0e6), BEB=(19.5e6, 24.0e6), HOG=(9.4e6, 11.4e6)),
    "CLI-06": dict(ALI=(30.0e6, 41.5e6), BEB=(18.0e6, 25.0e6), HOG=(13.2e6, 17.0e6)),
    "CLI-07": dict(ALI=(31.0e6, 39.5e6), BEB=(5.2e6, 8.2e6), HOG=(7.0e6, 10.0e6)),
    "CLI-04": dict(ALI=(330, 390), BEB=(380, 420), HOG=(200, 210)),
    "APR-01": dict(ALI=(18000, 21600), BEB=(16400, 19700), HOG=(9600, 11500), COR=(4600, 5400)),
    "APR-07": dict(ALI=(2.5e6, 3.8e6), BEB=(1.8e6, 2.4e6), HOG=(.9e6, 1.2e6), COR=(.4e6, .7e6)),
    "APR-08": dict(ALI=(45, 65), BEB=(36, 48), HOG=(22, 30), COR=(13, 20)),
    "APR-09": dict(COR=(10, 14)),
}
PAISES_META = [5] * 6 + [6] * 6 + [7] * 3 + [8] * 5 + [9] * 4


def generar_metas():
    frec = {k["codigo"]: k["frecuencia"] for k in cat.INDICADORES}
    filas = []
    for kpi, us in METAS.items():
        for u, par in us.items():
            filas += [(MESES[i], kpi, u, par[i // 12]) for i in range(N) if toca(frec[kpi], i)]
    for kpi, us in METAS_SUMA.items():
        for u, par in us.items():
            for a, total in enumerate(par):
                if total > 100000:
                    pesos = ESTAC[u] if kpi != "APR-07" else np.ones(12)
                    acum = [r2(x) for x in np.cumsum(pesos / pesos.sum()) * total]
                    vals = [x - y for x, y in zip(acum, [r2(0)] + acum[:-1])]
                else:
                    vals = repartir(int(total), np.ones(12))
                filas += [(MESES[a * 12 + m], kpi, u, vals[m]) for m in range(12)]
    filas += [(MESES[i], "CLI-08", "COR", PAISES_META[i]) for i in range(N)]
    filas.sort(key=lambda f: (f[1], f[0], cat.TODAS.index(f[2])))
    guardar("metas", ["mes", "indicador", "unidad", "meta"], filas)


# --------------------------------------------------------------------- iniciativas
def fin_de_mes(d):
    return date(d.year + d.month // 12, d.month % 12 + 1, 1).toordinal() - 1


def generar_iniciativas():
    curva = lambda x: 3 * x ** 2 - 2 * x ** 3
    ini, puente, avance = [], [], []
    for cod, nombre, u, resp, spon, d0, d1, ppto, kpis, ritmo, costo in cat.INICIATIVAS:
        a, b = date.fromisoformat(d0), date.fromisoformat(d1)
        ini.append((cod, nombre, u, resp, spon, a, b, r2(ppto)))
        puente += [(cod, k, int(j == 0)) for j, k in enumerate(kpis)]
        real_ant, ejec_ant = 0.0, r2(0)
        for mes in MESES:
            corte = fin_de_mes(mes)
            if corte < a.toordinal():
                continue
            x = min(1.0, (corte - a.toordinal() + 1) / (b.toordinal() - a.toordinal() + 1))
            x_real = (corte - a.toordinal() + 1) / (b.toordinal() - a.toordinal() + 1) * ritmo
            real = curva(min(1.0, x_real)) if x_real >= 1 else min(.99, curva(x_real) * (1 + rng.uniform(-.02, .02)))
            real = round(max(real, real_ant), 4)
            ejec = max(ejec_ant, r2(ppto * costo * real ** .95))
            avance.append((mes, cod, round(curva(x), 4), real, ejec - ejec_ant, ejec))
            real_ant, ejec_ant = real, ejec
    guardar("iniciativas", ["codigo", "nombre", "unidad", "responsable", "sponsor", "fecha_inicio", "fecha_fin", "presupuesto"], ini)
    guardar("iniciativa_indicador", ["iniciativa", "indicador", "es_principal"], puente)
    guardar("avance_iniciativas", ["mes", "iniciativa", "avance_plan", "avance_real", "ejecutado_mes", "ejecutado_acumulado"], avance)


# --------------------------------------------------------------------- catálogos
def generar_catalogos():
    guardar("unidades", ["codigo", "nombre", "tipo", "orden"], cat.UNIDADES)
    guardar("estados", ["codigo", "nombre", "desde", "hasta", "color", "orden"], cat.ESTADOS)
    guardar("perspectivas", ["codigo", "nombre", "peso", "orden"], cat.PERSPECTIVAS)
    guardar("objetivos", ["codigo", "perspectiva", "nombre", "peso", "orden"], cat.OBJETIVOS)
    guardar("responsables", ["codigo", "nombre", "cargo", "gerencia", "unidad"], cat.RESPONSABLES)
    filas, uni = [], []
    for n, k in enumerate(cat.INDICADORES, 1):
        tipo, regla, total, dentro, _ = cat.IMPACTO.get(k["codigo"], ("", "", 0, "", ""))
        filas.append([k[c] for c in cat.CAMPOS if c != "unidades"] + [tipo, regla, total, dentro, n])
        for u in k["unidades"]:
            uni.append((k["codigo"], u, 0 if u == "COR" and k["codigo"] in ("FIN-05", "FIN-06") else 1))
    guardar("indicadores", [c for c in cat.CAMPOS if c != "unidades"] + ["impacto_tipo", "impacto_regla", "impacto_en_total", "impacto_contenido_en", "orden"], filas)
    guardar("indicador_unidad", ["indicador", "unidad", "se_evalua"], uni)


if __name__ == "__main__":
    print("Generando CSV en", DATA)
    generar_catalogos()
    simular_base()
    simular_medidos()
    generar_metas()
    generar_iniciativas()
