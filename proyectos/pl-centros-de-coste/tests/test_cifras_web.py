"""Pruebas de las cifras que publica el dashboard de GitHub Pages.

El dashboard es la pieza que se lee sin clonar el repositorio ni instalar nada,
de modo que sus cifras son las mas expuestas del proyecto y las unicas que un
reclutador va a ver con seguridad. Estas pruebas las fijan contra **la tabla
oficial**, escrita a mano aqui, y no contra la base: una prueba que volviese a
consultar SQL Server no podria detectar que el JSON versionado se quedo viejo,
porque regeneraria la respuesta correcta en el momento de comprobarla.

Por eso corren sin base de datos. Lo que verifican es el artefacto publicado.
"""

from __future__ import annotations

import json
import re
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parents[1]
#: La web vive en la raiz del repositorio, dos niveles por encima del proyecto.
CIFRAS = RAIZ.parents[1] / "docs" / "cifras.json"

#: La cuenta de resultados por escenario, tal y como la generan el Excel simulado
#: y `pl.v_pl_resumen` en SQL Server (las mismas cifras que fija
#: `test_excel_simulado.py` y que reconcilia `powerbi/validacion.dax`). Los
#: costes van en negativo, que es el convenio de signo de SAP; la vista los
#: expone en positivo para presentarlos, y el dashboard tiene que coincidir con
#: esta tabla.
OFICIAL = {
    "P2025": {"periodos": 12, "ingresos": 75_985_459.25, "costes": -69_634_434.58,
              "resultado": 6_807_290.96, "margen_pct": 8.96},
    "R2025": {"periodos": 12, "ingresos": 70_110_634.59, "costes": -68_850_900.04,
              "resultado": 1_687_643.68, "margen_pct": 2.41},
    "P2026": {"periodos": 12, "ingresos": 76_435_821.21, "costes": -68_570_576.41,
              "resultado": 8_331_509.08, "margen_pct": 10.90},
    "R2026": {"periodos": 12, "ingresos": 73_138_146.42, "costes": -68_022_875.87,
              "resultado": 5_546_012.94, "margen_pct": 7.58},
}

#: Un centimo: la precision a la que el pipeline reconcilia. No es una
#: tolerancia elegida, es la unidad en la que estan expresados los importes.
CENTIMO = 0.005

#: Tolerancia al comparar una suma hecha en Python con un total agregado por
#: SQL Server. El total lo calcula el motor sobre `decimal` y no pierde
#: precision; la suma de este lado recorre hasta 46 dobles de magnitud 1e7, de
#: modo que el error relativo esta acotado por n*eps*suma, unos 7e-7. Se deja
#: en 1e-4, tres ordenes por encima de esa cota y cuatro por debajo del
#: centimo: no puede esconder un descuadre real ni fallar por el redondeo.
#:
#: Es el mismo motivo por el que los importes son `numeric(18,2)` en la base y
#: no coma flotante: aqui no se puede exigir igualdad exacta precisamente
#: porque esto es Python y alli si se puede.
ERROR_SUMA_FLOTANTE = 1e-4


@pytest.fixture(scope="module")
def cifras() -> dict:
    if not CIFRAS.is_file():
        pytest.skip(f"no existe {CIFRAS.name}: generarlo con scripts/generar_cifras_web.py")
    return json.loads(CIFRAS.read_text(encoding="utf-8"))


def por_escenario(cifras: dict) -> dict[str, dict]:
    return {e["escenario_clave"]: e for e in cifras["escenarios"]}


