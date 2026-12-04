"""
MILPA 🌽 Sembrar hoy para cosechar mañana
Orientación educativa para el ahorro para el retiro de trabajadores informales.

Proyecto Agentes (Fases 1 a 4) · Inteligencia Artificial · Universidad Anáhuac Puebla
Equipo 7: Emilio Hilario Diaz, Paul Carreto Pérez, Cristina Dominguez Malanche,
Jessica Ramírez Castillo e Iván Alberto García Bautista.

Cómo correrla:   streamlit run app.py

Flujo (Fase 4, Figura 2.1):
  Bienvenida → Captura en 4 pasos (Input View) → Revisión del perfil (human-in-the-loop)
  → MILPA está trabajando (Agent Execution View) → Tu plan (Output View).
  Caminos alternos: dato faltante (proceso detenido), gastos mayores que ingresos,
  falla de un agente (reintentar o seguir con resultado parcial).
"""
from __future__ import annotations

import csv
import time
from datetime import datetime
from pathlib import Path
from urllib.parse import quote

import altair as alt
import pandas as pd
import streamlit as st

from milpa import agentes
from milpa import calculos as calc
from milpa import sintesis
from milpa import ui

st.set_page_config(page_title="MILPA · Orientación para el retiro", page_icon="🌽",
                   layout="centered", initial_sidebar_state="collapsed")
ui.estilos()

CARPETA = Path(__file__).resolve().parent
FRECUENCIAS = {"dia": "Por día", "semana": "Por semana", "mes": "Por mes o temporada"}
RESPUESTAS = {"si": "Sí", "no": "No", "nose": "No sé"}
RIESGOS = {
    "baja": "Prefiero que no baje, aunque crezca poco",
    "media": "Acepto subidas y bajadas pequeñas",
    "alta": "Acepto subidas y bajadas grandes para crecer más",
}
FONDO = {0: "Nada todavía", 1: "Cerca de 1 mes", 2: "Cerca de 2 meses", 3: "De 3 a 5 meses", 6: "6 meses o más"}
NOMBRES_ESCENARIO = {"conservadora": "Conservador", "base": "Base", "optimista": "Optimista"}

# (ícono, nombre visible, agente del notebook, herramientas)
AGENTES = [
    ("👤", "Analista de tu perfil", "perfilador", "leer_formulario, obtener_ingresos, obtener_riesgo"),
    ("⚖️", "Revisor de reglas", "auditor_normativo", "obtener_elegibilidad, obtener_uma"),
    ("🧮", "Calculista de escenarios", "analista_escenarios", "obtener_tasas, obtener_escenarios"),
    ("📖", "Explicador", "sintetizador", "guardrail revisar_secciones (6 secciones)"),
]
EN_ESPERA = [["Entenderá tu situación"], ["Revisará qué opciones puedes usar"],
             ["Calculará cuánto podrías juntar en cada opción"], ["Te lo explicará sin tecnicismos"]]
TRABAJANDO = [["Leyendo tus respuestas…", "Calculando tu ingreso mensual y tu ahorro posible…"],
              ["Revisando las reglas de la Afore y del PPR (LISR art. 151)…",
               "Consultando el valor de la UMA 2026 (INEGI)…"],
              ["Calculando escenarios conservador, base y optimista…"],
              ["Escribiendo tu plan en español claro…"]]


# ---------------------------------------------------------------------------
# Estado de la sesión y navegación
# ---------------------------------------------------------------------------
def iniciar_estado() -> None:
    ss = st.session_state
    ss.setdefault("pantalla", "bienvenida")
    ss.setdefault("paso", 1)
    ss.setdefault("perfil", calc.perfil_vacio())
    ss.setdefault("aceptado", False)
    ss.setdefault("resultado", None)
    ss.setdefault("aviso_detenido", "")


iniciar_estado()
P = st.session_state.perfil  # atajo: el perfil que se está capturando


def ir(pantalla: str, paso: int | None = None) -> None:
    st.session_state.pantalla = pantalla
    if paso:
        st.session_state.paso = paso


def limpiar_widgets() -> None:
    """Borra el estado de los campos (claves w_...) para que vuelvan a leer el perfil."""
    for clave in list(st.session_state.keys()):
        if str(clave).startswith("w_"):
            del st.session_state[clave]


def cargar_demo() -> None:
    st.session_state.perfil = calc.perfil_demo()
    st.session_state.perfil.update({"tiene_cuenta_afore_resp": "si", "presenta_declaracion_anual_resp": "no"})
    limpiar_widgets()
    st.session_state.aceptado = True
    st.session_state.resultado = None
    ir("revision")


def reiniciar() -> None:
    st.session_state.perfil = calc.perfil_vacio()
    limpiar_widgets()
    st.session_state.aceptado = False
    st.session_state.resultado = None
    ir("bienvenida", 1)


def ajustar_datos() -> None:
    st.session_state.resultado = None
    ir("revision")


def motor_activo() -> str:
    if st.session_state.get("motor", "local") == "crewai" and agentes.disponible()[0]:
        return "crewai"
    return "local"


def aviso_datos() -> None:
    ui.html("""<div class="m-card" style="background:#F6F3EC">
<p><strong>🛡️ Tus datos están protegidos</strong></p>
<p class="m-muted">Solo usamos tus respuestas para preparar tu plan educativo.
Nunca guardamos dinero ni pedimos datos de bancos.</p></div>""")


def pie_aviso() -> None:
    ui.html('<p class="m-muted" style="text-align:center;margin-top:18px">✅ MILPA ofrece orientación '
            'educativa. No sustituye a un asesor certificado.</p>')


# ---------------------------------------------------------------------------
# Barra lateral
# ---------------------------------------------------------------------------
def barra_lateral() -> None:
    with st.sidebar:
        st.markdown("## 🌽 MILPA")
        st.caption("Sembrar hoy para cosechar mañana")
        ok, detalle = agentes.disponible()
        st.radio(
            "Motor de los agentes",
            ["local", "crewai"],
            format_func=lambda m: "Cálculo local (sin modelo de lenguaje)" if m == "local" else "Agentes CrewAI",
            key="motor",
            help="Las cifras siempre salen de las funciones de Python. Con CrewAI, los 4 agentes "
                 "del notebook de la Fase 3 redactan el plan con un modelo de lenguaje.",
        )
        if st.session_state.get("motor") == "crewai":
            if ok:
                st.success(detalle)
            else:
                st.warning(f"No disponible: {detalle} Se usará el cálculo local.")
        st.divider()
        st.button("👩‍🌾 Cargar caso demo (Rosa)", on_click=cargar_demo,
                   help="Datos ficticios de la corrida de la Fase 3.")
        st.button("🔄 Empezar de nuevo", on_click=reiniciar)
        st.divider()
        st.caption("Proyecto Agentes · Fase 4 · Equipo 7\nInteligencia Artificial · Universidad Anáhuac Puebla")


# ---------------------------------------------------------------------------
# V0 · Bienvenida
# ---------------------------------------------------------------------------
def empezar() -> None:
    st.session_state.aceptado = True
    ir("captura", 1)


