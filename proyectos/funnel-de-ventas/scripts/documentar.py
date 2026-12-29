"""Escribe los documentos que dependen de los datos, desde la base ya validada:

  docs/cifras_control.csv      todas las cifras de control, con su precisión completa
  docs/validacion.md           resultado de cada control y de cada patrón
  docs/diccionario_datos.md    qué contiene cada archivo, tabla y vista
  README.md                    solo el bloque entre las marcas <!-- cifras --> y <!-- /cifras -->

Lo llama scripts/ejecutar_todo.py. Si una vista o un CSV tiene una columna sin describir, se detiene.
"""
import csv
import re

import recalcular

ARCHIVOS = {  # CSV -> (qué es, {columna: descripción})
    "parametros": ("Parámetros fijos del caso. Una sola fila.", dict(
        empresa="Nombre de la empresa ficticia.", fecha_corte="Fecha en que se lee el funnel.", inicio_periodo="Primer día de los 24 meses del informe.",
        inicio_saldo="Primera creación posible de las ventas del saldo inicial.", umbral_dias="Días sin mover hasta los que una venta es vigente.",
        plazo_meses="Plazo del forecast creíble y de la conversión observada.", muestra_minima="Ventas distintas que necesita una etapa para usar su propia tasa.",
        minimo_aprobadas="Aprobadas que necesita un servicio para usar su propia mediana.", cobertura_alta="Cobertura por debajo de la cual la oportunidad es alta.",
        cobertura_baja="Cobertura por encima de la cual la oportunidad es baja.")),
    "etapas": ("Las siete etapas. **Único lugar con las probabilidades.**", dict(codigo="A a G, en orden.", nombre="Nombre de la etapa.", probabilidad="Probabilidad declarada, como fracción.", orden="Posición en el funnel.")),
    "estados": ("Los cuatro estados.", dict(codigo="PRO, STB, APR o REC.", nombre="Nombre del estado.", peso="Peso fijo en el forecast; vacío = usa la probabilidad de la etapa.", orden="Orden de lectura.")),
    "segmentos": ("Los dos segmentos de clientes.", dict(codigo="LAB o DIS.", nombre="Nombre del segmento.", orden="Orden de lectura.")),
    "servicios": ("Catálogo de servicios.", dict(codigo="S01 a S10.", nombre="Nombre general del servicio.", valor_minimo="Valor mensual usual más bajo, en S/.", valor_maximo="Valor mensual usual más alto, en S/.", orden="Orden de lectura.")),
    "servicio_segmento": ("Qué servicio aplica a qué segmento.", dict(servicio="Código del servicio.", segmento="Código del segmento.", aplica="1 = aplica; 0 = «No aplica».")),
    "prioridades": ("Prioridad del cliente y su peso en el puntaje.", dict(codigo="ALT, MED o BAJ.", nombre="Alta, Media o Baja.", peso="Multiplica la brecha: 5, 2 o 1.", orden="Orden de lectura.")),
    "motivos_perdida": ("Motivos de rechazo.", dict(codigo="M1 a M6.", nombre="Nombre del motivo.", orden="Orden de lectura.")),
    "metas_cartera": ("Metas de los indicadores de cartera.", dict(codigo="Código del indicador; es el mismo de las cifras de control.", nombre="Nombre del indicador.", meta="Valor de la meta; los porcentajes, como fracción.", orden="Orden de lectura.")),
    "ejecutivos": ("Ejecutivos inventados, más «Sin asignar».", dict(codigo="EJ-01 a EJ-06; EJ-00 = Sin asignar.", nombre="Nombre inventado.")),
    "clientes": ("Clientes y contactos inventados.", dict(codigo="CL-01 a CL-60.", nombre="Nombre inventado.", segmento="Código del segmento.", prioridad="Valor del cliente para la empresa. No es lo mismo que «oportunidad».", contacto="Nombre inventado.", contacto_cargo="Área del contacto.")),
    "oportunidades": ("Una fila por venta, con su registro en la fecha de corte.", dict(
        codigo="OP-001 a OP-400, en orden de creación.", cliente="Código del cliente.", servicio="Servicio ofrecido.", ejecutivo="Responsable; vacío = sin asignar.", fecha_creacion="Día en que entra al funnel; es también la fecha de la etapa A.",
        valor_mensual="Valor mensual en S/; vacío = sin valor.", estado="Estado en el corte.", etapa="Etapa más avanzada en el corte.", motivo_perdida="Solo en rechazadas.",
        marca_sin_valor="Marca técnica: el valor se quitó a propósito.", marca_sin_responsable="Marca técnica: el ejecutivo se quitó a propósito.",
        marca_fuera_de_orden="Marca técnica: se cruzaron las fechas de dos etapas seguidas.", marca_fecha_futura="Marca técnica: hay una fecha de etapa posterior al corte.")),
    "movimientos_etapa": ("Una fila por venta y etapa registrada.", dict(oportunidad="Código de la venta.", etapa="Etapa a la que llegó.", fecha="Fecha registrada, aunque sea errónea.")),
    "cambios_estado": ("Una fila por cambio de estado; la primera es la creación.", dict(oportunidad="Código de la venta.", fecha="Fecha del cambio.", estado="Estado nuevo.")),
    "contratos": ("Una fila por servicio contratado.", dict(codigo="CT-001 en adelante.", cliente="Código del cliente.", servicio="Servicio contratado.", oportunidad="Venta que lo originó; vacío = cartera inicial.", fecha_inicio="Primer día de servicio.", fecha_fin="Último día de servicio, siempre fin de mes; vacío = activo en el corte.")),
}

