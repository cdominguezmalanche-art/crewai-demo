"""
Piezas visuales de MILPA: estilos, tarjetas, etiquetas y el botón «Escuchar».

Los colores, tipografía y tamaños salen del DESIGN.md que generó Stitch
(Milpa Orientación Retiro): verde bosque, oro cálido, café tierra y fondo
pergamino, con Atkinson Hyperlegible y texto mínimo de 18 px.
"""
from __future__ import annotations

import json

import streamlit as st
import streamlit.components.v1 as components

VERDE = "#2E6B3A"
VERDE_OSCURO = "#125224"
ORO = "#F2B705"
CAFE = "#6D4C41"
PERGAMINO = "#FAF7F0"
TEXTO = "#221F1C"

CSS = """
<style>
@import url('https://fonts.googleapis.com/css2?family=Atkinson+Hyperlegible:wght@400;700&display=swap');

html, body, [class*="st-"], .stMarkdown, button, input, textarea {
  font-family: 'Atkinson Hyperlegible', 'Atkinson Hyperlegible Next', system-ui, sans-serif !important;
}
.stApp { background: #FAF7F0; }
.block-container { max-width: 640px; padding-top: 2.2rem; padding-bottom: 4rem; }
.stMarkdown p, .stMarkdown li, label, .stRadio label p, .stCheckbox label p { font-size: 18px !important; line-height: 1.5; }
h1, h2, h3 { color: #125224; font-weight: 700 !important; }

/* Botones: altos, redondeados y de ancho completo (áreas táctiles de 48 px o más) */
div.stButton > button, div.stDownloadButton > button, div.stLinkButton > a,
button[kind="primary"], button[kind="secondary"] {
  width: 100%; min-height: 52px; border-radius: 12px; font-size: 18px; font-weight: 700;
}
button[kind="primary"] { background: #2E6B3A; border-color: #2E6B3A; }
button[kind="primary"]:hover { background: #23532C; border-color: #23532C; }
button[kind="secondary"] { border: 2px solid #2E6B3A; color: #125224; background: #FFFFFF; }
input, textarea { font-size: 20px !important; min-height: 48px; }
div[data-testid="stNumberInput"] input { font-weight: 700; font-size: 24px !important; }

/* Tarjetas */
.m-card { background: #FFFFFF; border-radius: 16px; padding: 20px 22px; margin: 0 0 16px 0;
  border: 1px solid rgba(109,76,65,0.12);
  box-shadow: 0 4px 16px rgba(46,107,58,0.06), 0 1px 3px rgba(109,76,65,0.08); }
.m-card h4 { margin: 0 0 6px 0; color: #221F1C; font-size: 20px; }
.m-card p { margin: 4px 0; font-size: 18px; color: #221F1C; }
.m-muted { color: #414940 !important; font-size: 16px !important; }
.m-eyebrow { color: #6D4C41; font-weight: 700; font-size: 14px; letter-spacing: .06em; text-transform: uppercase; margin-bottom: 2px; }
.m-hero { text-align: center; padding: 8px 0 4px 0; }
.m-hero .logo { font-size: 56px; line-height: 1; }
.m-hero .lema { color: #6D4C41; font-size: 17px; margin-top: 4px; }
.m-hero h1 { font-size: 30px; line-height: 38px; margin: 10px 0 8px 0; }
.m-big { font-size: 30px; font-weight: 700; color: #125224; line-height: 1.2; }
.m-info { background: #E8F0FB; border-left: 5px solid #1565C0; border-radius: 12px; padding: 14px 18px; margin-bottom: 16px; color: #0D3C78; font-size: 17px; }
.m-warn { background: #FFF4DA; border-left: 5px solid #B26A00; border-radius: 12px; padding: 14px 18px; margin-bottom: 16px; color: #5B3A00; font-size: 17px; }
.m-error { background: #FFDAD6; border-left: 5px solid #C62828; border-radius: 12px; padding: 14px 18px; margin-bottom: 16px; color: #6E0A0A; font-size: 17px; }
.m-ok { background: #E3F1E4; border-left: 5px solid #2E7D32; border-radius: 12px; padding: 14px 18px; margin-bottom: 16px; color: #124A17; font-size: 17px; }
.m-bubble { background: #FFFFFF; border-radius: 4px 16px 16px 16px; padding: 16px 18px; margin: 6px 0 16px 0; border: 1px solid rgba(109,76,65,0.12); font-size: 18px; }
.m-agent-tag { display: inline-block; background: #F0EEE7; border-radius: 999px; padding: 6px 14px; font-weight: 700; font-size: 15px; color: #125224; }

/* Etiquetas tipo píldora */
.m-badge { display: inline-block; border-radius: 999px; padding: 3px 12px; font-size: 14px; font-weight: 700; margin: 2px 4px 2px 0; white-space: nowrap; }
.b-declarado, .b-elegible, .b-listo { background: #B0F2B4; color: #002108; }
.b-estimado, .b-condiciones, .b-trabajando { background: #FFDF9D; color: #251A00; }
.b-falta, .b-noelegible, .b-detenido { background: #FFDAD6; color: #93000A; }
.b-espera, .b-neutro { background: #E5E2DB; color: #414940; }
.b-chip { background: #F6F3EC; color: #5F4035; border: 1px solid rgba(109,76,65,0.3); }

/* Indicador de pasos */
.m-steps { display: flex; gap: 6px; margin: 8px 0 4px 0; }
.m-steps div { flex: 1; height: 8px; border-radius: 999px; background: #E5E2DB; }
.m-steps div.on { background: #F2B705; }
.m-steps-labels { display: flex; gap: 6px; font-size: 14px; color: #414940; margin-bottom: 14px; }
.m-steps-labels span { flex: 1; text-align: center; }
.m-steps-labels span.on { color: #125224; font-weight: 700; }

/* Agentes trabajando */
.m-agent { display: flex; gap: 14px; align-items: flex-start; }
.m-agent .ico { font-size: 30px; width: 46px; height: 46px; border-radius: 50%; background: #F0EEE7;
  display: flex; align-items: center; justify-content: center; flex-shrink: 0; }
.m-agent.activo { border-left: 5px solid #6D4C41; }
.m-agent ul { margin: 6px 0 0 0; padding-left: 18px; }
.m-agent li { font-size: 16px; color: #414940; }

/* Barra de rango de las opciones */
.m-range { position: relative; height: 12px; background: #E5E2DB; border-radius: 999px; margin: 14px 0 4px 0; }
.m-range .fill { position: absolute; height: 12px; background: #2E6B3A; border-radius: 999px; }
.m-range .base { position: absolute; top: -4px; width: 4px; height: 20px; background: #F2B705; border-radius: 2px; }
.m-range-labels { display: flex; justify-content: space-between; font-size: 13px; color: #414940; }
</style>
"""


