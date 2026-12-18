# Control de gestión con Power BI: portafolio

Proyectos de analítica financiera de punta a punta —del libro de Excel al
informe de Power BI— con las cifras reconciliadas contra el P&L oficial. Los
datos son simulados: el repositorio no contiene ninguna cifra real.

**[Ver la web](https://moisesre.github.io/control-gestion-sap-powerbi/)**: los
casos, sus cifras y las páginas de los informes, sin instalar nada.

## Proyectos

| Proyecto | Qué resuelve | Stack |
|---|---|---|
| [`pl-sap-costes`](proyectos/pl-sap-costes/) | De un Excel simulado de resultados por centro de coste a un P&L reconciliado con el P&L oficial | Python, SQL Server, Power BI (PBIP), DAX |

Cada proyecto es autocontenido y tiene su propio README: qué contiene, cómo se
ejecuta, las decisiones de diseño y cómo se valida.

## Estructura

```
docs/            la web que sirve GitHub Pages
  assets/        CSS, JS de gráficos y fuentes propias
  cifras.json    generado por un proyecto; el HTML no lleva importes
  capturas/      páginas de los informes, generadas por un proyecto
proyectos/
  pl-sap-costes/ Excel simulado, carga a SQL Server, modelo de Power BI y pruebas
herramientas/
  auditar.py     auditoría mínima de lo publicable, en todo el repositorio
  publicar.py    publica el repositorio sin historial, con un único commit
```

**La frontera entre la web y los proyectos es una sola regla:** un proyecto no
edita las páginas de la web. Solo deposita en `docs/` lo que la web lee, sus
cifras y sus capturas, y lo hace con scripts versionados.

## Añadir un proyecto

1. Crear `proyectos/<nombre>/` con la misma forma: su `README.md`,
   `pyproject.toml`, código y pruebas.
2. Si tiene modelo de Power BI, añadirlo a `MODELOS` de
   [`herramientas/auditar.py`](herramientas/auditar.py). El texto del proyecto
   ya se audita sin registrarlo: la auditoría recorre todo lo que git publicaría.
3. Si sus datos de partida llegan a ser reales, añadir sus nombres a la lista local
   `herramientas/terminos_prohibidos.txt` (la ignora git) y mantener esos datos
   fuera del repositorio, en `proyectos/datos/`.
4. Añadir su fila a la tabla de arriba.

El `.gitignore` de la raíz ya cubre cualquier proyecto: libros de Excel (salvo el
simulado, por ruta exacta), `proyectos/datos/`, `.env` y la caché de Power BI.

## Uso

```bash
python -m http.server 8777 -d docs             # previsualizar la web
python herramientas/auditar.py                 # obligatorio antes de publicar
python herramientas/publicar.py --nombre control-gestion-sap-powerbi             # ensayo
python herramientas/publicar.py --nombre control-gestion-sap-powerbi --publicar --forzar
```

`auditar.py` busca en todo el texto que git publicaría los términos de
`herramientas/terminos_prohibidos.txt` —una lista local, ignorada por git, de
nombres reales que no pueden aparecer—, exige que todo fichero publicable esté
cubierto y comprueba que el modelo solo lea de los esquemas `core`, `pl` y `qa`.
`publicar.py` pasa esa auditoría y comprueba que las cifras de la web coinciden
con la base de SQL Server antes de subir nada. Para ejecutar el pipeline de un
proyecto, ver su README.