def pantalla_bienvenida() -> None:
    ui.escuchar("MILPA. Sembrar hoy para cosechar mañana. Te ayudo a entender tus opciones para el retiro. "
                "Respondes unas preguntas y un equipo de asistentes de inteligencia artificial prepara un plan "
                "educativo para ti. Tú decides qué hacer. MILPA no maneja tu dinero ni abre cuentas.")
    ui.html("""<div class="m-hero">
<div class="logo">🌱🌽🌱</div>
<div class="lema">Sembrar hoy para cosechar mañana</div>
<h1>Te ayudo a entender tus opciones para el retiro</h1>
<p>Respondes unas preguntas y un equipo de asistentes de IA prepara un plan educativo para ti.
<strong>Tú decides qué hacer.</strong></p></div>""")
    st.markdown("#### ❔ ¿Cómo funciona?")
    for numero, titulo, texto in [
        ("1", "💬 Cuéntame de ti", "Respondes a tu propio ritmo, una pregunta a la vez."),
        ("2", "🧮 Calculamos escenarios", "Revisamos reglas oficiales para proyectar posibilidades claras."),
        ("3", "📖 Recibe tu plan", "Todo explicado en español claro y sin tecnicismos difíciles."),
    ]:
        ui.html(f"""<div class="m-card" style="display:flex;gap:16px;align-items:center">
<div style="background:#F0EEE7;border-radius:50%;min-width:44px;height:44px;display:flex;align-items:center;
justify-content:center;font-weight:700;font-size:20px">{numero}</div>
<div><h4>{titulo}</h4><p class="m-muted">{texto}</p></div></div>""")
    ui.html("""<div class="m-info"><strong>ℹ️ Información importante</strong><br>
MILPA no maneja tu dinero ni abre cuentas. Ofrece orientación educativa y no sustituye a un asesor
financiero certificado.</div>""")
    with st.expander("Leer el aviso de privacidad"):
        st.markdown(
            "MILPA usa tus respuestas solo para preparar tu plan educativo durante esta sesión. "
            "En esta versión tus datos se quedan en la computadora donde corre la app y se borran al cerrarla. "
            "Si activas el modo **Agentes CrewAI** con un modelo en la nube, tus respuestas se envían a ese "
            "modelo para redactar la explicación. MILPA no pide datos bancarios ni mueve dinero.")
    acepto = st.checkbox("Acepto el aviso de privacidad", value=st.session_state.aceptado, key="w_acepto")
    st.button("Empezar →", type="primary", disabled=not acepto, on_click=empezar)


# ---------------------------------------------------------------------------
# V1 · Captura guiada en 4 pasos («Cuéntame de ti»)
# ---------------------------------------------------------------------------
TITULOS_PASO = {1: "Sobre ti", 2: "Tus ingresos", 3: "Tus gastos", 4: "Tu meta"}


def atras(paso: int) -> None:
    if paso == 1:
        ir("bienvenida")
    else:
        ir("captura", paso - 1)


def encabezado_paso(paso: int, titulo: str, mensaje: str) -> None:
    c1, c2 = st.columns([1, 2], vertical_alignment="center")
    with c1:
        st.button("← Atrás", key=f"atras_{paso}", on_click=atras, args=(paso,))
    with c2:
        ui.escuchar(f"{titulo}. {mensaje}")
    ui.html(f'<div class="m-eyebrow">Paso {paso} de 4 · {TITULOS_PASO[paso]}</div>')
    st.markdown(f"## {titulo}")
    ui.indicador_pasos(paso)
    ui.burbuja_agente(mensaje)


def respuesta_a_bool(resp):
    return {"si": True, "no": False}.get(resp)


def bool_a_respuesta(valor):
    return {True: "si", False: "no"}.get(valor)


def paso_sobre_ti() -> None:
    encabezado_paso(1, "Conozcámonos un poco",
                    "¡Hola! Te haré unas preguntas sencillas, una a la vez. Si no sabes algo, "
                    "no te preocupes, aquí vamos con calma.")
    P["nombre"] = st.text_input("¿Cómo te gusta que te llamen? (opcional)", value=P.get("nombre") or "",
                                key="w_nombre", placeholder="Ej. Rosa")
    P["edad"] = st.number_input("¿Cuántos años tienes?", min_value=15, max_value=90, step=1,
                                value=P.get("edad"), key="w_edad", placeholder="Ej. 38")
    P["ocupacion"] = st.text_input("¿A qué te dedicas en tu día a día?", value=P.get("ocupacion") or "",
                                   key="w_ocupacion", placeholder="Ej. Vendo tamales en el mercado")
    aviso_datos()
    st.button("Siguiente: Tus ingresos →", type="primary", on_click=ir, args=("captura", 2))


def paso_ingresos() -> None:
    encabezado_paso(2, "Hablemos de tus ingresos",
                    "Ahora hablemos de lo que ganas. Si unos días vendes más que otros, no pasa nada: "
                    "un aproximado nos sirve.")
    frecuencia = st.pills("¿Cada cuándo juntas o cobras tu venta?", list(FRECUENCIAS),
                          format_func=FRECUENCIAS.get, default=P.get("frecuencia") or "semana",
                          key="w_frecuencia")
    P["frecuencia"] = frecuencia or "semana"
    if P["frecuencia"] == "dia":
        P["dias_por_semana"] = st.slider("¿Cuántos días trabajas a la semana?", 1, 7,
                                         value=int(P.get("dias_por_semana") or 6), key="w_dias")

    modos = ["aproximado", "detallado"]
    P["modo_ingresos"] = st.radio(
        "¿Cómo prefieres contarnos?", modos,
        format_func=lambda m: "Con un aproximado (lo más fácil)" if m == "aproximado"
        else "Semana por semana (las últimas 8)",
        index=modos.index(P.get("modo_ingresos") or "aproximado"), key="w_modo")

    if P["modo_ingresos"] == "aproximado":
        normal, flojo = {
            "dia": ("en un día normal", "en un día flojo"),
            "semana": ("en una semana normal", "en una semana floja"),
            "mes": ("en un mes normal", "en un mes flojo"),
        }[P["frecuencia"]]
        P["ingreso_normal"] = st.number_input(f"¿Cuánto sacas {normal}? (pesos)", min_value=0, step=100,
                                              value=P.get("ingreso_normal"), key="w_normal",
                                              placeholder="Ej. 2,500")
        st.caption("Un aproximado está bien. Puedes cambiarlo después.")
        P["ingreso_bajo"] = st.number_input(f"¿Y {flojo}, cuando se vende poco? (pesos)", min_value=0,
                                            step=100, value=P.get("ingreso_bajo"), key="w_bajo",
                                            placeholder="Ej. 1,800")
        if P["ingreso_normal"] and P["ingreso_bajo"] and P["ingreso_bajo"] > P["ingreso_normal"]:
            ui.html('<div class="m-warn">⚠️ Tu periodo flojo quedó mayor que el normal. ¿Los invertiste?</div>')
    else:
        st.markdown("Escribe cuánto juntaste **cada semana**, de la más reciente a la más antigua. "
                    "Si no recuerdas alguna, déjala vacía.")
        semanas = list(P.get("ingresos_semanales") or [None] * 8) + [None] * 8
        columnas = st.columns(4)
        nuevas = []
        for i in range(8):
            with columnas[i % 4]:
                nuevas.append(st.number_input(f"Semana {i + 1}", min_value=0, step=100, value=semanas[i],
                                              key=f"w_sem_{i}", placeholder="pesos"))
        P["ingresos_semanales"] = nuevas

    ingresos = calc.calcular_ingresos(P)
    if ingresos:
        ui.html(f"""<div class="m-card"><p><strong>📈 Cálculo preliminar</strong> {ui.badge('estimado')}</p>
<p>Tu ingreso al mes ronda <strong>~{ui.pesos(ingresos['promedio_mensual'])}</strong>.
Lo calculamos con {ingresos['metodo']} y puedes corregirlo en cualquier momento.</p></div>""")
    aviso_datos()
    st.button("Siguiente: Tus gastos →", type="primary", on_click=ir, args=("captura", 3))