K = dict(cliente="Código del cliente.", servicio="Código del servicio.", oportunidad="Código de la venta.", etapa="Código de la etapa.", estado="Código del estado.", orden="Orden de lectura.")
VISTAS = {  # vista -> (qué es, grano, {columna: descripción})
    "Parametro": ("Parámetros del caso.", "una fila", {k: v for k, v in ARCHIVOS["parametros"][1].items()}),
    "Fecha": ("Calendario diario y continuo, de enero de 2024 a diciembre de 2027.", "un día", dict(fecha="Día.", anio="Año.", mes="Mes, 1 a 12.", mes_nombre="Nombre del mes.", mes_corto="Tres letras del mes.", trimestre="Trimestre, 1 a 4.",
        inicio_mes="Primer día del mes.", fin_mes="Último día del mes: la fecha de cada foto.", anio_mes="Año y mes como número: 202611.", en_periodo="1 = dentro de los 24 meses del informe.")),
    "Cliente": ("Clientes con su segmento y prioridad.", "un cliente", dict(K, cliente_nombre="Nombre inventado.", segmento="Código del segmento.", segmento_nombre="Nombre del segmento.", segmento_orden="Orden del segmento.", prioridad="Alta, Media o Baja.",
        prioridad_orden="Orden de la prioridad.", prioridad_peso="Peso en el puntaje.", contacto="Nombre inventado.", contacto_cargo="Área del contacto.")),
    "Servicio": ("Catálogo de servicios.", "un servicio", dict(K, servicio_nombre="Nombre del servicio.", valor_minimo="Valor mensual usual más bajo, en S/.", valor_maximo="Valor mensual usual más alto, en S/.")),
    "Ejecutivo": ("Responsables de las ventas.", "un ejecutivo", dict(ejecutivo="Código; EJ-00 = Sin asignar.", ejecutivo_nombre="Nombre inventado.", asignado="0 = Sin asignar.")),
    "Etapa": ("Etapas con su probabilidad declarada.", "una etapa", dict(K, etapa_nombre="Nombre de la etapa.", probabilidad="Probabilidad declarada (p).", abierta="1 = una venta En proceso puede estar en ella (A a F).")),
    "Estado": ("Estados de una venta.", "un estado", dict(K, estado_nombre="Nombre del estado.")),
    "MotivoPerdida": ("Motivos de rechazo.", "un motivo", dict(K, motivo_perdida="Código del motivo.", motivo_nombre="Nombre del motivo.")),
    "MetaCartera": ("Metas de cartera.", "un indicador", dict(codigo="Código del indicador.", nombre="Nombre del indicador.", meta="Meta; los porcentajes, como fracción.", orden="Orden de lectura.")),
    "Oportunidad": ("Cada venta leída en la fecha de corte, con los cuatro pasos del forecast. **Es la tabla principal.**", "una venta", dict(K, ejecutivo="Código del responsable.", fecha_creacion="Día en que entró al funnel.",
        fecha_estado="Fecha del último cambio de estado.", ultima_fecha_etapa="La más reciente de sus fechas de etapa hasta el corte.", dias_sin_mover="Corte − última fecha de etapa.", situacion="Vigente o Estancada; vacío si no está En proceso.",
        valor_mensual="Valor mensual en S/; vacío = sin valor.", valor_anual="V: valor mensual × 12; 0 si no tiene valor.", probabilidad="p: probabilidad declarada; solo En proceso.", conversion_observada="c: conversión observada de su etapa; solo vigentes.",
        declarado="Paso 1: V × p de las ventas En proceso.", estancado="Paso 2: −V × p de las estancadas.", ajuste="Paso 3: V × (c − p) de las vigentes.", creible="Paso 4: V × c de las vigentes.", ganado="V de las aprobadas; se muestra aparte.",
        tipo_venta="Cliente nuevo si no tenía servicios al crearse la venta; si no, Venta cruzada.", motivo_perdida="Código del motivo; solo rechazadas.", sin_valor="1 = sin valor registrado.", sin_responsable="1 = sin ejecutivo.",
        fuera_de_orden="1 = alguna etapa tiene una fecha anterior a la de la etapa previa.", fecha_despues_del_corte="1 = tiene una fecha de etapa posterior al corte, que no se usa.", aprobada_sin_avance="1 = aprobada que se quedó en A o B en el registro.")),
    "MovimientoEtapa": ("Fechas de etapa hasta el corte, con la etapa siguiente.", "venta × etapa", dict(K, fecha="Fecha de la etapa.", etapa_siguiente="Siguiente etapa registrada; vacío en la última.", fecha_siguiente="Fecha de esa etapa.",
        dias_en_etapa="Días entre las dos fechas; vacío si están fuera de orden.", par_fuera_de_orden="1 = la siguiente tiene una fecha anterior.")),
    "CambioEstado": ("Historial de estados.", "venta × fecha", dict(K, fecha="Fecha del cambio.")),
    "FotoMensual": ("El funnel a cada fin de mes, solo con lo que se sabía ese día.", "fin de mes × venta", dict(K, foto="Último día del mes.", dias_sin_mover="Días sin mover en esa fecha.", situacion="Vigente o Estancada en esa fecha.",
        aprobada_en_plazo="1 = se aprobó en los 12 meses siguientes; vacío si aún no se cumplen.", en_base_conversion="1 = entra en la medición de la conversión observada.", valor_anual="V, con el valor vigente en el corte.",
        declarado="V × p en esa fecha.", creible="V × c en esa fecha, con las tasas medidas en el corte. En fotos antiguas sirve solo como contraste.")),
    "FunnelEtapa": ("El funnel por etapa: llegadas, paso, días y conversión observada.", "una etapa", dict(K, etapa_nombre="Nombre de la etapa.", probabilidad="Probabilidad declarada (p).", llegaron="Ventas que llegaron a la etapa.",
        pasaron="De ellas, las que llegaron a una posterior.", conversion_etapa="Pasaron / llegaron.", dias_mediana="Mediana de días hasta la siguiente etapa.", pares_fuera_de_orden="Pares que no entran en la mediana.",
        observada_ventas="Ventas distintas en la base de conversión.", observada_casos="Casos: venta × foto.", observada_convertidos="Casos aprobados dentro de 12 meses.", observada_tasa="c: la tasa que usa el forecast creíble.",
        observada_grupo="Etapas que comparten la tasa; una sola letra = tasa propia.")),
    "ForecastCascada": ("Los cuatro pasos de la cascada, en orden fijo.", "un paso", dict(orden="1 a 4.", concepto="Nombre del paso.", tipo="Total o Variación.", importe="Importe en S/, con su signo.")),
    "ServicioClienteMes": ("Servicios brindados. «No aplica» no tiene fila.", "fin de mes × cliente × servicio aplicable", dict(K, fin_mes="Último día del mes.", brindado="1 = el servicio estaba activo ese día.", aplicable="Siempre 1; se suma para el denominador.")),
    "CarteraCliente": ("La cartera de cada cliente en el corte.", "un cliente", dict(K, aplicables="Servicios que aplican a su segmento.", brindados="Servicios activos.", brecha="Aplicables − brindados.", cobertura="Brindados / aplicables.",
        oportunidad_nivel="Alta, Media o Baja, según la cobertura.", puntaje="Brecha × peso de la prioridad.")),
    "ValorTipico": ("Valor anual típico de cada servicio.", "un servicio", dict(K, aprobadas="Ventas aprobadas del servicio.", base="Con qué ventas se tomó la mediana.", valor_tipico="Mediana del valor anual, en S/.")),
    "PotencialCartera": ("Servicios por ofrecer a clientes activos, sin los que ya están en el funnel.", "cliente × servicio", dict(K, valor_tipico="Valor anual típico del servicio.", conversion_observada="Conversión observada de la etapa A.", potencial="Valor típico × conversión.")),
}
CALCULADOS = {
    "fact.FotoMensual": "`fact.usp_CalcularFotos`, desde movimientos y cambios de estado",
    "fact.ServicioClienteMes": "`fact.usp_CalcularCartera`, desde contratos",
    "fact.ConversionEtapa": "`fact.usp_CalcularConversion`, desde las fotos",
    "dim.Fecha": "calendario generado en `dim.usp_CargarDimensiones`",
}


