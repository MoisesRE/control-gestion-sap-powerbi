# P&L por centros de coste: Excel simulado → SQL Server → Power BI

Un informe de control de gestión de punta a punta: un libro de Excel con el
resultado por escenario, centro de coste y cuenta; una base SQL Server que lo
modela en estrella y vigila que cuadre; y un informe de Power BI de cinco
páginas sobre ella. **Todos los datos son simulados** (2025 y 2026), de modo
que el repositorio no contiene ninguna cifra real.

```
datos/fuente_simulada.xlsx  →  SQL Server (finanzas_pl)  →  Power BI (PBIP)
        ▲                                                         │
datos/catalogo/*.csv                                              ▼
scripts/generar_excel.py                              docs/cifras.json + capturas
```

## Qué contiene

La carpeta `datos/` (catálogo y Excel) no se publica en este repositorio; aquí se describe
para que se entienda el flujo completo.

| Pieza | Dónde | Qué hace |
|---|---|---|
| Catálogo | `datos/catalogo/*.csv` | 88 centros, 152 cuentas con su línea del P&L, 4 escenarios y 24 meses. Es lo único que no se simula |
| Generador | `scripts/generar_excel.py` | Simula los importes con semilla fija y escribe `datos/fuente_simulada.xlsx`; el libro sale idéntico byte a byte en cada ejecución |
| Excel | `datos/fuente_simulada.xlsx` | Siete hojas: `Centros`, `Cuentas`, `Escenarios`, `Calendario`, `Resultado` (57.330 filas), `Apuntes` (99.031) y `PL_Oficial` (336) |
| Base | `sql_server/*.sql` | Esquemas `core` (estrella), `pl` (vistas del P&L) y `qa` (el P&L oficial y los controles) |
| Carga | `src/finanzas_etl/carga_sqlserver.py` | Lee el Excel, crea la base y carga con `pyodbc`, en una transacción; falla si los totales no cuadran con el libro |
| Informe | `powerbi/` | Proyecto PBIP: modelo semántico en TMDL (7 tablas importadas más una calculada, 48 medidas) e informe PBIR de cinco páginas |
| Cifras de la web | `scripts/generar_cifras_web.py` | Genera `docs/cifras.json` desde las vistas y se niega si algún control `qa.v_control_*` descuadra |

## Cómo se ejecuta

### Abrir el informe (sin SQL Server)

Solo necesitas Windows y Power BI Desktop.