def confirmar_gastos() -> None:
    P["gastos_confirmados_valor"] = P.get("gastos_fijos_mensuales")


def corregir_gastos() -> None:
    P["gastos_fijos_mensuales"] = None
    st.session_state.pop("w_gastos", None)


def paso_gastos() -> None:
    encabezado_paso(3, "Ahora, tus gastos",
                    "¿Cuánto gastas al mes en lo fijo? Por ejemplo: renta, luz, agua, comida y escuela.")
    P["dependientes"] = st.number_input("¿Cuántas personas dependen de ti?", min_value=0, max_value=15,
                                        step=1, value=P.get("dependientes"), key="w_dependientes",
                                        placeholder="Ej. 2")
    P["gastos_fijos_mensuales"] = st.number_input("Gastos fijos al mes (pesos)", min_value=0, step=100,
                                                  value=P.get("gastos_fijos_mensuales"), key="w_gastos",
                                                  placeholder="Ej. 6,500")
    opciones = list(FONDO)
    actual = P.get("fondo_emergencia_meses")
    P["fondo_emergencia_meses"] = st.radio(
        "Si un día no pudieras trabajar, ¿para cuánto tiempo te alcanzaría lo que tienes guardado?",
        opciones, format_func=FONDO.get, key="w_fondo",
        index=opciones.index(actual) if actual in opciones else None)

    ingresos = calc.calcular_ingresos(P)
    gastos = P.get("gastos_fijos_mensuales")
    alerta = bool(ingresos and gastos and gastos > ingresos["promedio_mensual"]
                  and P.get("gastos_confirmados_valor") != gastos)
    if alerta:
        ui.html(f"""<div class="m-error">⚠️ <strong>Tus gastos son mayores que tu ingreso promedio
(cerca de {ui.pesos(ingresos['promedio_mensual'])} al mes). ¿Lo revisamos?</strong><br>
A veces pasa. ¿Incluiste gastos del negocio, como mercancía, insumos o gas?</div>""")
        c1, c2 = st.columns(2)
        with c1:
            st.button("✏️ Corregir", on_click=corregir_gastos)
        with c2:
            st.button("✓ Sí, es correcto", on_click=confirmar_gastos)
    elif ingresos and gastos and gastos > ingresos["promedio_mensual"]:
        ui.html('<div class="m-warn">Anotado. Lo tomaremos en cuenta en tu plan con recomendaciones '
                'para ordenar tus gastos.</div>')
    aviso_datos()
    st.button("Siguiente: Tu meta →", type="primary", disabled=alerta, on_click=ir, args=("captura", 4))
    if alerta:
        st.caption("Revisa tus gastos para continuar.")


def paso_meta() -> None:
    if P.get("gastos_fijos_mensuales") is not None:
        ui.html(f'<div class="m-ok">✓ Listo: tus gastos fijos quedaron en '
                f'{ui.pesos(P["gastos_fijos_mensuales"])} al mes</div>')
    encabezado_paso(4, "Pensemos en tu retiro",
                    "Ya casi terminamos. ¿A qué edad te gustaría dejar de trabajar o trabajar menos?")
    P["edad_retiro"] = st.number_input("Edad para tu retiro", min_value=30, max_value=90, step=1,
                                       value=P.get("edad_retiro"), key="w_retiro", placeholder="Ej. 65")
    if P.get("edad") and P.get("edad_retiro"):
        faltan = P["edad_retiro"] - P["edad"]
        if faltan > 0:
            ui.html(f'<div class="m-ok">📅 Faltan {faltan} años. Hay tiempo para sembrar.</div>')
        else:
            ui.html('<div class="m-warn">La edad de retiro debe ser mayor que tu edad actual.</div>')

    for campo, pregunta in [("tiene_cuenta_afore", "¿Tienes una cuenta en una Afore?"),
                            ("presenta_declaracion_anual", "¿Presentas declaración anual ante el SAT?")]:
        resp = st.pills(pregunta, list(RESPUESTAS), format_func=RESPUESTAS.get, key=f"w_{campo}",
                        default=P.get(f"{campo}_resp") or bool_a_respuesta(P.get(campo)))
        P[f"{campo}_resp"] = resp
        P[campo] = respuesta_a_bool(resp)
    st.caption("ℹ️ Si no sabes, no pasa nada. Lo anotamos para revisarlo después.")

    opciones = list(RIESGOS)
    actual = P.get("tolerancia_riesgo")
    P["tolerancia_riesgo"] = st.radio("Si un mes tu ahorro bajara un poco, ¿cómo te sentirías?", opciones,
                                      format_func=RIESGOS.get, key="w_riesgo",
                                      index=opciones.index(actual) if actual in opciones else None)
    aviso_datos()
    st.button("Revisar mis datos →", type="primary", on_click=ir, args=("revision",))


def pantalla_captura() -> None:
    {1: paso_sobre_ti, 2: paso_ingresos, 3: paso_gastos, 4: paso_meta}[st.session_state.paso]()


# ---------------------------------------------------------------------------
# V2 · Revisa tu perfil (control humano antes de arrancar el Crew)
# ---------------------------------------------------------------------------
def confirmar_perfil() -> None:
    st.session_state.resultado = None
    if calc.faltantes_criticos(P):
        st.session_state.aviso_detenido = ""
        ir("detenido")
    else:
        ir("agentes")


def texto_resp(campo: str) -> str:
    resp = P.get(f"{campo}_resp") or bool_a_respuesta(P.get(campo))
    return RESPUESTAS.get(resp, "Sin respuesta")


