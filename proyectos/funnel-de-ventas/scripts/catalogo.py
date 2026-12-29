"""Catálogos fijos del caso Vitarenor. Todo es ficticio: empresa, clientes, contactos y ejecutivos.

Aquí solo hay nombres y parámetros escritos en docs/supuestos.md. Lo que se simula está en generar_datos.py.
"""

# docs/supuestos.md §1 y §4
PARAMETROS = dict(
    empresa="Vitarenor", fecha_corte="2026-11-30", inicio_periodo="2024-12-01", inicio_saldo="2024-07-01",
    umbral_dias=90, plazo_meses=12, muestra_minima=20, minimo_aprobadas=5, cobertura_alta=0.25, cobertura_baja=0.50,
)

# código, nombre, probabilidad declarada, orden (§2). Es el único lugar donde se escriben las probabilidades.
ETAPAS = [
    ("A", "Exploración", 0.10, 1),
    ("B", "Levantamiento", 0.20, 2),
    ("C", "Propuesta", 0.35, 3),
    ("D", "En revisión", 0.55, 4),
    ("E", "Negociación", 0.75, 5),
    ("F", "Cierre", 0.90, 6),
    ("G", "Inicio de servicio", 1.00, 7),
]

# código, nombre, peso fijo en el forecast (vacío = usa la probabilidad de la etapa), orden
ESTADOS = [
    ("PRO", "En proceso", None, 1),
    ("STB", "Stand-by", 0, 2),
    ("APR", "Aprobado", 1, 3),
    ("REC", "Rechazado", 0, 4),
]

SEGMENTOS = [("LAB", "Laboratorios", 1), ("DIS", "Dispositivos y diagnóstico", 2)]

# código, nombre, aplica en LAB, aplica en DIS, valor mensual usual mínimo y máximo en S/ (§5)
SERVICIOS = [
    ("S01", "Estudios de mercado", 1, 1, 8000, 30000),
    ("S02", "Formación técnica", 1, 1, 4000, 15000),
    ("S03", "Eventos y congresos", 1, 1, 10000, 45000),
    ("S04", "Contenido educativo", 1, 1, 3000, 12000),
    ("S05", "Almacenamiento y despacho", 1, 1, 15000, 60000),
    ("S06", "Asuntos regulatorios", 1, 1, 5000, 18000),
    ("S07", "Farmacovigilancia", 1, 0, 6000, 25000),
    ("S08", "Ensayos de estabilidad", 1, 0, 12000, 50000),
    ("S09", "Mantenimiento de equipos", 0, 1, 8000, 35000),
    ("S10", "Analítica de datos", 1, 1, 5000, 20000),
]

# código, nombre, peso en el puntaje (§3), clientes con esa prioridad (20 %, 35 % y 45 % de 60)
PRIORIDADES = [("ALT", "Alta", 5, 12), ("MED", "Media", 2, 21), ("BAJ", "Baja", 1, 27)]

MOTIVOS = [("M1", "Precio"), ("M2", "Competidor"), ("M3", "Presupuesto del cliente"), ("M4", "Sin respuesta"),
           ("M5", "Alcance no cubierto"), ("M6", "Otro")]

# código, indicador, meta (§3)
METAS = [
    ("servicios_por_cliente", "Servicios por cliente", 2.0),
    ("cobertura", "Cobertura", 0.40),
    ("multiservicio", "Multiservicio", 0.55),
    ("tres_o_mas", "Tres o más servicios", 0.30),
]

EJECUTIVOS = [("EJ-00", "Sin asignar"), ("EJ-01", "Renata Olazo"), ("EJ-02", "Fabricio Yntema"), ("EJ-03", "Marisol Quevira"),
              ("EJ-04", "Tadeo Ferrizal"), ("EJ-05", "Ivanna Belaustre"), ("EJ-06", "Gonzalo Merivel")]