class TestReconciliaContraLaCifraOficial:
    """El criterio del proyecto: toda cifra publicada coincide con la oficial."""

    def test_estan_los_cuatro_escenarios_y_solo_esos(self, cifras):
        assert set(por_escenario(cifras)) == set(OFICIAL)

    @pytest.mark.parametrize("clave", sorted(OFICIAL))
    def test_la_cuenta_de_resultados_coincide_al_centimo(self, cifras, clave):
        publicado = por_escenario(cifras)[clave]
        esperado = OFICIAL[clave]
        assert publicado["periodos"] == esperado["periodos"]
        # La vista expone el coste en positivo para presentarlo; la tabla
        # oficial conserva el signo de SAP.
        assert abs(-publicado["costes"] - esperado["costes"]) < CENTIMO
        for campo in ("ingresos", "resultado", "margen_pct"):
            assert abs(publicado[campo] - esperado[campo]) < CENTIMO, campo

    def test_la_ejecucion_presupuestaria_reproduce_lo_publicado(self, cifras):
        """Real sobre presupuesto de ingresos: 92,3% en 2025 y 95,7% en 2026."""
        ejecucion = {e["ejercicio"]: e for e in cifras["ejecucion"]}
        assert round(ejecucion[2025]["ejecucion_pct"], 1) == 92.3
        assert round(ejecucion[2026]["ejecucion_pct"], 1) == 95.7

    def test_con_doce_periodos_el_recorte_no_cambia_la_ejecucion(self, cifras):
        """Los dos reales cubren el ejercicio entero, asi que no hay nada que recortar.

        El JSON conserva las dos cifras (con y sin recorte) porque la medida del
        informe recorta cuando un real en curso cubre menos meses; aqui deben
        coincidir.
        """
        for fila in cifras["ejecucion"]:
            assert fila["periodos_comparables"] == fila["periodos_totales"] == 12
            assert fila["ejecucion_pct"] == fila["ejecucion_pct_sin_recorte"]

    def test_la_reconciliacion_contra_la_maqueta_cuadra(self, cifras):
        """Los cuatro escenarios tienen su P&L oficial en el Excel y cuadran."""
        filas = {r["escenario_clave"]: r for r in cifras["reconciliacion"]}
        assert set(filas) == set(OFICIAL)
        for clave, fila in filas.items():
            assert abs(fila["diferencia"]) <= fila["tolerancia"], clave


class TestCoherenciaInterna:
    """Los bloques del JSON se calculan por separado y tienen que cuadrar.

    Es el mismo argumento que el de medir una cifra en SQL y en DAX: dos
    caminos independientes que coinciden no pueden estar los dos mal del mismo
    modo. Aqui el total del escenario viene de una agregacion y el detalle de
    otra, de modo que un perimetro mal puesto en una de las dos sale aqui.
    """

    @pytest.mark.parametrize("clave", sorted(OFICIAL))
    def test_el_detalle_mensual_suma_el_total_del_escenario(self, cifras, clave):
        total = por_escenario(cifras)[clave]["resultado"]
        mensual = sum(m["resultado"] for m in cifras["mensual"]
                      if m["escenario_clave"] == clave)
        assert abs(mensual - total) < ERROR_SUMA_FLOTANTE

    @pytest.mark.parametrize("clave", sorted(OFICIAL))
    def test_el_coste_por_grupo_suma_el_coste_total(self, cifras, clave):
        """El desglose publicado es exhaustivo: no hay un "otros" sin etiquetar.

        Se agrupa por linea del P&L y no por ambito porque la taxonomia interna
        se generaliza al anonimizar y queda en dos o tres categorias. El grupo
        de gasto son veintisiete y describen la estructura de coste real.
        """
        total = por_escenario(cifras)[clave]["costes"]
        por_grupo = sum(g["costes"] for g in cifras["coste_por_grupo"]
                        if g["escenario_clave"] == clave)
        assert abs(por_grupo - total) < ERROR_SUMA_FLOTANTE

    #: El unico grupo del perimetro de coste que puede salir negativo. No es
    #: un gasto sino el neto de un resultado, y en los dos ejercicios reales
    #: fue una ganancia. En el P&L oficial tiene linea propia por eso mismo.
    GRUPO_DE_SIGNO_LIBRE = "Diferencia de Cambio"

    @pytest.mark.parametrize("clave", sorted(OFICIAL))
    def test_solo_el_tipo_de_cambio_puede_salir_negativo(self, cifras, clave):
        """Un gasto negativo seria un ingreso colado en el perimetro de coste.

        La primera version de esta prueba exigia que **ningun** grupo saliese
        negativo, y fallo: la diferencia de cambio se clasifica fuera de los
        ingresos pero es el neto de un resultado, de modo que puede ser una
        ganancia. Se corrigio la afirmacion, no el dato.
        """
        grupos = [g for g in cifras["coste_por_grupo"] if g["escenario_clave"] == clave]
        assert grupos, "sin grupos, el control no demostraria nada"
        negativos = {g["grupo"] for g in grupos if g["costes"] < 0}
        assert negativos <= {self.GRUPO_DE_SIGNO_LIBRE}

    @pytest.mark.parametrize("clave", sorted(OFICIAL))
    def test_los_periodos_del_detalle_son_los_del_escenario(self, cifras, clave):
        esperados = OFICIAL[clave]["periodos"]
        periodos = {m["periodo"] for m in cifras["mensual"]
                    if m["escenario_clave"] == clave}
        assert len(periodos) == esperados
        assert periodos == set(range(1, esperados + 1))

    @pytest.mark.parametrize("clave", sorted(OFICIAL))
    def test_el_top_de_centros_no_supera_el_coste_total(self, cifras, clave):
        """Un detalle que superase su total delataria un grano duplicado."""
        total = por_escenario(cifras)[clave]["costes"]
        top = sum(c["costes"] for c in cifras["centros"]
                  if c["escenario_clave"] == clave)
        assert 0 < top <= total + ERROR_SUMA_FLOTANTE