def pantalla_revision() -> None:
    c1, c2 = st.columns([1, 2], vertical_alignment="center")
    with c1:
        st.button("← Volver", on_click=ir, args=("captura", 4))
    ingresos = calc.calcular_ingresos(P)
    calidad = calc.calidad_datos(P)
    nombre = (P.get("nombre") or "").strip()

    def v(valor, sufijo=""):
        return "—" if valor in (None, "") else f"{valor}{sufijo}"

    faltan_txt = ""
    if P.get("edad") and P.get("edad_retiro") and P["edad_retiro"] > P["edad"]:
        faltan_txt = f" (faltan {P['edad_retiro'] - P['edad']})"
    secciones = [
        ("👤 Sobre ti", 1, [
            ("Edad", v(P.get("edad"), " años"), calidad["edad"]),
            ("Ocupación", v(P.get("ocupacion")), calidad["ocupacion"]),
        ]),
        ("💵 Ingresos", 2, [
            ("Cobras", FRECUENCIAS.get(P.get("frecuencia"), "—"), calidad["frecuencia"]),
            ("Ingreso mensual promedio",
             f"~{ui.pesos(ingresos['promedio_mensual'])}" if ingresos else "—", calidad["ingreso_mensual"]),
            ("Tu semana más baja", ui.pesos(ingresos["semana_mas_baja"]) if ingresos else "—",
             calidad["ingreso_mensual"]),
        ]),
        ("🛍️ Gastos", 3, [
            ("Personas que dependen de ti", v(P.get("dependientes")), calidad["dependientes"]),
            ("Gastos fijos al mes",
             ui.pesos(P["gastos_fijos_mensuales"]) if P.get("gastos_fijos_mensuales") is not None else "—",
             calidad["gastos_fijos_mensuales"]),
            ("Fondo de emergencia", FONDO.get(P.get("fondo_emergencia_meses"), "—"),
             calidad["fondo_emergencia_meses"]),
            ("Ahorro posible", f"~{ui.pesos(ingresos['ahorro_mensual'])} al mes" if ingresos else "—",
             calidad["ahorro_posible"]),
        ]),
        ("🚩 Tu meta", 4, [
            ("Edad para tu retiro", v(P.get("edad_retiro"), " años") + faltan_txt, calidad["edad_retiro"]),
            ("Cuenta Afore", texto_resp("tiene_cuenta_afore"), calidad["tiene_cuenta_afore"]),
            ("Presentas declaración anual", texto_resp("presenta_declaracion_anual"),
             calidad["presenta_declaracion_anual"]),
            ("Cómo te sientes con el riesgo", RIESGOS.get(P.get("tolerancia_riesgo"), "—"),
             calidad["tolerancia_riesgo"]),
        ]),
    ]
    resumen = "; ".join(f"{e}: {val}" for _, _, filas in secciones for e, val, _ in filas)
    with c2:
        ui.escuchar("Revisión final. Revisa tus datos antes de que preparemos tu plan. " + resumen,
                    "🔊 Escuchar mis datos")

    ui.html('<div class="m-eyebrow">Revisión final</div>')
    st.markdown(f"## ¿Esto es correcto{', ' + nombre if nombre else ''}?")
    st.markdown("Revisa tus datos antes de que preparemos tu plan.")
    ui.indicador_pasos(5)
    ui.html('<span class="m-agent-tag">👤 Analista de tu perfil</span>')
    with st.expander("❔ ¿Qué significan las etiquetas?"):
        ui.html(f"<p>{ui.badge('declarado')} tú nos lo dijiste</p>"
                f"<p>{ui.badge('estimado')} cálculo con tus respuestas</p>"
                f"<p>{ui.badge('falta')} necesitamos este dato o no lo sabes todavía</p>")

    for titulo, paso, filas in secciones:
        with st.container(border=True):
            st.markdown(f"#### {titulo}")
            for etiqueta, valor, estado in filas:
                c1, c2 = st.columns([5, 1], vertical_alignment="center")
                with c1:
                    ui.html(f'<p class="m-muted" style="margin:0">{etiqueta}</p>'
                            f'<p style="margin:0 0 2px 0;font-size:19px"><strong>{valor}</strong></p>'
                            f'{ui.badge(estado)}')
                with c2:
                    st.button("✏️", key=f"editar_{paso}_{etiqueta}", on_click=ir, args=("captura", paso),
                              help="Corregir este dato")
            if paso == 3 and ingresos:
                ui.html(f'<p class="m-muted">ℹ️ El ahorro posible lo calculamos con tu semana más baja '
                        f'({ui.pesos(ingresos["semana_mas_baja"])} × 4.33) menos tus gastos fijos.</p>')

    ui.html('<p class="m-muted">🛡️ Solo usaremos estos datos para preparar tu plan educativo.</p>')
    st.caption("Motor: " + ("Agentes CrewAI" if motor_activo() == "crewai" else "Cálculo local"))
    st.button("Sí, continuar →", type="primary", on_click=confirmar_perfil)
    st.button("Corregir datos", on_click=ir, args=("captura", 1))


# ---------------------------------------------------------------------------
# Camino alterno · Proceso detenido por un dato faltante
# ---------------------------------------------------------------------------
PREGUNTAS_FALTANTES = {
    "edad": ("tu edad", "¿Cuántos años tienes?", [], "Sin tu edad no podemos saber cuánto tiempo falta para tu retiro."),
    "ingresos": ("tus ingresos", "¿Cuánto sacas en una semana normal?", [],
                 "Sin tus ingresos no podemos estimar cuánto podrías ahorrar."),
    "gastos_fijos_mensuales": ("tus gastos fijos", "¿Cuánto gastas al mes en lo fijo? (pesos)", [],
                               "Sin tus gastos fijos no podemos estimar tu ahorro posible."),
    "dependientes": ("cuántas personas dependen de ti", "¿Cuántas personas dependen de ti?", [0, 1, 2, 3],
                     "Este dato cambia qué tanto riesgo conviene asumir."),
    "edad_retiro": ("la edad para tu retiro", "¿A qué edad te gustaría retirarte?", [60, 65, 68],
                    "Sin la edad a la que te gustaría retirarte no podemos calcular escenarios confiables."),
}


def _siguiente_tras_dato() -> None:
    limpiar_widgets()
    if calc.faltantes_criticos(P):
        ir("detenido")
    else:
        st.session_state.resultado = None
        ir("agentes")


def usar_sugerencia(campo: str, valor) -> None:
    P[campo] = valor
    _siguiente_tras_dato()


def completar_dato(campo: str) -> None:
    ss = st.session_state
    if campo == "ingresos":
        normal, bajo = ss.get("w_det_normal"), ss.get("w_det_bajo")
        if normal is None or bajo is None:
            ss.aviso_detenido = "Escribe tu semana normal y tu semana floja para continuar."
            return
        P.update({"modo_ingresos": "aproximado", "frecuencia": "semana",
                  "ingreso_normal": normal, "ingreso_bajo": bajo})
    else:
        valor = ss.get(f"w_det_{campo}")
        if valor is None:
            ss.aviso_detenido = "Escribe el dato para continuar."
            return
        if campo == "edad_retiro" and P.get("edad") and valor <= P["edad"]:
            ss.aviso_detenido = "La edad de retiro debe ser mayor que tu edad actual."
            return
        P[campo] = valor
    ss.aviso_detenido = ""
    _siguiente_tras_dato()


def pantalla_detenido() -> None:
    faltantes = calc.faltantes_criticos(P)
    if not faltantes:
        st.button("Continuar →", type="primary", on_click=ir, args=("agentes",))
        return
    campo = faltantes[0]
    descripcion, pregunta, sugerencias, porque = PREGUNTAS_FALTANTES[campo]
    ui.escuchar(f"Nos falta un dato para seguir. {porque} {pregunta}")
    st.markdown("## Nos falta un dato para seguir")
    st.markdown(porque)
    ui.html('<div class="m-card"><p><strong>❚❚ Proceso en pausa</strong></p>'
            '<p class="m-muted">Esperando tu respuesta para reactivar</p></div>')
    tarjetas = [ui.tarjeta_agente(AGENTES[0][0], AGENTES[0][1], "falta", [f"Revisé tus datos: falta {descripcion}"],
                                  activo=True)]
    tarjetas += [ui.tarjeta_agente(ic, nom, "detenido", []) for ic, nom, _, _ in AGENTES[1:]]
    st.markdown("".join(tarjetas), unsafe_allow_html=True)

    with st.container(border=True):
        st.markdown(f"#### {pregunta}")
        if campo == "ingresos":
            st.number_input("Semana normal (pesos)", min_value=0, step=100, value=None, key="w_det_normal")
            st.number_input("Semana floja (pesos)", min_value=0, step=100, value=None, key="w_det_bajo")
        else:
            st.number_input(pregunta, min_value=0, max_value=1_000_000 if campo == "gastos_fijos_mensuales" else 100,
                            step=1 if campo != "gastos_fijos_mensuales" else 100, value=None,
                            key=f"w_det_{campo}", placeholder="Ej. 65" if campo == "edad_retiro" else "",
                            label_visibility="collapsed")
        if sugerencias:
            st.caption("Sugerencias:")
            columnas = st.columns(len(sugerencias))
            for col, valor in zip(columnas, sugerencias):
                with col:
                    etiqueta = f"{valor} años" if campo == "edad_retiro" else str(valor)
                    st.button(etiqueta, key=f"sug_{campo}_{valor}", on_click=usar_sugerencia, args=(campo, valor))
        st.caption("ℹ️ Un aproximado está bien.")
    if st.session_state.aviso_detenido:
        ui.html(f'<div class="m-error">{st.session_state.aviso_detenido}</div>')
    ui.html('<div class="m-ok">✓ Tu avance está guardado. Solo falta este dato para continuar.</div>')
    st.button("Completar dato →", type="primary", on_click=completar_dato, args=(campo,))
    st.button("← Volver a mi perfil", on_click=ir, args=("revision",))