CLIENTES_LAB = [
    "Laboratorios Ardevia", "Laboratorios Belmoria", "Laboratorios Cordelva", "Laboratorios Dantiria", "Laboratorios Elvorante",
    "Laboratorios Fendaria", "Laboratorios Galdoria", "Laboratorios Hesperal", "Laboratorios Iridalba", "Laboratorios Jovantes",
    "Laboratorios Kelmaria", "Laboratorios Lorvenia", "Laboratorios Mirandela", "Laboratorios Norvalia", "Laboratorios Ostravel",
    "Morvania Pharma", "Nuvandra Pharma", "Orbelia Pharma", "Pravelia Pharma", "Quiventa Pharma", "Rovandia Pharma",
    "Selvaria Pharma", "Tavorela Pharma", "Ulvenia Pharma", "Vexoria Pharma", "Wendalia Pharma",
    "Farmacéutica Altobruma", "Farmacéutica Brisamar", "Farmacéutica Cieloverde", "Farmacéutica Dosfaros", "Farmacéutica Estrelada",
    "Farmacéutica Granalba", "Farmacéutica Islaclara", "Farmacéutica Lunaria",
    "Biotec Zarandela", "Biotec Yelmora", "Biotec Xaraluz", "Biotec Velamora",
]
CLIENTES_DIS = [
    "Arvenza Medical", "Brontia Medical", "Calidria Medical", "Dravena Medical", "Esquilia Medical", "Fulgoria Medical", "Gravelia Medical",
    "Diagnóstica Halvera", "Diagnóstica Ismenia", "Diagnóstica Jacarel", "Diagnóstica Kioval", "Diagnóstica Lumbrel", "Diagnóstica Monteluz",
    "Dispositivos Nerval", "Dispositivos Olmaria", "Dispositivos Prismar", "Dispositivos Quendal",
    "Equipos Clínicos Rialva", "Equipos Clínicos Solenor", "Equipos Clínicos Tresolmos", "Equipos Clínicos Umbrales", "Equipos Clínicos Vandoral",
]

CARGOS = ["Gerencia de Marketing", "Gerencia Médica", "Dirección Técnica", "Jefatura de Compras", "Jefatura de Operaciones", "Jefatura de Calidad"]

CONTACTOS = [
    "Abril Santibarro", "Adrián Colmera", "Aitana Velarmino", "Alonso Brizuela Mor", "Amparo Listrán", "Ariadna Pomareda Luz",
    "Baltasar Ocrán", "Belén Tarazeda", "Benicio Almuria", "Camila Rosandel", "Ciro Montebruno", "Clarisa Univel",
    "Damián Esquerola", "Delfina Arbizona", "Dorian Valcuerna", "Elisa Monterrubia", "Emiliano Sarcedo", "Estela Guarnizal",
    "Facundo Lirial", "Fátima Oyarbel", "Florencia Badenar", "Gael Tormesal", "Genoveva Isturia", "Germán Pradovel",
    "Helena Corvalde", "Horacio Zumaral", "Ignacia Belmar Sol", "Iker Fontirroja", "Irene Castelbrún", "Joaquín Almenaro",
    "Julieta Orbezal", "Lautaro Vidurri", "Leandro Espinar Roa", "Leonor Quintavel", "Lisandro Beraún Paz", "Lorena Tisnado Rey",
    "Macarena Uribal", "Marcelo Dovaral", "Martina Escobedal", "Matilde Rocaverde", "Mauro Landazul", "Micaela Trevijal",
    "Nahuel Ormaeche", "Natalia Serravel", "Nicanor Balderal", "Noelia Francovar", "Octavio Lumbral", "Olivia Zarumal",
    "Patricio Nebral", "Pilar Andueza Sol", "Rafaela Montiveral", "Ramiro Costafina", "Regina Valdelomo", "Rodolfo Iturrial",
    "Samanta Peralvo", "Silvano Arcediel", "Tamara Buenrostro Gil", "Teodoro Navascal", "Úrsula Medranel", "Vicente Olivarra",
]

# servicios que aplican a cada segmento
APLICA = {"LAB": [s[0] for s in SERVICIOS if s[2]], "DIS": [s[0] for s in SERVICIOS if s[3]]}

assert len(CLIENTES_LAB) == 38 and len(CLIENTES_DIS) == 22 and len(CONTACTOS) == 60
assert len(set(CLIENTES_LAB + CLIENTES_DIS)) == 60 and len(set(CONTACTOS)) == 60
assert len(APLICA["LAB"]) == 9 and len(APLICA["DIS"]) == 8
