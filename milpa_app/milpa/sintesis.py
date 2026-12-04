"""
Síntesis educativa de MILPA.

Arma el reporte final en las seis secciones que pide la tarea_sintesis del
notebook. Se usa de dos formas:

1. Modo "Cálculo local": la app genera el reporte con esta plantilla, sin
   modelo de lenguaje. Todas las cifras salen de calculos.py.
2. Modo "Agentes CrewAI": el agente sintetizador redacta el texto y la función
   revisar_secciones() funciona como guardrail (igual que en el notebook).
"""
from __future__ import annotations

from . import calculos as calc

SECCIONES = [
    "Tu situación en pocas palabras",
    "Opciones que puedes considerar",
    "Lo que debes saber antes de decidir",
    "Datos que conviene confirmar",
    "Siguientes pasos",
    "Aviso",
]

AVISO = ("MILPA ofrece orientación educativa. No sustituye la asesoría de un asesor "
         "financiero certificado. Las cifras son estimaciones basadas en supuestos y "
         "no garantizan resultados.")


def revisar_secciones(resultado):
    """Guardrail del notebook: el reporte debe traer las seis secciones."""
    texto = resultado if isinstance(resultado, str) else resultado.raw
    faltantes = [s for s in SECCIONES if s.lower() not in texto.lower()]
    if faltantes:
        return (False, "Faltan estas secciones: " + ", ".join(faltantes))
    return (True, texto)


def a_html(texto_md: str, titulo: str = "Mi plan MILPA") -> str:
    """Convierte el reporte (Markdown sencillo) en una página lista para imprimir o guardar como PDF."""
    import html as h
    import re

    def inline(t: str) -> str:
        t = h.escape(t)
        return re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", re.sub(r"(?<!\*)\*(?!\*)(.+?)\*", r"<em>\1</em>", t))

    salida, lista, tabla = [], None, []

    def cerrar():
        nonlocal lista, tabla
        if lista:
            salida.append(f"</{lista}>")
            lista = None
        if tabla:
            filas = [f for f in tabla if not re.fullmatch(r"\|[\s:\-|]+\|", f)]
            celdas = [[inline(c.strip()) for c in f.strip("|").split("|")] for f in filas]
            salida.append("<table><tr>" + "".join(f"<th>{c}</th>" for c in celdas[0]) + "</tr>"
                          + "".join("<tr>" + "".join(f"<td>{c}</td>" for c in fila) + "</tr>" for fila in celdas[1:])
                          + "</table>")
            tabla = []

    for linea in texto_md.splitlines():
        s = linea.strip()
        if s.startswith("|"):
            if lista:
                salida.append(f"</{lista}>")
                lista = None
            tabla.append(s)
            continue
        if tabla:
            cerrar()
        if s.startswith("#"):
            cerrar()
            nivel = min(len(s) - len(s.lstrip("#")) + 1, 4)
            salida.append(f"<h{nivel}>{inline(s.lstrip('#').strip())}</h{nivel}>")
        elif re.match(r"^[-*] ", s):
            if lista != "ul":
                cerrar()
                salida.append("<ul>")
                lista = "ul"
            salida.append(f"<li>{inline(s[2:])}</li>")
        elif re.match(r"^\d+[.)] ", s):
            if lista != "ol":
                cerrar()
                salida.append("<ol>")
                lista = "ol"
            elemento = inline(re.sub(r"^\d+[.)] ", "", s))
            salida.append(f"<li>{elemento}</li>")
        elif s:
            cerrar()
            salida.append(f"<p>{inline(s)}</p>")
        else:
            cerrar()
    cerrar()
    cuerpo = "\n".join(salida)
    return f"""<!DOCTYPE html>
<html lang="es"><head><meta charset="utf-8"><title>{h.escape(titulo)}</title>
<style>
body {{ font-family: 'Atkinson Hyperlegible', system-ui, sans-serif; max-width: 720px; margin: 32px auto;
  padding: 0 20px; color: #221F1C; background: #FAF7F0; font-size: 18px; line-height: 1.5; }}
h1 {{ color: #125224; }} h3 {{ color: #125224; border-bottom: 2px solid #F2B705; padding-bottom: 4px; margin-top: 28px; }}
table {{ border-collapse: collapse; width: 100%; background: #fff; }}
th, td {{ border: 1px solid #c0c9bd; padding: 6px 10px; text-align: left; }} th {{ background: #E3F1E4; }}
@media print {{ body {{ background: #fff; }} }}
</style></head><body>
<h1>🌽 {h.escape(titulo)}</h1>
{cuerpo}
</body></html>"""


def n(valor) -> str:
    """Número con separador de miles: 1294 -> '1,294'."""
    return f"{valor:,.0f}"


def _variabilidad(cv: float) -> str:
    if cv < 0.10:
        return "cambian poco"
    if cv < 0.25:
        return "cambian bastante"
    return "cambian mucho"