# ---------------------------------------------------------------------------
# V3 · MILPA está trabajando (ejecución del Crew)
# ---------------------------------------------------------------------------
def lineas_resumen(a: dict) -> list[list[str]]:
    ing, r = a["ingresos"], a["riesgo"]
    conteo = {}
    for e in a["elegibilidad"]:
        conteo[e["estatus"]] = conteo.get(e["estatus"], 0) + 1
    partes = [f"{conteo[k]} {t}" for k, t in [("elegible", "elegibles"),
                                               ("elegible con condiciones", "con condiciones"),
                                               ("no elegible", "no elegibles")] if conteo.get(k)]
    if ing["ahorro_mensual"] > 0:
        perfil = [f"Tu ahorro posible: cerca de {ui.pesos(ing['ahorro_mensual'])} al mes"]
        calculo = [f"Proyecté {r['horizonte_anios']} años con {ui.pesos(ing['ahorro_mensual'])} al mes"]
    else:
        perfil = ["Tus gastos superan lo que ganas en una semana floja"]
        calculo = ["Sin margen de ahorro: preparé montos ilustrativos para el simulador"]
    return [
        perfil + [f"Tu perfil de riesgo: {r['perfil_riesgo']}"],
        [f"Revisé las 4 opciones: {', '.join(partes)}", "Consulté el valor de la UMA 2026 (INEGI)"],
        calculo + [f"Usé tasas de referencia guardadas el {calc.FECHA_TASAS}"],
        ["Preparé tu plan en 6 secciones"],
    ]


def reintentar() -> None:
    st.session_state.resultado = None


def seguir_sin_ia() -> None:
    res = st.session_state.resultado
    res["reporte"] = sintesis.generar_reporte(res["analisis"])
    res["motor"] = "local (respaldo)"
    res["error"] = None
    ir("plan")


def cancelar() -> None:
    st.session_state.resultado = None
    ir("revision")


def pantalla_agentes() -> None:
    ui.escuchar("Estamos preparando tu plan. Un equipo de 4 asistentes trabaja en orden. "
                "Cada uno revisa el trabajo del anterior.")
    st.markdown("<div style='text-align:center;font-size:48px'>🌱</div>", unsafe_allow_html=True)
    st.markdown("<h2 style='text-align:center'>Estamos preparando tu plan</h2>", unsafe_allow_html=True)
    st.markdown("<p style='text-align:center'>Un equipo de 4 asistentes trabaja en orden. "
                "Cada uno revisa el trabajo del anterior.</p>", unsafe_allow_html=True)
    progreso = st.progress(0.0, text="Avance general")
    aviso = st.empty()
    lugares = [st.empty() for _ in AGENTES]

    def pintar(i: int, estado: str, lineas: list[str]) -> None:
        icono, nombre, _, _ = AGENTES[i]
        lugares[i].markdown(ui.tarjeta_agente(icono, nombre, estado, lineas, activo=estado == "trabajando"),
                            unsafe_allow_html=True)

    resultado = st.session_state.resultado
    if resultado is None:
        for i in range(len(AGENTES)):
            pintar(i, "espera", EN_ESPERA[i])
        analisis = calc.analizar(P)
        resumen = lineas_resumen(analisis)
        motor = motor_activo()
        resultado = {"analisis": analisis, "lineas": resumen, "motor": motor, "tareas": [],
                     "reporte": None, "error": None}

        if motor == "local":
            for i in range(len(AGENTES)):
                pintar(i, "trabajando", TRABAJANDO[i])
                progreso.progress(i / 4 + 0.1, text=f"Avance general · {AGENTES[i][1]}")
                time.sleep(0.7)
                if i == 2:
                    aviso.markdown(f'<div class="m-warn">⚠️ <strong>Usamos un dato guardado.</strong> '
                                   f'Las tasas son de referencia (guardadas el {calc.FECHA_TASAS}). '
                                   f'Te lo diremos en «Datos que conviene confirmar».</div>',
                                   unsafe_allow_html=True)
                pintar(i, "listo", resumen[i])
            progreso.progress(1.0, text="Avance general · 100 %")
            resultado["reporte"] = sintesis.generar_reporte(analisis)
        else:
            pintar(0, "trabajando", TRABAJANDO[0])
            progreso.progress(0.1, text="Avance general · los agentes están trabajando (puede tardar un minuto)")

            def al_terminar(i, salida):
                try:
                    pintar(i, "listo", resumen[i])
                    if i + 1 < len(AGENTES):
                        pintar(i + 1, "trabajando", TRABAJANDO[i + 1])
                    progreso.progress(min((i + 1) / 4, 1.0), text="Avance general")
                except Exception:
                    pass  # si CrewAI llama desde otro hilo, solo se omite la actualización visual

            try:
                salida = agentes.ejecutar_crew(P, al_terminar)
                resultado["tareas"] = salida["tareas"]
                valido, _ = sintesis.revisar_secciones(salida["reporte"])
                resultado["reporte"] = salida["reporte"] if valido else sintesis.generar_reporte(analisis)
                for i in range(len(AGENTES)):
                    pintar(i, "listo", resumen[i])
                progreso.progress(1.0, text="Avance general · 100 %")
            except Exception as error:  # falla del modelo, de la red o de la llave
                resultado["error"] = f"{type(error).__name__}: {error}"
        st.session_state.resultado = resultado
    else:
        for i in range(len(AGENTES)):
            pintar(i, "listo" if not resultado["error"] else "detenido", resultado["lineas"][i])
        progreso.progress(1.0, text="Avance general · 100 %")
        aviso.markdown(f'<div class="m-warn">⚠️ <strong>Usamos un dato guardado.</strong> Las tasas son de '
                       f'referencia (guardadas el {calc.FECHA_TASAS}).</div>', unsafe_allow_html=True)

    if resultado["error"]:
        ui.html('<div class="m-error">⚠️ <strong>Un asistente tuvo un problema.</strong> Puedes reintentar '
                'o continuar con el plan calculado (las cifras no cambian; solo la redacción).</div>')
        with st.expander("Ver el error"):
            st.code(resultado["error"])
        st.button("🔁 Reintentar", type="primary", on_click=reintentar)
        st.button("Continuar con el plan calculado →", on_click=seguir_sin_ia)
    else:
        ui.html('<div class="m-ok">✓ <strong>Tu plan está listo.</strong></div>')
        st.button("Ver mi plan →", type="primary", on_click=ir, args=("plan",))

    with st.expander("🔧 Ver detalle técnico — herramientas que usa cada asistente"):
        st.dataframe(pd.DataFrame([{"Asistente": n, "Agente (CrewAI)": a, "Herramientas": h}
                                   for _, n, a, h in AGENTES]), hide_index=True)
        st.caption("Proceso secuencial (Process.sequential). Toda cifra sale de funciones de Python; "
                   f"motor usado: {resultado['motor']}.")
        for tarea in resultado.get("tareas") or []:
            with st.expander(f"Salida de la tarea «{tarea['nombre']}»"):
                st.markdown(tarea["texto"])
    ui.html('<p class="m-muted" style="text-align:center">🛡️ Usamos solo los datos que confirmaste. '
            'No movemos ni guardamos dinero.</p>')
    st.button("Cancelar", on_click=cancelar)


