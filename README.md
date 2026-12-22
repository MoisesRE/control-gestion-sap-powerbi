# Portafolio de control de gestión · Moisés Retuerto

Tres casos de control de gestión y planeamiento financiero hechos de punta a punta con
SQL Server, Power BI y Python, cada uno con un tablero que se puede usar en el navegador.

**[Ver el portafolio](https://moisesre.github.io/control-gestion-sap-powerbi/)**

[![Seguimiento del plan estratégico: vista principal del informe](docs/media/planeamiento-estrategico/capturas/01_vista_principal.webp)](https://moisesre.github.io/control-gestion-sap-powerbi/proyectos/planeamiento-estrategico/)

## Los casos

| Caso | Pregunta que responde | Informe | Ver |
|---|---|---|---|
| **Seguimiento del plan estratégico** | ¿Qué iniciativas van atrasadas, en qué unidad se concentra el atraso y qué KPI no llegan a su meta? | 4 páginas, 48 medidas DAX | [Tablero](https://moisesre.github.io/control-gestion-sap-powerbi/proyectos/planeamiento-estrategico/) · [Código](proyectos/planeamiento-estrategico/README.md) · [Descargas](https://github.com/MoisesRE/control-gestion-sap-powerbi/releases/tag/planeamiento-estrategico-v1) |
| **P&L por centros de coste** | ¿Por qué el resultado se aparta del presupuesto y qué centros y cuentas lo explican? | 5 páginas, 48 medidas DAX | [Tablero](https://moisesre.github.io/control-gestion-sap-powerbi/proyectos/pl-centros-de-coste/) · [Código](proyectos/pl-centros-de-coste/README.md) · [Descargas](https://github.com/MoisesRE/control-gestion-sap-powerbi/releases/tag/pl-centros-de-coste-v1) |
| **Resultados comerciales** | ¿Con cuánto cerramos el mes y el año, y la variación viene de precio, volumen o mix? | 6 páginas, 94 medidas DAX | [Tablero](https://moisesre.github.io/control-gestion-sap-powerbi/proyectos/resultados-comerciales/) · [Código](proyectos/resultados-comerciales/README.md) · [Descargas](https://github.com/MoisesRE/control-gestion-sap-powerbi/releases/tag/resultados-comerciales-v1) |

## Cómo probarlos

- **Sin instalar nada:** abre el tablero de cualquier caso en la web.
- **En Power BI Desktop, lo más rápido:** descarga el `.pbix` de demostración, que ya trae
  los datos.
- **En Power BI Desktop, cargando los datos:** descarga la plantilla `.pbit` y el ZIP de
  datos. Al abrirla, indica en `CarpetaDatos` la ruta de la carpeta `datos` del ZIP
  descomprimido. No hace falta SQL Server.

Los archivos de origen de la carga a SQL Server no se publican. El código SQL y Python está
completo para leerlo, pero la base no se puede reconstruir solo con este repositorio.

## Qué hay en el repositorio

| Carpeta | Contenido |
|---|---|
| [`proyectos/`](proyectos) | El código de cada caso: SQL, scripts y el informe de Power BI en texto (PBIP), en versión SQL Server (`powerbi/`) y en versión CSV (`plantilla_csv/`) |
| [`docs/`](docs) | La web: portada, páginas de los casos y sus datos |
| [`docs/assets/js/tablero/`](docs/assets/js/tablero/LEEME.md) | El motor de los tableros: calcula las medidas en el navegador, sin servidor |
| [`herramientas/`](herramientas) | Scripts para sincronizar, verificar y auditar lo que se publica |
| [`plantillas/`](plantillas) | Base para añadir un caso nuevo |
| [`DISENO.md`](DISENO.md) | Sistema de diseño de la web |

Para comprobar que las cifras de control de un tablero cuadran (Node.js 18 o superior):

```
node herramientas/verificar_tablero.js --slug pl-centros-de-coste
```

## Sobre los datos

Las empresas, las personas y los importes son ficticios. Los importes del P&L están simulados
por completo; los otros dos casos parten de datos reales anonimizados. Cada README explica el
suyo.

## Contacto

[LinkedIn](https://www.linkedin.com/in/moises-retuerto-b5882747/) · [Portafolio](https://moisesre.github.io/control-gestion-sap-powerbi/)