class TestLoQueSePublicaLlevaCodigosDeCentroDelCatalogo:
    """La ultima barrera, sobre el artefacto y no sobre el proceso.

    La auditoria de `scripts/auditar_powerbi.py` recorre este fichero buscando
    valores del origen. Esto es mas estrecho y mas barato: comprueba que la
    forma de lo publicado es la del pseudonimo, de modo que un volcado hecho
    contra otra base -- una sin el `CHECK` de la etapa 2 -- no pasaria.
    """

    PSEUDONIMO = re.compile(r"^CC-\d+$")

    def test_todo_centro_publicado_lleva_pseudonimo(self, cifras):
        codigos = {c["ceco_codigo"] for c in cifras["centros"]}
        assert codigos, "sin centros, el control no demostraria nada"
        malos = {c for c in codigos if not self.PSEUDONIMO.match(c)}
        assert not malos, f"codigos sin pseudonimizar: {sorted(malos)}"

    def test_declara_de_donde_salen_las_cifras(self, cifras):
        """Sin la procedencia, el JSON seria indistinguible de cifras a mano."""
        assert cifras["origen"]["perimetro_ingresos"] == "Ingresos"
        assert "pl.v_pl_resumen" in cifras["origen"]["vistas"]
        assert cifras["generado_utc"]