# ---------------------------------------------------------------------------
# V4–V6 · Tu plan (Mi plan · Opciones · Pendientes · Ayuda)
# ---------------------------------------------------------------------------
def grafica_simulador(serie: list[dict]):
    df = pd.DataFrame(serie)
    df["Escenario"] = df["escenario"].map(NOMBRES_ESCENARIO)
    ancho = df.pivot(index="edad", columns="escenario", values="saldo_hoy").reset_index()
    eje_x = alt.X("edad:Q", title="Tu edad", axis=alt.Axis(format="d", tickMinStep=1))
    banda = alt.Chart(ancho).mark_area(opacity=0.14, color=ui.VERDE).encode(
        x=eje_x, y="conservadora:Q", y2="optimista:Q")
    dominio = ["Optimista", "Base", "Conservador"]
    lineas = alt.Chart(df).mark_line(strokeWidth=3).encode(
        x=eje_x,
        y=alt.Y("saldo_hoy:Q", title="Pesos de hoy", axis=alt.Axis(format="$,.0f")),
        color=alt.Color("Escenario:N", scale=alt.Scale(domain=dominio, range=["#785900", ui.VERDE, ui.CAFE]),
                        legend=alt.Legend(orient="bottom", title=None, labelFontSize=14)),
        strokeDash=alt.StrokeDash("Escenario:N", scale=alt.Scale(domain=dominio, range=[[2, 3], [1, 0], [7, 4]]),
                                  legend=None),
        tooltip=[alt.Tooltip("Escenario:N"), alt.Tooltip("edad:Q", title="Edad"),
                 alt.Tooltip("saldo_hoy:Q", title="Saldo (pesos de hoy)", format="$,.0f")],
    )
    return (banda + lineas).properties(height=300)


@st.dialog("¿De dónde sale esta cifra?")
def dialogo_cifra(a: dict, instrumento: str, monto: float) -> None:
    p, ing, r = a["perfil"], a["ingresos"], a["riesgo"]
    escenarios = calc.calcular_escenarios(p, ing, r, a["elegibilidad"], ahorro=monto)
    rg = calc.rango_instrumento(escenarios, instrumento)
    fila = next(e for e in a["elegibilidad"] if e["instrumento"] == instrumento)
    ui.html(f"""<div class="m-big">{ui.pesos(rg['base'])}</div>
<p>Escenario base · {fila['nombre']} &nbsp;{ui.badge('estimado')}</p>
<p class="m-muted">En pesos de hoy. Rango posible: de <strong>{ui.pesos(rg['conservadora'])}</strong> (conservador)
a <strong>{ui.pesos(rg['optimista'])}</strong> (optimista).</p>""")
    st.markdown("#### Cómo la calculamos")
    filas = [
        ("Calculado por", "Calculista de escenarios"),
        ("Herramienta", "Proyección de ahorro (función proyectar)"),
        ("Supuestos", f"{ui.pesos(monto)} al mes durante {r['horizonte_anios']} años, tasa base de "
                      f"{rg['tasa_base']:.1f}% anual, inflación de {calc.INFLACION_ANUAL:.0f}% y "
                      f"{rg['meses']['base']} meses al año sin ahorrar en el escenario base"),
        ("Fuente y fecha", f"Tasas de referencia guardadas el {calc.FECHA_TASAS}. Confírmalas en «Pendientes»."),
        ("Regla aplicada por el Revisor de reglas", fila["beneficio"]),
        ("Tus datos, por el Analista de tu perfil",
         f"Semana más baja {ui.pesos(ing['semana_mas_baja'])} × 4.33 − gastos "
         f"{ui.pesos(ing['gastos_fijos_mensuales'])} = ~{ui.pesos(ing['ahorro_mensual'])} al mes"),
    ]
    ui.html("".join(f'<p class="m-muted" style="margin:10px 0 0 0">{k}</p><p style="margin:0">{v}</p>'
                    for k, v in filas))
    if monto != ing["ahorro_mensual"]:
        ui.html('<div class="m-info">Estás viendo un monto ilustrativo que elegiste en el simulador.</div>')
    ui.html('<div class="m-warn">📖 <strong>Por: Explicador.</strong> Es una estimación, no una garantía. '
            'Si cambias tus datos o las tasas cambian, esta cifra también cambia.</div>')
    if st.button("Entendido", type="primary"):
        st.rerun()


def tab_mi_plan(a: dict, reporte: str) -> None:
    p, ing, r = a["perfil"], a["ingresos"], a["riesgo"]
    st.markdown("### Tu situación en pocas palabras")
    ui.html(f"""<div class="m-card"><p class="m-eyebrow">Ahorro posible estimado</p>
<div class="m-big">~{ui.pesos(ing['ahorro_mensual'])} <span style="font-size:18px;font-weight:400">al mes</span></div>
{ui.badge('estimado')} <span class="m-muted">Por: Analista de tu perfil</span></div>""")
    c1, c2 = st.columns(2)
    with c1:
        ui.html(f"""<div class="m-card"><p class="m-eyebrow">Tiempo para tu retiro</p>
<div class="m-big" style="font-size:26px">{r['horizonte_anios']} años</div>
<p class="m-muted">De los {p['edad']} a los {p['edad_retiro']}</p></div>""")
    with c2:
        ui.html(f"""<div class="m-card"><p class="m-eyebrow">Tu perfil</p>
<div class="m-big" style="font-size:26px">{r['perfil_riesgo'].capitalize()}</div>
<p class="m-muted">{RIESGOS.get(p.get('tolerancia_riesgo'), 'Sin respuesta: usamos el más prudente')}</p></div>""")

    if ing["ahorro_mensual"] == 0:
        ui.html(f"""<div class="m-error"><strong>⚠️ Hoy tus gastos fijos ({ui.pesos(ing['gastos_fijos_mensuales'])})
son mayores que lo que ganas en un mes flojo ({ui.pesos(ing['minimo_mensual'])}).</strong><br>
Antes de ahorrar para el retiro, te sugerimos:<br>
• Separar los gastos del negocio de los de la casa.<br>
• Elegir un gasto que puedas bajar este mes.<br>
• Empezar con una meta pequeña, aunque sean 50 pesos a la semana.<br>
• Armar primero un fondo para imprevistos.</div>""")

    st.markdown("### Simulador")
    st.caption("Ejemplo con una de las opciones. Compáralas todas en «Opciones».")
    disponibles = [e["instrumento"] for e in a["elegibilidad"] if e["estatus"] != "no elegible"]
    if not disponibles or not r["horizonte_anios"]:
        ui.html('<div class="m-info">No hay opciones elegibles para simular con tus datos actuales.</div>')
    else:
        elegido = st.segmented_control("Opción", disponibles, default=disponibles[0], key="w_sim_inst",
                                       format_func=lambda i: calc.INSTRUMENTOS[i]["corto"],
                                       label_visibility="collapsed") or disponibles[0]
        base = max(100, ing["ahorro_mensual"] or 500)
        tope = max(2500, int(round(base * 2, -2)))
        st.markdown(f"**{calc.INSTRUMENTOS[elegido]['nombre']}**")
        lugar_grafica = st.container()
        monto = st.slider("¿Cuánto podrías apartar al mes? (ilustrativo, en pesos)", min_value=100,
                          max_value=tope, value=int(base), step=50, key="w_sim_monto")
        with lugar_grafica:
            ui.grafica(grafica_simulador(calc.serie_instrumento(p, ing, r, elegido, monto)))
            st.caption("ℹ️ En pesos de hoy. Son estimaciones, no garantías.")
        escenarios = calc.calcular_escenarios(p, ing, r, a["elegibilidad"], ahorro=monto)
        rg = calc.rango_instrumento(escenarios, elegido)
        ui.html(f"""<div class="m-card"><p class="m-muted">📖 Por: Explicador</p>
<p>Si apartas cerca de <strong>{ui.pesos(monto)}</strong> al mes durante <strong>{r['horizonte_anios']} años</strong>,
podrías juntar entre <strong>{ui.pesos(rg['conservadora'])}</strong> y <strong>{ui.pesos(rg['optimista'])}</strong>
en pesos de hoy (escenario base: {ui.pesos(rg['base'])}). El resultado depende de cómo se comporte el mercado.</p>
<p class="m-muted">🧮 Por: Calculista de escenarios · Tasas de referencia guardadas el {calc.FECHA_TASAS}</p></div>""")
        if st.button("❓ ¿De dónde sale esta cifra?"):
            dialogo_cifra(a, elegido, monto)

    with st.expander("📄 Leer mi plan completo"):
        ui.md(reporte)
        ui.escuchar(reporte, "🔊 Escuchar explicación")