def estilos() -> None:
    st.markdown(CSS, unsafe_allow_html=True)


def pesos(valor) -> str:
    return f"${valor:,.0f}"


def html(texto: str) -> None:
    """Pinta HTML propio. Quita sangrías (Markdown las vería como código) y escapa el signo $."""
    limpio = "\n".join(linea.strip() for linea in texto.strip().splitlines())
    st.markdown(limpio.replace("$", "&#36;"), unsafe_allow_html=True)


def md(texto: str) -> None:
    """Markdown normal, escapando $ para que Streamlit no lo lea como fórmula."""
    st.markdown(texto.replace("$", r"\$"))


ETIQUETAS = {
    "declarado": ("b-declarado", "✓ Declarado"),
    "estimado": ("b-estimado", "◷ Estimado"),
    "falta": ("b-falta", "! Falta"),
    "elegible": ("b-elegible", "✓ Elegible"),
    "elegible con condiciones": ("b-condiciones", "⚠ Con condiciones"),
    "no elegible": ("b-noelegible", "✕ No elegible"),
    "listo": ("b-listo", "✓ Listo"),
    "trabajando": ("b-trabajando", "◌ Trabajando…"),
    "espera": ("b-espera", "◷ En espera"),
    "detenido": ("b-detenido", "❚❚ Detenido"),
    "por confirmar": ("b-condiciones", "⚠ Por confirmar"),
}


