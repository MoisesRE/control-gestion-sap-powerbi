"""Catálogo del Balanced Scorecard de Grupo Qori Valle (caso ficticio).

Fuente única de perspectivas, objetivos, indicadores, pesos y responsables.
La usan generar_datos.py (para los CSV) y documentar.py (para docs/supuestos.md),
de modo que la documentación no se separe de lo que calcula la base.
"""

UNIDADES = [  # código, nombre, tipo, orden
    ("ALI", "Alimentos", "Negocio", 1),
    ("BEB", "Bebidas", "Negocio", 2),
    ("HOG", "Cuidado del Hogar", "Negocio", 3),
    ("COR", "Corporativo", "Soporte", 4),
]
NEG = ("ALI", "BEB", "HOG")
TODAS = NEG + ("COR",)
SOLO_COR = ("COR",)

ESTADOS = [  # código, nombre, desde (incluye), hasta (no incluye), color, orden
    ("CRI", "Crítico", 0.00, 0.80, "#B42318", 1),
    ("RIE", "En riesgo", 0.80, 0.95, "#C98A1B", 2),
    ("CUM", "Cumplido", 0.95, 1.05, "#2E7D5B", 3),
    ("SOB", "Sobresaliente", 1.05, 9.99, "#1F3A5F", 4),
]

PERSPECTIVAS = [  # código, nombre, peso, orden
    ("FIN", "Financiera", 0.35, 1),
    ("CLI", "Cliente", 0.20, 2),
    ("PRO", "Procesos", 0.30, 3),
    ("APR", "Aprendizaje", 0.15, 4),
]

OBJETIVOS = [  # código, perspectiva, nombre, peso en la perspectiva, orden
    ("FIN-A", "FIN", "Incrementar los ingresos", 0.35, 1),
    ("FIN-B", "FIN", "Mejorar la rentabilidad", 0.40, 2),
    ("FIN-C", "FIN", "Mejorar el ciclo de conversión de efectivo", 0.25, 3),
    ("CLI-A", "CLI", "Satisfacción y fidelización", 0.30, 4),
    ("CLI-B", "CLI", "Diversificar clientes", 0.20, 5),
    ("CLI-C", "CLI", "Internacionalización", 0.20, 6),
    ("CLI-D", "CLI", "Participación de mercado", 0.30, 7),
    ("PRO-A", "PRO", "Mejorar los procesos internos", 0.35, 8),
    ("PRO-B", "PRO", "Gestionar y reducir riesgos", 0.20, 9),
    ("PRO-C", "PRO", "Uso eficiente de la capacidad instalada", 0.25, 10),
    ("PRO-D", "PRO", "Control de gestión", 0.20, 11),
    ("APR-A", "APR", "Fortalecer capacidades", 0.25, 12),
    ("APR-B", "APR", "Clima y cultura", 0.30, 13),
    ("APR-C", "APR", "Innovación y mejora continua", 0.25, 14),
    ("APR-D", "APR", "Sostenibilidad", 0.20, 15),
]