# --------------------------------------------------------------------------- formato
def num(x, d=0):
    return f"{x:,.{d}f}".replace("-", "−")


def cifra(valor, unidad):
    if unidad == "S/":
        return "S/ " + num(valor)
    if unidad == "%":
        return num(valor * 100, 1) + " %"
    return num(valor, 2 if unidad == "veces" else 0 if float(valor).is_integer() else 1) + (" días" if unidad == "días" else "")


def tabla(cab, filas, derecha=()):
    sep = ["---:" if i in derecha else "---" for i in range(len(cab))]
    return "\n".join("| " + " | ".join(str(c) for c in f) + " |" for f in [cab, sep, *filas]) + "\n"


def escribir(ruta, texto):
    ruta.write_text(texto, encoding="utf-8", newline="\n")
    print(f"  {ruta.parent.name + '/' if ruta.parent.name == 'docs' else ''}{ruta.name}")


# --------------------------------------------------------------------------- documentos
def cifras_csv(cifras, destino):
    with open(destino, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f, lineterminator="\r\n")
        w.writerow(["codigo", "grupo", "nombre", "unidad", "valor"])
        w.writerows([c.codigo, c.grupo, c.nombre, c.unidad, int(c.valor) if float(c.valor).is_integer() else repr(round(c.valor, 10))] for c in cifras)
    print(f"  docs/{destino.name}")