def tab_opciones(a: dict) -> None:
    p = a["perfil"]
    eleg = a["elegibilidad"]
    disponibles = [e for e in eleg if e["estatus"] != "no elegible"]
    st.markdown("### Opciones que puedes considerar")
    st.markdown(f"Son {len(disponibles)} opciones que tú podrías abrir por tu cuenta. "
                "MILPA no las vende ni abre cuentas.")
    ui.html('<div class="m-info"><strong>Ninguna es la mejor para ti:</strong> cada una tiene ventajas y '
            'riesgos. El orden no indica preferencia.</div>')
    rangos = {e["instrumento"]: calc.rango_instrumento(a["escenarios"], e["instrumento"]) for e in eleg}
    maximo = max([rg["optimista"] for rg in rangos.values() if rg] or [1])
    maximo = -(-maximo // 50000) * 50000  # redondeo hacia arriba a 50 mil

    for e in eleg:
        rg = rangos[e["instrumento"]]
        if e["beneficio_aplica"] is True:
            fiscal = "sí, con tope"
        elif e["beneficio_aplica"] is None:
            fiscal = "por confirmar"
        else:
            fiscal = "no por ahora" if e["instrumento"] in ("Afore voluntaria", "PPR") else "no"
        cuerpo = f'<h4>{e["nombre"]}</h4>{ui.badge(e["estatus"])}'
        if rg and a["ingresos"]["ahorro_mensual"] > 0:
            cuerpo += (f'<p class="m-muted" style="margin-top:10px">Podrías juntar a los {p["edad_retiro"]} años '
                       f'(en pesos de hoy)</p><p>Rango: <strong>{ui.pesos(rg["conservadora"])} a '
                       f'{ui.pesos(rg["optimista"])}</strong><br>Base: {ui.pesos(rg["base"])}</p>'
                       + ui.barra_rango(rg["conservadora"], rg["base"], rg["optimista"], maximo))
        if e["estatus"] != "no elegible":
            cuerpo += (f'<p style="margin-top:10px">{ui.chip("💧 Liquidez: " + e["liquidez"])}'
                       f'{ui.chip("🛡️ Riesgo: " + e["nivel_riesgo"])}{ui.chip("🧾 Beneficio fiscal: " + fiscal)}</p>')
        cuerpo += (f'<p class="m-muted">ℹ️ {e["motivo"]}. {e["advertencia"]}.</p>'
                   f'<p class="m-muted">⚖️ Revisado por: Revisor de reglas</p>')
        ui.html(f'<div class="m-card">{cuerpo}</div>')
        with st.expander(f"Ver detalle · {calc.INSTRUMENTOS[e['instrumento']]['corto']}"):
            st.markdown(f"- **Estatus:** {e['estatus']}\n- **Motivo:** {e['motivo']}\n"
                        f"- **Beneficio fiscal:** {e['beneficio']}\n- **Advertencia:** {e['advertencia']}\n"
                        f"- **Fundamento de referencia:** {e['fundamento']}")
            if rg:
                ui.md(f"- **Tasa supuesta (base):** {rg['tasa_base']:.1f}% anual "
                      f"(conservador {rg['tasa_base'] - 1:.1f}%, optimista {rg['tasa_base'] + 1:.1f}%)\n"
                      f"- **Total que aportarías (base):** {ui.pesos(rg['total_aportado_base'])}\n"
                      f"- **Meses al año sin ahorrar:** conservador {rg['meses']['conservadora']}, "
                      f"base {rg['meses']['base']}, optimista {rg['meses']['optimista']}")
    st.caption(f"🧮 Cifras por: Calculista de escenarios. Tasas de referencia guardadas el {calc.FECHA_TASAS}.")

    st.markdown("### Lo que debes saber antes de decidir")
    avisos = []
    if (p.get("fondo_emergencia_meses") or 0) < 3:
        avisos.append("Antes de apartar para tu retiro, procura tener un fondo de emergencia.")
    avisos += [f"{calc.INSTRUMENTOS[e['instrumento']]['corto']}: {e['advertencia']}." for e in disponibles]
    avisos.append("Las cifras están en pesos de hoy y no incluyen comisiones ni impuestos.")
    ui.html("".join(f'<div class="m-warn">⚠️ {t}</div>' for t in avisos))
    ui.escuchar("Opciones que puedes considerar. Ninguna es la mejor para ti. " +
                " ".join(f"{e['nombre']}: {e['motivo']}. {e['advertencia']}." for e in eleg) +
                " Lo que debes saber antes de decidir: " + " ".join(avisos),
                "🔊 Escuchar estas opciones")


def guardar_opinion() -> None:
    ss = st.session_state
    pulgar = ss.get("w_fb_pulgar")
    estrellas = ss.get("w_fb_estrellas")
    carpeta = CARPETA / "salidas"
    carpeta.mkdir(exist_ok=True)
    archivo = carpeta / "opiniones.csv"
    nuevo = not archivo.exists()
    with archivo.open("a", newline="", encoding="utf-8") as f:
        escritor = csv.writer(f)
        if nuevo:
            escritor.writerow(["fecha", "sesion", "le_sirvio", "estrellas", "comentario"])
        escritor.writerow([datetime.now().isoformat(timespec="seconds"), P.get("id_sesion"),
                           {1: "si", 0: "no"}.get(pulgar, ""), "" if estrellas is None else estrellas + 1,
                           ss.get("w_fb_comentario", "")])
    ss.opinion_enviada = True


def tab_pendientes(a: dict, reporte: str) -> None:
    st.markdown("### Siguientes pasos")
    st.markdown("Pequeñas acciones para avanzar a tu ritmo. Tú decides cuándo.")
    pasos = a["pasos"]
    hechos = sum(bool(st.session_state.get(f"w_paso_{i}")) for i in range(len(pasos)))
    st.caption(f"Tu lista · {hechos} de {len(pasos)} listos")
    for i, paso in enumerate(pasos):
        st.checkbox(f"**{paso['titulo']}** — {paso['detalle']}", key=f"w_paso_{i}")

    st.markdown("### Datos que conviene confirmar")
    st.caption("👤 Por: Analista de tu perfil")
    for d in a["por_confirmar"]:
        ui.html(f'<div class="m-card"><p><strong>{d["dato"]}</strong> {ui.badge("por confirmar")}</p>'
                f'<p class="m-muted">{d["ayuda"]}</p></div>')

    st.markdown("### Tu plan")
    nombre = (a["perfil"].get("nombre") or "").strip()
    titulo = f"Plan MILPA de {nombre}" if nombre else "Mi plan MILPA"
    st.download_button("⬇️ Descargar mi plan (para imprimir o guardar como PDF)",
                       data=sintesis.a_html(reporte, titulo).encode("utf-8"),
                       file_name="mi_plan_milpa.html", mime="text/html")
    st.download_button("⬇️ Descargar mi plan (texto Markdown)", data=reporte.encode("utf-8"),
                       file_name="mi_plan_milpa.md", mime="text/markdown")
    ing, r = a["ingresos"], a["riesgo"]
    opciones = ", ".join(calc.INSTRUMENTOS[e["instrumento"]]["corto"] for e in a["elegibilidad"]
                         if e["estatus"] != "no elegible")
    mensaje = (f"🌽 Mi plan MILPA: ahorro posible cerca de {ui.pesos(ing['ahorro_mensual'])} al mes durante "
               f"{r['horizonte_anios']} años. Opciones para revisar: {opciones}. "
               "Es orientación educativa, no asesoría financiera.")
    st.link_button("💬 Compartir mi plan por WhatsApp", "https://wa.me/?text=" + quote(mensaje))
    st.button("✏️ Ajustar mis datos", on_click=ajustar_datos)

    st.markdown("### Recordatorio")
    if st.toggle("Recordarme revisar mi plan cada viernes, al terminar mi semana de ventas", key="w_recordatorio"):
        ui.html('<div class="m-ok">✓ Recordatorio activado: cada viernes.</div>')
        st.caption("En esta versión el recordatorio es demostrativo: todavía no envía avisos.")

    st.markdown("### ¿Te sirvió este plan?")
    st.feedback("thumbs", key="w_fb_pulgar")
    st.caption("Califícalo del 1 al 5")
    st.feedback("stars", key="w_fb_estrellas")
    st.text_area("¿Algo que quieras decirnos? (opcional)", key="w_fb_comentario")
    st.button("Enviar mi opinión", on_click=guardar_opinion)
    if st.session_state.get("opinion_enviada"):
        ui.html('<div class="m-ok">¡Gracias! Guardamos tu opinión.</div>')


GLOSARIO = [
    ("Afore", "Administradora de Fondos para el Retiro. Es la empresa que guarda e invierte el dinero de tu "
              "cuenta individual para el retiro. Puedes tener una aunque trabajes por tu cuenta."),
    ("Aportaciones voluntarias", "Dinero extra que tú decides depositar en tu cuenta Afore, cuando puedas. "
                                 "Se pueden hacer en montos pequeños, por ejemplo desde la app AforeMóvil."),
    ("PPR (Plan Personal de Retiro)", "Cuenta de ahorro a largo plazo que ofrecen bancos, aseguradoras y "
                                      "operadoras. Su ventaja principal es fiscal: si presentas declaración "
                                      "anual, puedes deducir lo que aportas, con topes. Si sacas el dinero antes "
                                      "de tiempo, pierdes ese beneficio y pagas impuestos."),
    ("CETES", "Certificados de la Tesorería de la Federación. Le prestas dinero al gobierno por un plazo corto "
              "(por ejemplo 28, 91, 182 o 364 días) y te paga intereses. En cetesdirecto puedes empezar "
              "desde 100 pesos."),
    ("Fondo de inversión", "Juntas tu dinero con el de muchas personas y una operadora lo invierte. Los fondos "
                           "de deuda suelen moverse menos que los de acciones, pero su valor también puede bajar."),
    ("UMA", "Unidad de Medida y Actualización. Es un valor que publica el INEGI cada año y se usa para fijar "
            "topes, por ejemplo el máximo que puedes deducir. Para 2026 usamos 42,794.64 pesos anuales."),
    ("Pesos de hoy", "Una cantidad futura ajustada por la inflación, para que veas cuánto podrías comprar con "
                     "ese dinero si lo tuvieras hoy."),
    ("Liquidez", "Qué tan rápido y fácil puedes sacar tu dinero sin perder parte de él."),
    ("Declaración anual", "Trámite ante el SAT donde informas tus ingresos del año. De ella depende si puedes "
                          "aprovechar beneficios fiscales como la deducción del PPR."),
    ("Escenarios conservador, base y optimista", "Tres caminos posibles para tu ahorro: con menos rendimiento y "
                                                 "algunos meses sin aportar, uno intermedio, y uno con más "
                                                 "rendimiento y sin meses sin aportar. No son promesas."),
]


def tab_ayuda() -> None:
    st.markdown("### Glosario rápido")
    st.caption("Toca una palabra para ver qué significa.")
    for termino, definicion in GLOSARIO:
        with st.expander(termino):
            st.markdown(definicion)
    st.markdown("### ¿Dónde buscar ayuda oficial?")
    st.link_button("Asesores en inversiones registrados (CNBV)",
                   "https://www.gob.mx/cnbv/acciones-y-programas/asesores-en-inversiones")
    st.link_button("CONSAR · Información sobre tu Afore", "https://www.gob.mx/consar")
    st.link_button("cetesdirecto", "https://www.cetesdirecto.com")
    st.markdown("### Acerca de MILPA")
    st.markdown(
        "MILPA es un sistema de cuatro asistentes que trabajan en orden: el **Analista de tu perfil** ordena "
        "tus números, el **Revisor de reglas** revisa qué opciones puedes usar, el **Calculista de escenarios** "
        "proyecta cuánto podrías juntar y el **Explicador** te lo cuenta en español claro. Toda cifra sale de "
        "cálculos fijos en Python; los asistentes solo la explican.")
    ui.html('<div class="m-info">MILPA ofrece orientación educativa. No sustituye a un asesor financiero '
            'certificado. Las cifras son estimaciones y no garantizan resultados.</div>')


def pantalla_plan() -> None:
    res = st.session_state.resultado
    if not res or not res.get("reporte"):
        ir("revision")
        st.rerun()
    a = res["analisis"]
    nombre = (a["perfil"].get("nombre") or "").strip()
    ui.html('<div class="m-ok" style="background:#2E6B3A;color:#fff;border-left-color:#125224">'
            '✓ <strong>Tu plan está listo</strong></div>')
    st.markdown(f"## Tu plan{', ' + nombre if nombre else ''}")
    st.markdown("Esto es una guía educativa para que conozcas tus opciones. **Tú decides qué hacer.**")
    ing, r = a["ingresos"], a["riesgo"]
    ui.escuchar(f"Tu plan está listo. Tu ahorro posible estimado es de {ing['ahorro_mensual']} pesos al mes. "
                f"Faltan {r['horizonte_anios']} años para tu retiro y tu perfil es {r['perfil_riesgo']}. "
                "Revisa las pestañas Mi plan, Opciones, Pendientes y Ayuda.")
    mi_plan, opciones, pendientes, ayuda = st.tabs(["🌱 Mi plan", "🏦 Opciones", "✅ Pendientes", "💬 Ayuda"])
    with mi_plan:
        tab_mi_plan(a, res["reporte"])
    with opciones:
        tab_opciones(a)
    with pendientes:
        tab_pendientes(a, res["reporte"])
    with ayuda:
        tab_ayuda()
    pie_aviso()
    st.button("🔄 Nueva consulta", on_click=reiniciar)


# ---------------------------------------------------------------------------
# Enrutador
# ---------------------------------------------------------------------------
PANTALLAS = {
    "bienvenida": pantalla_bienvenida,
    "captura": pantalla_captura,
    "revision": pantalla_revision,
    "detenido": pantalla_detenido,
    "agentes": pantalla_agentes,
    "plan": pantalla_plan,
}

barra_lateral()
PANTALLAS.get(st.session_state.pantalla, pantalla_bienvenida)()