RESPONSABLES = [  # código, nombre, cargo, gerencia, unidad. Personas inventadas.
    ("R01", "Mariela Cárcamo Rojas", "Gerente Comercial", "Comercial", "COR"),
    ("R02", "Julián Echevarne Soto", "Gerente de Marketing", "Marketing", "COR"),
    ("R03", "Paola Winder Ibáñez", "Gerente de Exportaciones", "Exportaciones", "COR"),
    ("R04", "Renzo Altuna Meza", "Gerente de Operaciones", "Operaciones", "COR"),
    ("R05", "Fiorella Quintanal Vera", "Gerente de Cadena de Suministro", "Cadena de Suministro", "COR"),
    ("R06", "Óscar Belmonte Arce", "Gerente de Finanzas", "Finanzas", "COR"),
    ("R07", "Lucía Saldívar Prado", "Gerente de Control de Gestión", "Control de Gestión", "COR"),
    ("R08", "Tomás Yábar Linares", "Gerente de Gestión Humana", "Gestión Humana", "COR"),
    ("R09", "Inés Cordero Palma", "Gerente de Sostenibilidad y Seguridad", "Sostenibilidad y Seguridad", "COR"),
    ("R10", "Héctor Lizarbe Campos", "Gerente General", "Gerencia General", "COR"),
    ("R11", "Nadia Urrutia Salas", "Jefa de Ventas de Alimentos", "Comercial", "ALI"),
    ("R12", "Gonzalo Perales Ruiz", "Jefe de Planta de Bebidas", "Operaciones", "BEB"),
    ("R13", "Carla Montellano Díaz", "Jefa de Planta de Alimentos", "Operaciones", "ALI"),
    ("R14", "Esteban Ocaña Flores", "Jefe de Créditos y Cobranzas", "Finanzas", "COR"),
    ("R15", "Daniela Rivasplata León", "Jefa de Innovación", "Marketing", "COR"),
    ("R16", "Martín Zegarra Luján", "Jefe de Mejora Continua", "Operaciones", "COR"),
    ("R17", "Verónica Palacín Tovar", "Jefa de Capacitación", "Gestión Humana", "COR"),
    ("R18", "Iván Cuadros Merino", "Jefe de Logística", "Cadena de Suministro", "COR"),
    ("R19", "Sofía Alarcón Téllez", "Jefa de Planta de Cuidado del Hogar", "Operaciones", "HOG"),
    ("R20", "Bruno Caballero Nieto", "Jefe de Transformación Digital", "Control de Gestión", "COR"),
]

D, I = "Directo", "Inverso"
SUM, PRM, ULT, RAT = "SUMA", "PROMEDIO", "ULTIMO", "RATIO"
MEN, TRI, SEM = "Mensual", "Trimestral", "Semestral"

CAMPOS = ("codigo", "objetivo", "nombre", "numerador", "denominador", "unidad_medida", "decimales",
          "sentido", "regla", "frecuencia", "unidades", "peso", "responsable", "origen_valor", "origen_meta")