- **Con los datos ya cargados:** descarga y abre [`PlCentrosDeCoste_Demo.pbix`](https://github.com/MoisesRE/control-gestion-sap-powerbi/releases/download/pl-centros-de-coste-v1/PlCentrosDeCoste_Demo.pbix).
- **Cargando los datos tú:** descarga la plantilla [`PlCentrosDeCoste_Plantilla.pbit`](https://github.com/MoisesRE/control-gestion-sap-powerbi/releases/download/pl-centros-de-coste-v1/PlCentrosDeCoste_Plantilla.pbit)
  y [`pl-centros-de-coste-datos.zip`](https://github.com/MoisesRE/control-gestion-sap-powerbi/releases/download/pl-centros-de-coste-v1/pl-centros-de-coste-datos.zip). Descomprime el ZIP, abre la
  plantilla e indica en `CarpetaDatos` la ruta de su carpeta `datos`, por ejemplo
  `C:\Datos\pl-centros-de-coste\datos\`. Más detalle en
  [`plantilla_csv/COMO_USAR.md`](plantilla_csv/COMO_USAR.md).

### Cargar la base en SQL Server

Estos pasos necesitan la carpeta `datos/`, que no se publica: sin ella no funcionan ni
`generar_excel.py` ni la carga. El ZIP de datos no la sustituye, porque trae las tablas del
modelo ya listas y no el Excel de origen.

Requisitos: Python 3.11+, SQL Server (probado con 2025 Express, instancia por
defecto, autenticación de Windows) y el *ODBC Driver 18 for SQL Server*. Para el
informe, Power BI Desktop con PBIP, TMDL y PBIR activados.

```powershell
pip install -e .[dev]                       # desde proyectos/pl-centros-de-coste
python scripts/generar_excel.py             # opcional: regenera el Excel (≈1 min)
cd src; python -m finanzas_etl.carga_sqlserver --recrear   # crea y carga finanzas_pl (≈30 s)
cd ..; python scripts/generar_cifras_web.py                # cifras de la web
start powerbi/ResultadoFinanciero.pbip      # refrescar en Power BI Desktop
$env:PYTHONPATH = "src"; python -m pytest -o addopts="" -q tests/test_modelo_semantico.py
```

`carga_sqlserver` acepta `--servidor` y `--base` (o `FINANZAS_SQLSERVER_SERVIDOR`
y `FINANZAS_SQLSERVER_BASE`). El modelo de Power BI lee de los parámetros
`Servidor` y `BaseDatos`, por defecto `localhost` y `finanzas_pl`.

`tests/test_modelo_semantico.py` es la única prueba que se puede ejecutar completa solo con
este repositorio. Las demás dependen de `datos/`, de SQL Server o de archivos que no se
publican. Las pruebas de la carga crean y borran una base `finanzas_pl_pruebas`; sin SQL
Server se saltan.

## El informe

| Página | Responde a |
|---|---|
| Estado de resultados | El P&L con el formato oficial de 31 líneas: el mes y el acumulado |
| Cuenta de resultados | El P&L por grupo de gasto y mes, con el acumulado del ejercicio |
| Ejecución presupuestaria | Real contra presupuesto, con el recorte de periodos a la vista |
| Análisis por centro | Ranking, dispersión ingresos-margen y detalle por centro |
| Control y reconciliación | El cuadre contra el P&L oficial y entre las dos tablas de hechos |

Los márgenes simulados son 9,0 % (presupuesto 2025), 2,4 % (real 2025), 10,9 %
(presupuesto 2026) y 7,6 % (real 2026).

## Decisiones

- **Simulado de punta a punta, sin anonimización.** Si nada es real no hay nada
  que ocultar. El libro real de partida ya no se lee ni vive en el repositorio.
- **Todo en céntimos enteros.** La simulación se calcula en céntimos, de modo
  que los cuadres son exactos: los apuntes suman al céntimo el resultado real, y
  `PL_Oficial` suma al céntimo el resultado de cada escenario.
- **El esquema impone las reglas.** Claves primarias y foráneas, `CHECK` de
  negocio e importes `decimal(18, 2)`; los booleanos son `bit`. Lo que no
  puede ser falso no se documenta: se rechaza al cargar.
- **Controles como vistas vacías.** `qa.v_control_*` devuelven filas solo si algo
  descuadra (reconciliación contra `qa.pl_oficial`, perímetro de ingresos, cuadre
  de hechos, ejercicio coherente, cobertura de periodos y orden del P&L). La
  carga y el generador de cifras las ejecutan y se niegan a seguir si fallan.
- **Dos tablas de hechos y una medida que lo vigila.** `Resultado` (escenario ×
  mes × centro × cuenta) y `Apuntes` (el detalle del real). Una medida que sume
  las dos contaría el real dos veces; `Cuadre de Hechos` compara ambas dentro de
  los escenarios reales y debe dar cero.
- **El modelo lee de `core` y de `qa`, no de las vistas de `pl`**, con la consulta
  escrita en cada partición: el repositorio deja ver exactamente qué sale de la
  base. Las vistas de `pl` alimentan las pruebas, `validacion.dax` y la web.
- **Perímetro de ingresos = grupo `Ingresos`**, no `es_ingreso`: este incluye
  `Ingresos Diversos`, que la línea Ingresos del P&L oficial no contiene.
- **Los importes del dashboard no están en el HTML.** Salen de la base por
  `generar_cifras_web.py` a `docs/cifras.json`, y la puerta de publicación falla
  si ese fichero no coincide con la base.
- **Sin marca de «simulado» en el modelo.** Con todo simulado no distinguía nada;
  se quitó la columna `es_simulado`.

## Validación

- `tests/test_excel_simulado.py`: cuadres al céntimo, doce meses por escenario,
  volumen, verosimilitud y reproducibilidad del libro.
- `tests/test_carga_sqlserver.py`: DDL, idempotencia, controles y que las
  consultas de las particiones de Power BI devuelvan las columnas del modelo.
- `tests/test_modelo_semantico.py`: el TMDL (tablas, 48 medidas, relaciones y
  origen SQL Server).
- `tests/test_cifras_web.py`: `docs/cifras.json` frente a la cuenta de resultados
  simulada.
- `tests/test_auditoria.py`: la auditoría de lo publicable.
- `powerbi/validacion.dax`: las medidas del informe contra las vistas de SQL Server.

## Estructura

```
plantilla_csv/         el mismo informe, leyendo CSV en vez de SQL Server
powerbi/               PBIP: modelo semántico (TMDL), informe (PBIR), validacion.dax
scripts/               generar_excel, generar_cifras_web, exportar_web, crear_plantilla_csv,
                       capturar_informe, normalizar_pbip
sql_server/            DDL: base, esquemas, tablas y vistas
src/finanzas_etl/      carga_sqlserver, config, logging_setup
tests/
```

La web (`docs/`) y las herramientas de publicación (`herramientas/`) viven en la
raíz del repositorio; ver [su README](../../README.md).