def bloque_readme(q, c):
    v = lambda k: c[k].valor
    f = lambda k: cifra(c[k].valor, c[k].unidad)
    etapas = q("SELECT * FROM rpt.FunnelEtapa ORDER BY orden")
    metas = {m.codigo: m.meta for m in q("SELECT codigo, meta FROM rpt.MetaCartera")}
    p = ["### Forecast\n\n", tabla(["Cifra", "Total", "Sin la venta más grande"], [
        ["**Forecast declarado**", f"**{f('forecast_declarado')}**", f("estres_declarado")],
        ["− Estancado", f("forecast_estancado"), ""], ["± Ajuste por conversión", f("forecast_ajuste"), ""],
        ["**Forecast creíble**", f"**{f('forecast_creible')}**", f("estres_creible")],
        ["Creíble / declarado", f("creible_sobre_declarado"), cifra(v("estres_creible") / v("estres_declarado"), "%")],
        ["Faltante (declarado − creíble)", f("faltante"), ""]], (1, 2)),
        f"\n**Concentración.** La venta OP-{v('mayor_venta_numero'):03.0f} vale {f('mayor_venta_valor_anual')} al año. Aporta {f('mayor_venta_declarado')} al declarado ({f('concentracion_declarado')}) y {f('mayor_venta_creible')} al creíble ({f('concentracion_creible')}).\n",
        "\n### Estado de las ventas\n\n", tabla(["Cifra", "Valor", "Cifra", "Valor"], [
            ["En proceso", f("ventas_en_proceso"), "Tasa de cierre", f("tasa_cierre")],
            ["· vigentes", f("ventas_vigentes"), "Tasa de cierre con pausadas", f("tasa_cierre_con_pausadas")],
            ["· estancadas", f"{f('ventas_estancadas')} ({f('pct_estancadas')})", "Ganado, valor anual", f("aprobado_valor_anual")],
            ["· sin valor", f"{f('ventas_sin_valor')} ({f('pct_sin_valor')})", "Ganado en los últimos 12 meses", f("aprobado_valor_anual_12m")],
            ["· sin responsable", f"{f('ventas_sin_responsable')} ({f('pct_sin_responsable')})", "Declarado sin responsable", f("sin_responsable_declarado")],
            ["Stand-by", f"{f('ventas_stand_by')} ({f('pct_stand_by')} del total)", "Creíble sin responsable", f("sin_responsable_creible")],
            ["Aprobadas", f("ventas_aprobadas"), "Aprobadas que se quedaron en A o B", f"{f('aprobadas_sin_avance')} ({f('pct_aprobadas_sin_avance')})"],
            ["Rechazadas", f("ventas_rechazadas"), "Ventas con fechas fuera de orden", f"{f('ventas_fuera_de_orden')} ({f('pct_fuera_de_orden')})"]], (1, 3)),
        "\n### Funnel y conversión observada\n\n", tabla(["Etapa", "Llegaron", "Pasan a la siguiente", "Mediana de días", "Probabilidad declarada", "Conversión observada", "Casos", "Ventas distintas"],
            [[f"{e.etapa} · {e.etapa_nombre}", num(e.llegaron), *((cifra(e.conversion_etapa, "%"), cifra(e.dias_mediana, ""), cifra(e.probabilidad, "%"), cifra(e.observada_tasa, "%") + ("" if len(e.observada_grupo) == 1 else f" ({e.observada_grupo})"),
              f"{e.observada_convertidos} de {e.observada_casos}", num(e.observada_ventas)) if e.observada_tasa is not None else ("–", "–", cifra(e.probabilidad, "%"), "–", "–", "–"))] for e in etapas], range(1, 8)),
        "\n### Cartera de servicios\n\n", tabla(["Indicador", "Total", "Laboratorios", "Dispositivos y diagnóstico", "Meta"],
            [[c[k].nombre, f(k), f(k + "_LAB"), f(k + "_DIS"), cifra(metas[k], c[k].unidad) if k in metas else "–"]
             for k in ("clientes_cartera", "clientes_activos", "servicios_brindados", "servicios_aplicables", "brecha", "servicios_por_cliente", "cobertura", "multiservicio", "tres_o_mas")], range(1, 5)),
        f"\n**Potencial de la cartera.** {f('potencial_combinaciones')} servicios por ofrecer a clientes activos valen {f('potencial_cartera')}, el {f('potencial_sobre_faltante')} del faltante. "
        f"Por nivel de oportunidad hay {f('clientes_oportunidad_alta')} clientes en alta, {f('clientes_oportunidad_media')} en media y {f('clientes_oportunidad_baja')} en baja.\n",
        f"\n**Contraste histórico.** Al 30 de noviembre de 2025 había {f('historico_ventas')} ventas En proceso. El declarado era {f('historico_declarado')} y el creíble, {f('historico_creible')}. "
        f"En los 12 meses siguientes se aprobaron {f('historico_aprobado')}: el declarado quedó {cifra(v('historico_declarado') / v('historico_aprobado') - 1, '%')} por encima y el creíble, {cifra(1 - v('historico_creible') / v('historico_aprobado'), '%')} por debajo. "
        "Es un control de coherencia, no una prueba independiente: las tasas salen del mismo periodo.\n"]
    return "".join(p)