_K = [
    # ---------------------------------------------------------------- Financiera
    ("FIN-01", "FIN-A", "Ventas netas", "Ventas netas", "", "S/", 0, D, SUM, MEN, NEG, .50, "R01", "Calculado", "Presupuesto"),
    ("FIN-02", "FIN-A", "Crecimiento frente al año anterior", "Ventas netas − ventas del mismo mes del año anterior", "Ventas del mismo mes del año anterior", "%", 1, D, RAT, MEN, NEG, .25, "R01", "Calculado", "Presupuesto"),
    ("FIN-03", "FIN-A", "Ventas de productos nuevos", "Ventas de productos con menos de 24 meses en el mercado", "", "S/", 0, D, SUM, MEN, NEG, .25, "R15", "Calculado", "Meta"),
    ("FIN-04", "FIN-B", "Margen bruto %", "Ventas netas − costo de ventas", "Ventas netas", "%", 1, D, RAT, MEN, NEG, .30, "R06", "Calculado", "Presupuesto"),
    ("FIN-05", "FIN-B", "Margen EBITDA %", "Ventas netas − costo de ventas − gasto operativo", "Ventas netas", "%", 1, D, RAT, MEN, TODAS, .50, "R06", "Calculado", "Presupuesto"),
    ("FIN-06", "FIN-B", "Gasto operativo sobre ventas", "Gasto de ventas + distribución + administración", "Ventas netas", "%", 1, I, RAT, MEN, TODAS, .20, "R06", "Calculado", "Presupuesto"),
    ("FIN-07", "FIN-C", "Días de cobro", "Cuentas por cobrar a fin de mes × 30", "Ventas netas", "días", 1, I, RAT, MEN, NEG, .40, "R14", "Calculado", "Meta"),
    ("FIN-08", "FIN-C", "Días de inventario", "Inventario a fin de mes × 30", "Costo de ventas", "días", 1, I, RAT, MEN, NEG, .35, "R05", "Calculado", "Meta"),
    ("FIN-09", "FIN-C", "Días de pago", "Cuentas por pagar a fin de mes × 30", "Costo de ventas", "días", 1, D, RAT, MEN, NEG, .25, "R06", "Calculado", "Meta"),
    # ---------------------------------------------------------------- Cliente
    ("CLI-01", "CLI-A", "NPS", "(Promotores − detractores) × 100", "Encuestas válidas", "puntos", 1, D, RAT, TRI, NEG, .40, "R02", "Medido", "Meta"),
    ("CLI-02", "CLI-A", "Retención de clientes", "Clientes de hace 12 meses que siguen comprando", "Clientes activos hace 12 meses", "%", 1, D, RAT, MEN, NEG, .35, "R01", "Medido", "Meta"),
    ("CLI-03", "CLI-A", "Reclamos por mil pedidos", "Reclamos × 1.000", "Pedidos entregados", "por mil", 2, I, RAT, MEN, NEG, .25, "R05", "Medido", "Meta"),
    ("CLI-04", "CLI-B", "Clientes nuevos", "Clientes con primera compra en el mes", "", "clientes", 0, D, SUM, MEN, NEG, .30, "R01", "Medido", "Meta"),
    ("CLI-05", "CLI-B", "Concentración en los 10 mayores", "Ventas a los 10 mayores clientes de cada unidad", "Ventas netas", "%", 1, I, RAT, MEN, NEG, .40, "R01", "Calculado", "Meta"),
    ("CLI-06", "CLI-B", "Venta en canales nuevos", "Ventas en comercio electrónico y tiendas de descuento", "", "S/", 0, D, SUM, MEN, NEG, .30, "R01", "Calculado", "Meta"),
    ("CLI-07", "CLI-C", "Venta de exportación", "Ventas de exportación", "", "S/", 0, D, SUM, MEN, NEG, .50, "R03", "Calculado", "Meta"),
    ("CLI-08", "CLI-C", "Países activos", "Países con facturación en los últimos 3 meses", "1", "países", 0, D, ULT, MEN, SOLO_COR, .20, "R03", "Medido", "Meta"),
    ("CLI-09", "CLI-C", "Margen de exportación", "Ventas de exportación − su costo de ventas", "Ventas de exportación", "%", 1, D, RAT, MEN, NEG, .30, "R03", "Calculado", "Meta"),
    ("CLI-10", "CLI-D", "Participación de mercado", "Ventas nacionales", "Mercado nacional estimado, a precio de fabricante", "%", 1, D, RAT, MEN, NEG, .40, "R02", "Calculado", "Meta"),
    ("CLI-11", "CLI-D", "Cobertura de puntos de venta", "Puntos de venta atendidos", "Puntos de venta del universo objetivo", "%", 1, D, ULT, MEN, NEG, .30, "R01", "Medido", "Meta"),
    ("CLI-12", "CLI-D", "Quiebre de stock en anaquel", "Revisiones con producto agotado", "Revisiones en punto de venta", "%", 1, I, RAT, MEN, NEG, .30, "R05", "Medido", "Meta"),
    # ---------------------------------------------------------------- Procesos
    ("PRO-01", "PRO-A", "OTIF", "Pedidos entregados completos y a tiempo", "Pedidos entregados", "%", 1, D, RAT, MEN, NEG, .40, "R18", "Medido", "Meta"),
    ("PRO-02", "PRO-A", "Costo unitario de producción", "Costo de producción", "Cajas producidas", "S/ por caja", 2, I, RAT, MEN, NEG, .35, "R04", "Calculado", "Meta"),
    ("PRO-03", "PRO-A", "Merma", "Toneladas de merma", "Toneladas procesadas (producidas + merma)", "%", 2, I, RAT, MEN, NEG, .25, "R04", "Calculado", "Meta"),
    ("PRO-04", "PRO-B", "Frecuencia de accidentes", "Accidentes con tiempo perdido × 1.000.000", "Horas-hombre trabajadas (planta, ventas y oficinas)", "por millón de horas", 2, I, RAT, MEN, TODAS, .40, "R09", "Medido", "Meta"),
    ("PRO-05", "PRO-B", "Hallazgos de auditoría cerrados", "Hallazgos cerrados dentro del plazo", "Hallazgos que vencían en el mes", "%", 1, D, RAT, MEN, TODAS, .30, "R07", "Medido", "Meta"),
    ("PRO-06", "PRO-B", "Cartera vencida", "Cuentas por cobrar vencidas a fin de mes", "Cuentas por cobrar a fin de mes", "%", 1, I, RAT, MEN, NEG, .30, "R14", "Calculado", "Meta"),
    ("PRO-07", "PRO-C", "OEE", "Horas estándar de la producción buena", "Horas planificadas de línea", "%", 1, D, RAT, MEN, NEG, .45, "R04", "Calculado", "Meta"),
    ("PRO-08", "PRO-C", "Utilización de planta", "Cajas producidas", "Capacidad práctica en cajas", "%", 1, D, RAT, MEN, NEG, .25, "R04", "Calculado", "Meta"),
    ("PRO-09", "PRO-C", "Cajas por hora-hombre", "Cajas producidas", "Horas-hombre de planta", "cajas/HH", 2, D, RAT, MEN, NEG, .30, "R04", "Calculado", "Meta"),
    ("PRO-10", "PRO-D", "Desviación frente al presupuesto", "Suma mensual de |gasto operativo real − presupuestado|", "Gasto operativo presupuestado", "%", 1, I, RAT, MEN, TODAS, .40, "R07", "Calculado", "Meta"),
    ("PRO-11", "PRO-D", "Precisión del forecast", "Ventas netas − |ventas netas − forecast del mes|", "Ventas netas", "%", 1, D, RAT, MEN, NEG, .35, "R07", "Calculado", "Meta"),
    ("PRO-12", "PRO-D", "Días de cierre contable", "Días hábiles hasta el cierre del mes", "1", "días", 1, I, PRM, MEN, SOLO_COR, .25, "R06", "Medido", "Meta"),
    # ---------------------------------------------------------------- Aprendizaje
    ("APR-01", "APR-A", "Horas de capacitación", "Horas de capacitación dictadas por participante", "", "horas", 0, D, SUM, MEN, TODAS, .30, "R17", "Medido", "Meta"),
    ("APR-02", "APR-A", "Cobertura del plan de capacitación", "Participantes que completaron su curso", "Participantes programados", "%", 1, D, RAT, MEN, TODAS, .40, "R17", "Medido", "Meta"),
    ("APR-03", "APR-A", "Puestos clave con sucesor", "Puestos clave con sucesor listo o en desarrollo", "Puestos clave", "%", 1, D, ULT, TRI, TODAS, .30, "R08", "Medido", "Meta"),
    ("APR-04", "APR-B", "Clima laboral", "Respuestas favorables", "Respuestas válidas", "%", 1, D, ULT, SEM, TODAS, .40, "R08", "Medido", "Meta"),
    ("APR-05", "APR-B", "Rotación voluntaria", "Renuncias × 12 (anualizado)", "Colaboradores del mes", "%", 1, I, RAT, MEN, TODAS, .35, "R08", "Medido", "Meta"),
    ("APR-06", "APR-B", "Ausentismo", "Horas de ausencia", "Horas programadas", "%", 2, I, RAT, MEN, TODAS, .25, "R08", "Medido", "Meta"),
    ("APR-07", "APR-C", "Ahorro por mejora continua", "Ahorro validado por Finanzas", "", "S/", 0, D, SUM, MEN, TODAS, .45, "R16", "Medido", "Meta"),
    ("APR-08", "APR-C", "Ideas implementadas", "Ideas de mejora implementadas", "", "ideas", 0, D, SUM, MEN, TODAS, .25, "R16", "Medido", "Meta"),
    ("APR-09", "APR-C", "Procesos automatizados", "Procesos administrativos automatizados en el mes", "", "procesos", 0, D, SUM, MEN, SOLO_COR, .30, "R20", "Medido", "Meta"),
    ("APR-10", "APR-D", "Energía por tonelada", "Energía consumida (kWh)", "Toneladas producidas", "kWh/t", 1, I, RAT, MEN, NEG, .40, "R09", "Calculado", "Meta"),
    ("APR-11", "APR-D", "Residuos reciclados", "Toneladas de residuos recicladas", "Toneladas de residuos generadas", "%", 1, D, RAT, MEN, NEG, .30, "R09", "Calculado", "Meta"),
    ("APR-12", "APR-D", "Agua por tonelada", "Agua consumida (m³)", "Toneladas producidas", "m³/t", 2, I, RAT, MEN, NEG, .30, "R09", "Calculado", "Meta"),
]
INDICADORES = [dict(zip(CAMPOS, k)) for k in _K]

