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

| Pieza | Dónde | Qué hace |
|---|---|---|
| Catálogo | `datos/catalogo/*.csv` | 88 centros, 152 cuentas con su línea del P&L, 4 escenarios y 24 meses. Los nombres de los centros son ficticios. Está incluido en el repositorio |
| Generador | `scripts/generar_excel.py` | Simula los importes con semilla fija y escribe `datos/fuente_simulada.xlsx`; el libro sale idéntico byte a byte en cada ejecución |
| Excel | `datos/fuente_simulada.xlsx` | Siete hojas: `Centros`, `Cuentas`, `Escenarios`, `Calendario`, `Resultado` (57.330 filas), `Apuntes` (99.031) y `PL_Oficial` (336) |
| Base | `sql_server/*.sql` | Esquemas `core` (estrella), `pl` (vistas del P&L) y `qa` (el P&L oficial y los controles) |
| Carga | `src/finanzas_etl/carga_sqlserver.py` | Lee el Excel, crea la base y carga con `pyodbc`, en una transacción; falla si los totales no cuadran con el libro |
| Informe | `powerbi/` | Proyecto PBIP: modelo semántico en TMDL (7 tablas importadas más una calculada, 48 medidas) e informe PBIR de cinco páginas |
| Cifras de la web | `scripts/generar_cifras_web.py` | Genera `docs/cifras.json` desde las vistas y se niega si algún control `qa.v_control_*` descuadra |

## Cómo se ejecuta

Requisitos: Python 3.11+, SQL Server (probado con 2025 Express, instancia por
defecto, autenticación de Windows) y el *ODBC Driver 18 for SQL Server*. Para el
informe, Power BI Desktop con PBIP, TMDL y PBIR activados.

```powershell
pip install -e .[dev]                       # desde la carpeta de este proyecto
python scripts/generar_excel.py             # crea el Excel desde el catálogo (≈1 min)
cd src; python -m finanzas_etl.carga_sqlserver --recrear   # crea y carga finanzas_pl (≈30 s)
cd ..; python scripts/generar_cifras_web.py                # cifras de la web
start powerbi/ResultadoFinanciero.pbip      # refrescar en Power BI Desktop
$env:PYTHONPATH = "src"; python -m pytest -o addopts="" -q # pruebas
```

En un clon del repositorio hay que empezar por `generar_excel.py`: el Excel no se
versiona porque sale idéntico del catálogo. `--recrear` borra la base `finanzas_pl` si
ya existe, después de pedir su nombre (`--sin-preguntar` lo omite); usa `--base` para cargar en otra.

`carga_sqlserver` acepta `--servidor` y `--base` (o `FINANZAS_SQLSERVER_SERVIDOR`
y `FINANZAS_SQLSERVER_BASE`). El modelo de Power BI lee de los parámetros
`Servidor` y `BaseDatos`, por defecto `localhost` y `finanzas_pl`.

Las pruebas de la carga crean y borran una base `finanzas_pl_pruebas`; sin SQL
Server esas pruebas se saltan.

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
- `tests/test_auditoria.py`: la puerta de publicación del repositorio anterior; se salta si no está.
- `powerbi/validacion.dax`: las medidas del informe contra las vistas de SQL Server.

## Estructura

```
datos/catalogo/        dimensiones versionadas (semilla del generador)
datos/fuente_simulada.xlsx
powerbi/               PBIP: modelo semántico (TMDL), informe (PBIR), validacion.dax
scripts/               generar_excel, generar_cifras_web, capturar_informe, normalizar_pbip
sql_server/            DDL: base, esquemas, tablas y vistas
src/finanzas_etl/      carga_sqlserver, config, logging_setup
tests/
```

`docs/` (cifras y capturas) se genera con los scripts. La web lee otro archivo:
`scripts/exportar_web.py` escribe el `modelo.json` del tablero en el `docs/` del sitio.