def validacion(q, id_carga):
    val = q("SELECT codigo, descripcion, esperado, obtenido, resultado FROM audit.Validacion WHERE id_carga = ? ORDER BY codigo", id_carga)
    marca = lambda r: "✅" if r == "OK" else "**FALLA**"
    fila = lambda v: [v.codigo, v.descripcion, v.esperado, v.obtenido, marca(v.resultado)]
    propios, apoyo = [v for v in val if v.codigo[0] == "C"], [v for v in val if v.codigo[0] == "V"]
    pat = q("SELECT * FROM audit.vw_Patron ORDER BY orden")
    entero = lambda x: float(x.maximo) > 1 or x.orden == 2
    fmt = lambda x, y: num(y) if entero(x) else cifra(float(y), "%")
    ok = lambda xs: sum(v.resultado == "OK" for v in xs)
    return f"""# Validación de la base `FunnelVentas_Portafolio`

La escribe `scripts/ejecutar_todo.py`. **Resultado: {ok(propios)} de {len(propios)} controles del caso y {ok(apoyo)} de {len(apoyo)} controles de apoyo correctos.** El detalle queda en `audit.Validacion`.

## Controles del caso ([supuestos.md](supuestos.md), §9)

{tabla(["Código", "Qué comprueba", "Esperado", "Obtenido", ""], map(fila, propios))}
C10 pasa si el forecast creíble queda más cerca de lo aprobado que el declarado.

## Patrones ([supuestos.md](supuestos.md), §7)

{tabla(["Patrón", "Mínimo", "Máximo", "Obtenido", ""], [[x.patron, fmt(x, x.minimo), "–" if x.orden == 10 else fmt(x, x.maximo), fmt(x, x.valor), "✅" if x.cumple else "**FALLA**"] for x in pat], (1, 2, 3))}
## Controles de apoyo

{tabla(["Código", "Qué comprueba", "Esperado", "Obtenido", ""], map(fila, apoyo))}
V10 solo aparece con `--prueba`, que reconstruye todo dos veces desde cero.
"""