class TestElEstadoDeResultadosOficial:
    """Las siete lineas con las que el dashboard compone el P&L de 31 filas.

    Se publican las lineas y no las 31 filas porque los subtotales no son un
    dato: son aritmetica sobre estas siete. Publicarlos calculados obligaria a
    mantener la misma formula en el generador y en la pagina, y a que las dos
    copias no divergieran nunca.

    El mapeo de grupo a linea es el de `Cuenta[Orden Linea Oficial]` del modelo
    semantico, verificado contra el libro de Control de Gestion. Estas pruebas
    comprueban la propiedad que lo sostiene -- que las siete forman una
    particion exhaustiva y disjunta del hecho -- que es lo que hace que el
    estado de resultados cuadre con el resultado del ejercicio.
    """

    LINEAS = (
        "Ingresos",
        "Costos Ventas",
        "Gastos Administración/Ventas",
        "Depreciacion",
        "I/E. Excepcionales",
        "I/E. Financieros",
        "Tipo de Cambio",
    )

    def lineas_de(self, cifras: dict, clave: str) -> dict[str, float]:
        """Las siete lineas del escenario, con cero donde no hay ninguna fila.

        Un escenario puede no traer una linea entera, y es correcto: los dos
        presupuestos no presupuestan diferencia de cambio, de modo que `Tipo de
        Cambio` no existe para ellos. Se resuelve a cero explicito y no se deja
        ausente, porque la pagina tiene que ensenar "0" y no un hueco: un hueco
        no distingue "no aplica" de "no cargo".
        """
        totales = dict.fromkeys(self.LINEAS, 0.0)
        for fila in cifras["pl_oficial"]:
            if fila["escenario_clave"] == clave:
                totales[fila["linea"]] += fila["importe"]
        return totales

    def test_no_aparece_ninguna_linea_fuera_de_las_siete(self, cifras):
        assert {f["linea"] for f in cifras["pl_oficial"]} <= set(self.LINEAS)

    def test_el_tipo_de_cambio_esta_en_los_cuatro_escenarios(self, cifras):
        """El Excel simulado trae diferencia de cambio tambien en los presupuestos."""
        con_tipo_cambio = {
            f["escenario_clave"] for f in cifras["pl_oficial"] if f["linea"] == "Tipo de Cambio"
        }
        assert con_tipo_cambio == set(OFICIAL)

    @pytest.mark.parametrize("clave", sorted(OFICIAL))
    def test_las_siete_lineas_suman_el_resultado(self, cifras, clave):
        """La particion es exhaustiva: no se pierde ni se duplica un centimo.

        Si una cuenta cayese en dos lineas, o en ninguna, esta suma se separaria
        del resultado del escenario y el estado de resultados dejaria de cuadrar.
        """
        suma = sum(self.lineas_de(cifras, clave).values())
        assert abs(suma - OFICIAL[clave]["resultado"]) < ERROR_SUMA_FLOTANTE

    @pytest.mark.parametrize("clave", sorted(OFICIAL))
    def test_la_linea_de_ingresos_es_el_perimetro_oficial(self, cifras, clave):
        """La primera linea tiene que ser la que reconcilia contra la maqueta."""
        ingresos = self.lineas_de(cifras, clave)["Ingresos"]
        assert abs(ingresos - OFICIAL[clave]["ingresos"]) < ERROR_SUMA_FLOTANTE

    @pytest.mark.parametrize("clave", sorted(OFICIAL))
    def test_el_estado_de_resultados_compuesto_cierra_en_el_resultado(self, cifras, clave):
        """Replica la cascada de subtotales de la medida `Importe PL` del modelo.

        Es el tercer camino independiente a la misma cifra: SQL Server la
        agrega, DAX la recompone en VertiPaq y esto la recompone en Python. Un
        error de modelado tendria que repetirse identico en los tres.
        """
        linea = self.lineas_de(cifras, clave)
        bruta = linea["Ingresos"] + linea["Costos Ventas"]
        operativa = (
            bruta + linea["Gastos Administración/Ventas"] + linea["Depreciacion"]
            + linea["I/E. Excepcionales"]
        )
        neta_total = operativa + linea["I/E. Financieros"] + linea["Tipo de Cambio"]
        assert abs(neta_total - OFICIAL[clave]["resultado"]) < ERROR_SUMA_FLOTANTE

    @pytest.mark.parametrize("clave", sorted(OFICIAL))
    def test_cada_periodo_del_escenario_trae_sus_lineas(self, cifras, clave):
        periodos = {f["periodo"] for f in cifras["pl_oficial"] if f["escenario_clave"] == clave}
        assert periodos == set(range(1, OFICIAL[clave]["periodos"] + 1))

    def test_el_ejercicio_se_deriva_de_la_clave_del_escenario(self, cifras):
        """El filtro de ano de la pagina se apoya en esta columna."""
        for fila in cifras["pl_oficial"]:
            assert str(fila["ejercicio"]) == fila["escenario_clave"][1:]


class TestLaReconciliacionPeriodoAPeriodo:
    """Las 48 comparaciones que el agregado anual resume en cuatro filas.

    El agregado dice que el modelo reconcilia; estas filas lo ensenan. Se
    publican porque son las que dibuja el grafico de la portada: afirmar que
    cuadra y poder verlo mes a mes no es lo mismo, y la diferencia es
    justamente lo que este proyecto defiende.
    """

    def filas(self, cifras: dict) -> list[dict]:
        return cifras["reconciliacion_periodo"]

    def test_estan_los_cuarenta_y_ocho_periodos(self, cifras):
        """Cuatro escenarios con P&L oficial, doce periodos cada uno: 48 filas."""
        filas = self.filas(cifras)
        assert len(filas) == 48
        por_escenario = {f["escenario_clave"] for f in filas}
        assert por_escenario == set(OFICIAL)

    def test_cada_periodo_entra_en_su_tolerancia(self, cifras):
        """El control que el grafico ensena. Si falla, no se publica nada."""
        fuera = [
            f for f in self.filas(cifras) if abs(f["diferencia"]) > f["tolerancia"]
        ]
        assert not fuera, f"periodos descuadrados: {fuera}"

    def test_la_tolerancia_nunca_es_cero(self, cifras):
        """Una banda de cero convertiria el grafico en una afirmacion vacia."""
        assert all(f["tolerancia"] > 0 for f in self.filas(cifras))

    def test_el_agregado_anual_coincide_con_la_suma_de_sus_periodos(self, cifras):
        """Los dos bloques salen de consultas distintas y tienen que cuadrar.

        El de la portada agrega por periodo y el de la tabla por escenario. Si
        divergieran, una de las dos vistas estaria mintiendo sobre la misma
        reconciliacion.
        """
        anual = {r["escenario_clave"]: r["diferencia"] for r in cifras["reconciliacion"]}
        for clave, esperado in anual.items():
            suma = sum(
                f["diferencia"] for f in self.filas(cifras) if f["escenario_clave"] == clave
            )
            assert abs(suma - esperado) < ERROR_SUMA_FLOTANTE, clave