# Impacto en S/. tipo, regla de acumulación, ¿entra al total?, KPI que lo contiene, fórmula mensual por unidad
IMPACTO = {
    "FIN-01": ("EBITDA", SUM, 1, "", "(ventas reales − presupuestadas) × margen bruto % presupuestado"),
    "FIN-04": ("EBITDA", SUM, 1, "", "(margen bruto % real − presupuestado) × ventas reales"),
    "FIN-06": ("EBITDA", SUM, 1, "", "gasto operativo presupuestado − real, en soles"),
    "FIN-07": ("Caja", PRM, 1, "", "(meta − días reales) × ventas del mes / 30"),
    "FIN-08": ("Caja", PRM, 1, "", "(meta − días reales) × costo de ventas del mes / 30"),
    "FIN-09": ("Caja", PRM, 1, "", "(días reales − meta) × costo de ventas del mes / 30"),
    "FIN-03": ("EBITDA", SUM, 0, "FIN-01", "(venta real − meta) × margen bruto % presupuestado"),
    "CLI-06": ("EBITDA", SUM, 0, "FIN-01", "(venta real − meta) × margen bruto % presupuestado"),
    "CLI-07": ("EBITDA", SUM, 0, "FIN-01", "(venta real − meta) × margen bruto % presupuestado"),
    "PRO-02": ("EBITDA", SUM, 0, "FIN-04", "(meta − costo unitario real) × cajas producidas"),
    "PRO-03": ("EBITDA", SUM, 0, "PRO-02", "(meta − merma real) × toneladas procesadas × costo de producción por tonelada"),
    "APR-07": ("EBITDA", SUM, 0, "FIN-04", "ahorro real − meta"),
    "PRO-06": ("Caja", PRM, 0, "FIN-07", "(meta − % vencido real) × cuentas por cobrar"),
}