def diccionario(q, raiz):
    datos = raiz / "data"
    p = ["""# Diccionario de datos

Qué contiene cada archivo, tabla y vista del caso. Lo escribe `scripts/ejecutar_todo.py` desde la base y los CSV; no se edita a mano.

- **Todo es simulado:** clientes, contactos, ejecutivos, montos y fechas son inventados. Las reglas están en [supuestos.md](supuestos.md).
- **Convenciones.** Los porcentajes se guardan como fracción (0.35 = 35 %) y los importes, en soles sin IGV. Las fechas mensuales son el último día del mes.
- **Para el informe y la web** se usan solo las vistas `rpt`. Las cifras de referencia están en [cifras_control.csv](cifras_control.csv).

## 1. Vistas `rpt`

"""]
    tipos = {}
    for r in q("""SELECT o.name AS vista, c.name AS columna, t.name + CASE WHEN t.name IN ('nvarchar', 'nchar') THEN CONCAT('(', c.max_length / 2, ')') WHEN t.name IN ('varchar', 'char') THEN CONCAT('(', c.max_length, ')')
                         WHEN t.name = 'decimal' THEN CONCAT('(', c.precision, ',', c.scale, ')') ELSE '' END AS tipo
                  FROM sys.views AS o JOIN sys.columns AS c ON c.object_id = o.object_id JOIN sys.types AS t ON t.user_type_id = c.user_type_id
                  WHERE SCHEMA_NAME(o.schema_id) = 'rpt' ORDER BY o.name, c.column_id"""):
        tipos.setdefault(r.vista, []).append((r.columna, r.tipo))
    if set(tipos) != set(VISTAS):
        raise SystemExit(f"Vistas sin describir o descritas de más: {sorted(set(tipos) ^ set(VISTAS))}")
    for vista, (que, grano, cols) in VISTAS.items():
        n = q(f"SELECT COUNT(*) FROM rpt.{vista}")[0][0]
        faltan = [c for c, _ in tipos[vista] if c not in cols]
        if faltan:
            raise SystemExit(f"rpt.{vista}: columnas sin describir: {faltan}")
        p.append(f"### `rpt.{vista}`\n\n{que} Grano: {grano}. Filas: {num(n)}.\n\n" + tabla(["Columna", "Tipo", "Descripción"], [[f"`{c}`", t, cols[c]] for c, t in tipos[vista]]) + "\n")
    p.append("""## 2. Tablas

Cada CSV carga una tabla con las mismas columnas. La única conversión es que una venta sin ejecutivo entra como «EJ-00 Sin asignar».

""")
    import ejecutar_todo
    origen = {t: f"`data/{a}.csv`" for a, t in ejecutar_todo.TABLAS.items()} | CALCULADOS
    filas = q("SELECT s.name + '.' + t.name AS tabla FROM sys.tables AS t JOIN sys.schemas AS s ON s.schema_id = t.schema_id WHERE s.name IN ('dim', 'fact') ORDER BY 1")
    p.append(tabla(["Tabla", "Filas", "De dónde sale"], [[f"`{t.tabla}`", num(q(f"SELECT COUNT(*) FROM {t.tabla}")[0][0]), origen[t.tabla]] for t in filas], (1,)))
    p.append("""
Además, `stg` guarda los CSV tal como llegan y `audit`, la bitácora de cargas, las huellas, los controles y las vistas `audit.vw_CifraControl` y `audit.vw_Patron`.

## 3. Archivos CSV

UTF-8 con BOM, con la coma como separador y fechas AAAA-MM-DD.

""")
    for nombre, (que, cols) in ARCHIVOS.items():
        filas = recalcular.leer(datos, nombre)
        if list(filas[0]) != list(cols):
            raise SystemExit(f"{nombre}.csv: las columnas no coinciden con su descripción: {sorted(set(filas[0]) ^ set(cols))}")
        p.append(f"### `{nombre}.csv`\n\n{que} Filas: {num(len(filas))}.\n\n" + tabla(["Columna", "Descripción"], [[f"`{c}`", d] for c, d in cols.items()]) + "\n")
    return "".join(p).rstrip() + "\n"


def todo(cn, id_carga, raiz):
    q = lambda s, *a: cn.cursor().execute(s, *a).fetchall()
    cifras = q("SELECT codigo, grupo, nombre, unidad, valor FROM audit.vw_CifraControl ORDER BY orden")
    cifras_csv(cifras, raiz / "docs" / "cifras_control.csv")
    escribir(raiz / "docs" / "validacion.md", validacion(q, id_carga))
    escribir(raiz / "docs" / "diccionario_datos.md", diccionario(q, raiz))
    readme = raiz / "README.md"
    if readme.exists():
        nuevo, n = re.subn(r"(<!-- cifras -->\n).*?(<!-- /cifras -->)", lambda m: m[1] + "\n" + bloque_readme(q, {c.codigo: c for c in cifras}) + "\n" + m[2], readme.read_text(encoding="utf-8"), flags=re.S)
        if n != 1:
            raise SystemExit("README.md: no encuentro el bloque entre <!-- cifras --> y <!-- /cifras -->")
        escribir(readme, nuevo)