class TestElAnalisisDeDesviaciones:
    """Los bloques que sostienen el puente del resultado y la tabla de centros.

    La portada del caso explica la desviacion del resultado real frente al
    presupuesto. Si estos bloques no sumasen esa desviacion al centimo, el
    puente contaria una historia distinta de la cuenta de resultados.
    """

    EJERCICIOS = (2025, 2026)

    def desviacion_oficial(self, ejercicio: int) -> float:
        return OFICIAL[f"R{ejercicio}"]["resultado"] - OFICIAL[f"P{ejercicio}"]["resultado"]

    @pytest.mark.parametrize("ejercicio", EJERCICIOS)
    def test_los_grupos_suman_la_desviacion_del_resultado(self, cifras, ejercicio):
        grupos = [g for g in cifras["desviacion_grupos"] if g["ejercicio"] == ejercicio]
        assert grupos
        suma = sum(g["desviacion"] for g in grupos)
        assert abs(suma - self.desviacion_oficial(ejercicio)) < ERROR_SUMA_FLOTANTE

    @pytest.mark.parametrize("ejercicio", EJERCICIOS)
    def test_solo_se_flexan_los_costes_variables(self, cifras, ejercicio):
        """El flexible reparte la desviacion de los variables; el resto no cambia."""
        grupos = [g for g in cifras["desviacion_grupos"] if g["ejercicio"] == ejercicio]
        ingresos = next(g for g in grupos if g["naturaleza"] == "Ingreso")
        ratio = ingresos["real"] / ingresos["presupuesto"]
        variables = {g["grupo"] for g in grupos if g["naturaleza"] == "Variable"}
        assert variables == set(cifras["origen"]["costes_variables"])
        for g in grupos:
            if g["naturaleza"] == "Variable":
                assert abs(g["presupuesto_flexible"] - g["presupuesto"] * ratio) < 0.01
            else:
                assert g["presupuesto_flexible"] == g["presupuesto"]
        assert sum(g["naturaleza"] == "Mano de obra" for g in grupos) == 1

    @pytest.mark.parametrize("ejercicio", EJERCICIOS)
    def test_los_centros_suman_la_desviacion_del_resultado(self, cifras, ejercicio):
        centros = [c for c in cifras["desviacion_centros"] if c["ejercicio"] == ejercicio]
        suma = sum(c["desviacion"] for c in centros)
        assert abs(suma - self.desviacion_oficial(ejercicio)) < ERROR_SUMA_FLOTANTE
        assert len({c["ceco_codigo"] for c in centros}) == len(centros)

    def test_cuantos_centros_quedan_por_debajo_del_presupuesto(self, cifras):
        """La frase de la portada: 70 centros en 2025 y 57 en 2026."""
        por_debajo = {
            e: sum(
                1 for c in cifras["desviacion_centros"]
                if c["ejercicio"] == e and c["desviacion"] < 0
            )
            for e in self.EJERCICIOS
        }
        assert por_debajo == {2025: 70, 2026: 57}

    def test_los_centros_llevan_codigo_del_catalogo(self, cifras):
        patron = re.compile(r"^CC-\d+$")
        assert all(patron.match(c["ceco_codigo"]) for c in cifras["desviacion_centros"])