INICIATIVAS = [
    # código, nombre, unidad, responsable, sponsor, inicio, fin, presupuesto, KPI (el primero es el principal), ritmo, factor de costo
    ("INI-01", "Lanzamiento de la línea de snacks andinos horneados", "ALI", "R15", "R02", "2025-03-03", "2026-03-31", 6200000, ("FIN-03", "FIN-01"), 1.06, 0.97),
    ("INI-02", "Rediseño de precios y promociones por canal", "COR", "R01", "R10", "2025-06-02", "2026-06-30", 1450000, ("FIN-04", "FIN-05"), 0.93, 1.02),
    ("INI-03", "Renegociación de insumos críticos y coberturas de precio", "ALI", "R05", "R06", "2025-09-01", "2026-05-29", 480000, ("FIN-04", "PRO-02"), 1.05, 0.92),
    ("INI-04", "Presupuesto base cero en gasto comercial", "COR", "R07", "R06", "2026-01-05", "2026-10-30", 620000, ("FIN-06", "PRO-10"), 0.96, 0.95),
    ("INI-05", "Comité de cobranzas y límites de crédito por cliente", "HOG", "R14", "R06", "2026-02-02", "2026-11-30", 390000, ("FIN-07", "PRO-06"), 0.72, 0.88),
    ("INI-06", "Depuración de portafolio y saldos de baja rotación", "HOG", "R18", "R05", "2026-04-01", "2027-01-29", 540000, ("FIN-08",), 0.78, 1.04),
    ("INI-07", "Programa de pago a proveedores estratégicos", "COR", "R06", "R10", "2025-05-05", "2026-02-27", 350000, ("FIN-09",), 1.00, 0.98),
    ("INI-08", "Voz del cliente: encuesta y cierre de casos", "COR", "R02", "R01", "2025-04-01", "2026-04-30", 780000, ("CLI-01", "CLI-03"), 0.98, 1.01),
    ("INI-09", "Plan de fidelización de distribuidores", "HOG", "R01", "R10", "2026-01-12", "2026-12-18", 1250000, ("CLI-02",), 0.70, 0.90),
    ("INI-10", "Tienda en línea para bodegas", "COR", "R20", "R01", "2025-07-01", "2026-08-31", 2850000, ("CLI-06", "CLI-04"), 0.97, 1.09),
    ("INI-11", "Entrada a cuatro mercados de la región", "COR", "R03", "R10", "2025-08-04", "2026-12-31", 4300000, ("CLI-08", "CLI-07"), 0.80, 0.94),
    ("INI-12", "Certificaciones para exportar Cuidado del Hogar", "HOG", "R03", "R04", "2026-02-16", "2027-03-31", 960000, ("CLI-07", "CLI-09"), 0.74, 1.05),
    ("INI-13", "Expansión de rutas en el norte y el sur", "ALI", "R11", "R01", "2025-02-03", "2026-07-31", 3100000, ("CLI-11", "CLI-10"), 1.02, 1.00),
    ("INI-14", "Ejecución perfecta en punto de venta", "BEB", "R01", "R10", "2026-03-02", "2027-02-26", 1680000, ("CLI-12", "CLI-10"), 0.92, 0.98),
    ("INI-15", "Torre de control logística", "COR", "R18", "R05", "2025-10-01", "2026-09-30", 2400000, ("PRO-01", "CLI-12"), 0.90, 1.07),
    ("INI-16", "Reducción de merma en empaque", "ALI", "R13", "R04", "2025-03-17", "2026-02-27", 1150000, ("PRO-03", "PRO-02"), 1.04, 0.96),
    ("INI-17", "Nueva línea de envasado de Bebidas", "BEB", "R12", "R04", "2025-06-16", "2026-06-30", 18500000, ("PRO-07", "PRO-08"), 0.90, 1.12),
    ("INI-18", "Mantenimiento productivo total en Cuidado del Hogar", "HOG", "R19", "R04", "2025-09-15", "2026-11-30", 1350000, ("PRO-07", "PRO-09"), 0.88, 0.99),
    ("INI-19", "Cultura de seguridad basada en el comportamiento", "COR", "R09", "R04", "2025-01-13", "2026-06-30", 890000, ("PRO-04",), 1.03, 0.97),
    ("INI-20", "Planeamiento integrado de ventas y operaciones", "COR", "R07", "R05", "2025-04-14", "2026-05-29", 720000, ("PRO-11", "FIN-08"), 0.99, 0.95),
    ("INI-21", "Cierre contable en cinco días", "COR", "R06", "R10", "2025-08-18", "2026-08-31", 460000, ("PRO-12",), 1.05, 0.93),
    ("INI-22", "Escuela de líderes y plan de sucesión", "COR", "R17", "R08", "2025-05-19", "2026-12-18", 1100000, ("APR-03", "APR-02"), 0.93, 0.96),
    ("INI-23", "Plan de retención de personal operativo", "BEB", "R08", "R10", "2026-03-16", "2027-03-31", 870000, ("APR-05", "APR-06"), 0.84, 0.91),
    ("INI-24", "Automatización de procesos administrativos", "COR", "R20", "R07", "2025-07-14", "2026-12-18", 1380000, ("APR-09", "PRO-12"), 1.04, 0.98),
    ("INI-25", "Eficiencia energética y retorno de agua en plantas", "COR", "R09", "R04", "2025-03-10", "2026-10-30", 5200000, ("APR-10", "APR-12"), 1.02, 1.01),
    ("INI-26", "Red de reciclaje posconsumo", "BEB", "R09", "R02", "2026-01-19", "2027-06-30", 940000, ("APR-11",), 0.96, 0.97),
]