def badge(estado: str, texto: str | None = None) -> str:
    clase, etiqueta = ETIQUETAS.get(estado, ("b-neutro", estado))
    return f'<span class="m-badge {clase}">{texto or etiqueta}</span>'


def chip(texto: str) -> str:
    return f'<span class="m-badge b-chip">{texto}</span>'


def indicador_pasos(paso: int, nombres=("Sobre ti", "Ingresos", "Gastos", "Tu meta")) -> None:
    barras = "".join(f'<div class="{"on" if i <= paso else ""}"></div>' for i in range(1, len(nombres) + 1))
    etiquetas = "".join(
        f'<span class="{"on" if i == paso else ""}">{"✓ " if i < paso else ""}{n}</span>'
        for i, n in enumerate(nombres, start=1))
    html(f'<div class="m-steps">{barras}</div><div class="m-steps-labels">{etiquetas}</div>')


def burbuja_agente(mensaje: str, agente: str = "Analista de tu perfil", icono: str = "👤") -> None:
    html(f'<span class="m-agent-tag">{icono} {agente}</span><div class="m-bubble">{mensaje}</div>')


def tarjeta_agente(icono: str, nombre: str, estado: str, lineas: list[str], activo: bool = False) -> str:
    items = "".join(f"<li>{l}</li>" for l in lineas)
    return (f'<div class="m-card m-agent {"activo" if activo else ""}"><div class="ico">{icono}</div>'
            f'<div style="flex:1"><h4 style="display:inline">{nombre}</h4> &nbsp;{badge(estado)}'
            f'<ul>{items}</ul></div></div>').replace("$", "&#36;")


def barra_rango(conservador: float, base: float, optimista: float, maximo: float) -> str:
    maximo = maximo or 1
    izq = conservador / maximo * 100
    ancho = max((optimista - conservador) / maximo * 100, 1)
    pos_base = base / maximo * 100
    return (f'<div class="m-range"><div class="fill" style="left:{izq:.1f}%;width:{ancho:.1f}%"></div>'
            f'<div class="base" style="left:{pos_base:.1f}%"></div></div>'
            f'<div class="m-range-labels"><span>&#36;0</span><span>&#36;{maximo:,.0f}</span></div>')


def escuchar(texto: str, etiqueta: str = "🔊 Escuchar pantalla") -> None:
    """Botón que lee el texto en voz alta con la voz en español del navegador."""
    t = json.dumps(texto.replace("$", " pesos ").replace("~", "cerca de "))
    components.html(f"""
<button id="b" style="width:100%;min-height:48px;border-radius:999px;border:none;background:{ORO};
 color:{TEXTO};font:700 17px 'Atkinson Hyperlegible',system-ui,sans-serif;cursor:pointer">{etiqueta}</button>
<script>
const texto = {t};
const b = document.getElementById('b');
b.onclick = () => {{
  const s = window.speechSynthesis;
  if (!s) {{ b.innerText = 'Tu navegador no puede leer en voz alta'; return; }}
  if (s.speaking) {{ s.cancel(); b.innerText = {json.dumps(etiqueta)}; return; }}
  const u = new SpeechSynthesisUtterance(texto);
  u.lang = 'es-MX'; u.rate = 0.95;
  u.onend = () => {{ b.innerText = {json.dumps(etiqueta)}; }};
  b.innerText = '⏹ Detener lectura';
  s.speak(u);
}};
</script>""", height=56)


def grafica(chart) -> None:
    """st.altair_chart compatible con versiones nuevas (width) y anteriores (use_container_width)."""
    try:
        st.altair_chart(chart, width="stretch")
    except TypeError:
        st.altair_chart(chart, use_container_width=True)