def generar_reporte(a: dict) -> str:
    """Reporte en Markdown (máximo ~600 palabras) a partir del resultado de calculos.analizar()."""
    p, ing, r = a["perfil"], a["ingresos"], a["riesgo"]
    nombre = (p.get("nombre") or "").strip()
    saludo = f"{nombre}, tienes" if nombre else "Tienes"
    elegibles = [e for e in a["elegibilidad"] if e["estatus"] != "no elegible"]
    no_elegibles = [e for e in a["elegibilidad"] if e["estatus"] == "no elegible"]
    partes: list[str] = []

    # 1. Situación ---------------------------------------------------------
    partes.append("## Tu situación en pocas palabras\n")
    linea = f"{saludo} {p['edad']} años"
    if p.get("ocupacion"):
        linea += f" (tu ocupación: {p['ocupacion'].strip().rstrip('.')})"
    linea += (f". Quieres prepararte para tu retiro a los {p['edad_retiro']} años, así que "
              f"faltan {r['horizonte_anios']} años. Tu perfil de riesgo es {r['perfil_riesgo']}.")
    partes.append(linea + "\n")

    linea = (f"Tus ingresos {_variabilidad(ing['variacion'])}: en promedio son cerca de "
             f"{n(ing['promedio_mensual'])} pesos al mes y en un mes flojo cerca de "
             f"{n(ing['minimo_mensual'])}. Con gastos fijos de {n(ing['gastos_fijos_mensuales'])} pesos al mes, ")
    if ing["ahorro_mensual"] > 0:
        linea += (f"el ahorro posible que estimamos es de {n(ing['ahorro_mensual'])} pesos al mes. "
                  "Es una cifra estimada, no un monto que hayas decidido ahorrar.")
    else:
        linea += ("en un mes flojo no te queda margen para ahorrar. Antes de pensar en instrumentos, "
                  "conviene revisar tus gastos.")
    fondo = p.get("fondo_emergencia_meses")
    if fondo is not None:
        linea += f" Tienes {fondo} {'mes' if fondo == 1 else 'meses'} de fondo de emergencia"
        linea += f" y {p['dependientes']} {'dependiente' if p['dependientes'] == 1 else 'dependientes'}."
    partes.append(linea + "\n")

    # 2. Opciones ------------------------------------------------------------
    partes.append("## Opciones que puedes considerar\n")
    if not elegibles:
        partes.append("Con tus datos actuales ninguna opción salió elegible. Revisa la sección "
                      "«Datos que conviene confirmar»: al aclararlos puede cambiar el resultado.\n")
    else:
        partes.append(f"Estas son las {len(elegibles)} opciones que salieron elegibles para tu perfil. "
                      "**Ninguna es la mejor para ti.** El orden no indica preferencia.\n")
        for e in elegibles:
            partes.append(f"- **{e['nombre']}:** {e['motivo'].rstrip('.')}. Beneficio fiscal: {e['beneficio'][0].lower() + e['beneficio'][1:]}.")
        partes.append("")
        if ing["ahorro_mensual"] > 0:
            partes.append(f"Si apartas {n(ing['ahorro_mensual'])} pesos al mes durante "
                          f"{r['horizonte_anios']} años, podrías juntar (en pesos de hoy):\n")
            partes.append("| Opción | Conservador | Base | Optimista | Liquidez | Riesgo |")
            partes.append("|---|---:|---:|---:|---|---|")
            for e in elegibles:
                rg = calc.rango_instrumento(a["escenarios"], e["instrumento"])
                if rg:
                    partes.append(f"| {calc.INSTRUMENTOS[e['instrumento']]['corto']} | {n(rg['conservadora'])} | "
                                  f"{n(rg['base'])} | {n(rg['optimista'])} | {e['liquidez']} | {e['nivel_riesgo']} |")
            partes.append("")
    for e in no_elegibles:
        partes.append(f"*{e['nombre']}* no salió elegible: {e['motivo'].lower()}. {e['advertencia']}.\n")

    # 3. Lo que debes saber ----------------------------------------------------
    partes.append("## Lo que debes saber antes de decidir\n")
    partes.append("- Las cifras son proyecciones con supuestos, no garantías. Están en pesos de hoy "
                  f"(con inflación de {calc.INFLACION_ANUAL:.0f}% anual) y no incluyen comisiones ni impuestos.")
    if ing["variacion"] > 0:
        partes.append("- En los escenarios conservador y base suponemos que algunos meses del año no logras aportar.")
    for e in elegibles:
        partes.append(f"- {calc.INSTRUMENTOS[e['instrumento']]['corto']}: {e['advertencia'].rstrip('.')}.")
    if (p.get("fondo_emergencia_meses") or 0) < 3:
        partes.append("- Con poco fondo de emergencia, sacar dinero de una opción de largo plazo "
                      "puede costarte más de lo que esperas.")
    partes.append(f"- Las tasas usadas son de referencia (guardadas el {calc.FECHA_TASAS}).\n")

    # 4. Datos por confirmar ---------------------------------------------------
    partes.append("## Datos que conviene confirmar\n")
    for d in a["por_confirmar"]:
        partes.append(f"- {d['dato']}.")
    partes.append("")

    # 5. Siguientes pasos --------------------------------------------------------
    partes.append("## Siguientes pasos\n")
    for i, paso in enumerate(a["pasos"], start=1):
        partes.append(f"{i}. {paso['titulo']}. {paso['detalle']}")
    partes.append("")

    # 6. Aviso -------------------------------------------------------------------
    partes.append("## Aviso\n")
    partes.append(AVISO)
    return "\n".join(partes)
