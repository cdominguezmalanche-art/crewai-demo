"""
Cálculos deterministas de MILPA.

Este módulo es el "motor de números" de la app. Está portado del notebook
MILPA_Agentes.ipynb (Fase 3, repositorio crewai-demo) con un solo cambio de
fondo: en el notebook las funciones leían el archivo formulario_usuario.json;
aquí reciben el perfil como un diccionario, para que la app de Streamlit pueda
llamarlas cada vez que el usuario cambia un dato.

Regla del proyecto (Fases 3 y 4): toda cifra que ve el usuario sale de estas
funciones de Python. Los agentes de lenguaje solo interpretan y explican.
"""
from __future__ import annotations

from typing import Any

# ---------------------------------------------------------------------------
# Supuestos de referencia (los mismos del notebook de la Fase 3)
# ---------------------------------------------------------------------------
SEMANAS_POR_MES = 4.33
INFLACION_ANUAL = 4.0          # % anual
UMA_ANUAL = 42794.64           # UMA 2026 anual publicada por el INEGI
FECHA_TASAS = "08/11/2026"     # fecha en que se guardaron las tasas de referencia

TASAS = [
    {"instrumento": "Afore voluntaria", "tasa_anual": 8.0},
    {"instrumento": "PPR", "tasa_anual": 7.5},
    {"instrumento": "CETES", "tasa_anual": 7.0},
    {"instrumento": "Fondo de inversión", "tasa_anual": 6.5},
]

# Datos de presentación de cada instrumento (orden fijo: no indica preferencia)
INSTRUMENTOS = {
    "Afore voluntaria": {
        "nombre": "Aportaciones voluntarias a la Afore",
        "corto": "Afore",
        "liquidez": "baja",
        "riesgo": "bajo",
        "fundamento": "LSAR y LISR art. 151, fr. V",
    },
    "PPR": {
        "nombre": "PPR (Plan Personal de Retiro)",
        "corto": "PPR",
        "liquidez": "baja",
        "riesgo": "bajo a medio",
        "fundamento": "LISR arts. 151, fr. V y 185",
    },
    "CETES": {
        "nombre": "CETES (cetesdirecto)",
        "corto": "CETES",
        "liquidez": "media",
        "riesgo": "bajo",
        "fundamento": "Condiciones de operación de cetesdirecto (SHCP)",
    },
    "Fondo de inversión": {
        "nombre": "Fondos de inversión",
        "corto": "Fondos",
        "liquidez": "media",
        "riesgo": "medio",
        "fundamento": "Prospecto de cada fondo (revisar con la operadora)",
    },
}

CAMPOS_CRITICOS = ["edad", "ingresos", "gastos_fijos_mensuales", "dependientes", "edad_retiro"]


# ---------------------------------------------------------------------------
# Perfiles de arranque
# ---------------------------------------------------------------------------
def perfil_vacio() -> dict[str, Any]:
    """Perfil en blanco con todos los campos que captura la app."""
    return {
        "id_sesion": "sesion-local",
        "nombre": "",
        "edad": None,
        "ocupacion": "",
        "frecuencia": "semana",          # dia | semana | mes
        "dias_por_semana": 6,
        "modo_ingresos": "aproximado",   # aproximado | detallado
        "ingreso_normal": None,          # en la unidad de "frecuencia"
        "ingreso_bajo": None,
        "ingresos_semanales": [None] * 8,
        "gastos_fijos_mensuales": None,
        "gastos_confirmados_valor": None,
        "dependientes": None,
        "fondo_emergencia_meses": None,
        "meta": "Complementar mi retiro",
        "edad_retiro": None,
        "tolerancia_riesgo": None,       # baja | media | alta
        "presenta_declaracion_anual": None,  # True | False | None (no sé)
        "tiene_cuenta_afore": None,          # True | False | None (no sé)
    }


def perfil_demo() -> dict[str, Any]:
    """Caso de prueba de la Fase 3 (Rosa, datos ficticios)."""
    p = perfil_vacio()
    p.update({
        "id_sesion": "demo-001",
        "nombre": "Rosa",
        "edad": 38,
        "ocupacion": "Vende tamales en un mercado de Puebla",
        "frecuencia": "semana",
        "modo_ingresos": "detallado",
        "ingreso_normal": 2500,
        "ingreso_bajo": 1800,
        "ingresos_semanales": [1800, 2200, 3500, 2600, 1900, 3100, 2800, 2400],
        "gastos_fijos_mensuales": 6500,
        "dependientes": 2,
        "fondo_emergencia_meses": 1,
        "meta": "Complementar su retiro a los 65 años",
        "edad_retiro": 65,
        "tolerancia_riesgo": "baja",
        "presenta_declaracion_anual": False,
        "tiene_cuenta_afore": True,
    })
    return p


# ---------------------------------------------------------------------------
# Agente de perfilamiento: ingresos y riesgo
# ---------------------------------------------------------------------------
def _factor_semanal(perfil: dict) -> float:
    """Cuántas veces cabe el monto capturado en una semana."""
    frecuencia = perfil.get("frecuencia") or "semana"
    if frecuencia == "dia":
        return float(perfil.get("dias_por_semana") or 6)
    if frecuencia == "mes":
        return 1 / SEMANAS_POR_MES
    return 1.0


def semanas_capturadas(perfil: dict) -> list[float]:
    return [float(x) for x in perfil.get("ingresos_semanales") or [] if x not in (None, "")]


def calcular_ingresos(perfil: dict) -> dict | None:
    """
    Convierte los ingresos a base mensual y calcula cuánto puede ahorrar.
    Igual que en el notebook: ahorro = semana más baja × 4.33 − gastos fijos.
    Devuelve None si todavía no hay ingresos capturados.
    """
    gastos = float(perfil.get("gastos_fijos_mensuales") or 0)

    if perfil.get("modo_ingresos") == "detallado":
        ingresos = semanas_capturadas(perfil)
        if not ingresos:
            return None
        promedio = sum(ingresos) / len(ingresos)
        minimo = min(ingresos)
        maximo = max(ingresos)
        diferencias = [(x - promedio) ** 2 for x in ingresos]
        desviacion = (sum(diferencias) / len(ingresos)) ** 0.5
        variacion = desviacion / promedio if promedio else 0.0
        metodo = f"tus últimas {len(ingresos)} semanas"
    else:
        normal = perfil.get("ingreso_normal")
        if normal in (None, ""):
            return None
        factor = _factor_semanal(perfil)
        promedio = float(normal) * factor
        bajo = perfil.get("ingreso_bajo")
        minimo = float(bajo) * factor if bajo not in (None, "") else promedio
        minimo = min(minimo, promedio)
        maximo = promedio + (promedio - minimo)
        # Sin el detalle semanal, la variación se aproxima con la mitad del rango
        variacion = (promedio - minimo) / (2 * promedio) if promedio else 0.0
        metodo = "tu semana normal y tu semana floja (aproximado)"

    ahorro = minimo * SEMANAS_POR_MES - gastos
    if ahorro < 0:
        ahorro = 0

    return {
        "promedio_semanal": round(promedio),
        "semana_mas_baja": round(minimo),
        "promedio_mensual": round(promedio * SEMANAS_POR_MES),
        "minimo_mensual": round(minimo * SEMANAS_POR_MES),
        "maximo_mensual": round(maximo * SEMANAS_POR_MES),
        "variacion": round(variacion, 2),
        "ahorro_mensual": round(ahorro),
        "balance_promedio": round(promedio * SEMANAS_POR_MES - gastos),
        "gastos_fijos_mensuales": round(gastos),
        "metodo": metodo,
        "como_se_calcula_el_ahorro": "ingreso de la semana más baja × 4.33 − gastos fijos",
    }


def calcular_riesgo(perfil: dict) -> dict:
    """
    Compara el riesgo que dice tener el usuario con el que puede asumir y se
    queda con el más conservador (misma regla del notebook).
    """
    edad = perfil.get("edad")
    edad_retiro = perfil.get("edad_retiro")
    horizonte = (edad_retiro - edad) if (edad and edad_retiro) else None

    tolerancia = perfil.get("tolerancia_riesgo")
    if tolerancia == "media":
        declarado = "moderado"
    elif tolerancia == "alta":
        declarado = "dinamico"
    else:  # "baja" o sin respuesta: se asume lo más prudente
        declarado = "conservador"

    fondo = perfil.get("fondo_emergencia_meses") or 0
    dependientes = perfil.get("dependientes") or 0
    if fondo < 3 or dependientes >= 2:
        objetivo = "conservador"
    elif horizonte is not None and horizonte >= 15:
        objetivo = "dinamico"
    else:
        objetivo = "moderado"

    if "conservador" in (declarado, objetivo):
        perfil_riesgo = "conservador"
    elif "moderado" in (declarado, objetivo):
        perfil_riesgo = "moderado"
    else:
        perfil_riesgo = "dinamico"

    return {
        "declarado": declarado,
        "objetivo": objetivo,
        "perfil_riesgo": perfil_riesgo,
        "horizonte_anios": horizonte,
    }


# ---------------------------------------------------------------------------
# Agente normativo: elegibilidad
# ---------------------------------------------------------------------------
def calcular_elegibilidad(perfil: dict, riesgo: dict | None = None) -> list[dict]:
    """Matriz de reglas del notebook: qué instrumentos puede considerar el usuario."""
    riesgo = riesgo or calcular_riesgo(perfil)
    tope = 5 * UMA_ANUAL
    declaracion = perfil.get("presenta_declaracion_anual")

    if declaracion is True:
        beneficio = f"Deducible hasta {tope:,.0f} pesos al año (LISR, art. 151, fr. V)"
        aplica = True
    elif declaracion is False:
        beneficio = "No aplica porque no presentas declaración anual"
        aplica = False
    else:
        beneficio = "Por confirmar: depende de si presentas declaración anual"
        aplica = None

    filas: list[dict] = []
    afore = perfil.get("tiene_cuenta_afore")
    if afore is True:
        filas.append({"instrumento": "Afore voluntaria", "estatus": "elegible",
                      "motivo": "Ya tienes cuenta Afore", "beneficio": beneficio, "beneficio_aplica": aplica,
                      "advertencia": "Si retiras antes del retiro pierdes el beneficio fiscal"})
    elif afore is False:
        filas.append({"instrumento": "Afore voluntaria", "estatus": "no elegible",
                      "motivo": "No tienes cuenta Afore", "beneficio": beneficio, "beneficio_aplica": aplica,
                      "advertencia": "Primero tendrías que abrir una cuenta"})
    else:
        filas.append({"instrumento": "Afore voluntaria", "estatus": "elegible con condiciones",
                      "motivo": "Confirma si ya tienes una cuenta Afore", "beneficio": beneficio,
                      "beneficio_aplica": aplica,
                      "advertencia": "Si no tienes cuenta, primero tendrías que abrir una"})

    filas.append({"instrumento": "PPR", "estatus": "elegible con condiciones",
                  "motivo": "Su ventaja principal es fiscal", "beneficio": beneficio, "beneficio_aplica": aplica,
                  "advertencia": "Es a largo plazo y sacar el dinero antes tiene costo fiscal"})

    filas.append({"instrumento": "CETES", "estatus": "elegible",
                  "motivo": "Se puede invertir desde 100 pesos", "beneficio": "No deducible",
                  "beneficio_aplica": False, "advertencia": "La tasa cambia en cada subasta"})

    if riesgo["perfil_riesgo"] == "conservador":
        filas.append({"instrumento": "Fondo de inversión", "estatus": "elegible con condiciones",
                      "motivo": "Perfil conservador: solo fondos de deuda", "beneficio": "No deducible",
                      "beneficio_aplica": False, "advertencia": "El valor del fondo puede bajar"})
    else:
        filas.append({"instrumento": "Fondo de inversión", "estatus": "elegible",
                      "motivo": "Va con tu perfil de riesgo", "beneficio": "No deducible",
                      "beneficio_aplica": False, "advertencia": "El valor del fondo puede bajar"})

    for fila in filas:
        info = INSTRUMENTOS[fila["instrumento"]]
        fila["nombre"] = info["nombre"]
        if fila["instrumento"] == "Fondo de inversión" and riesgo["perfil_riesgo"] == "conservador":
            fila["nombre"] = "Fondos de inversión (solo de deuda)"
        fila["liquidez"] = info["liquidez"]
        fila["nivel_riesgo"] = info["riesgo"]
        fila["fundamento"] = info["fundamento"]
    return filas


# ---------------------------------------------------------------------------
# Agente de escenarios: proyecciones
# ---------------------------------------------------------------------------
def proyectar(ahorro_mensual, anios, tasa_anual, meses_sin_ahorrar, inflacion_anual=INFLACION_ANUAL):
    """Cuánto junta el usuario si ahorra cada mes hasta su retiro (igual que el notebook)."""
    tasa_mensual = tasa_anual / 100 / 12
    saldo = 0.0
    aportado = 0.0
    for mes in range(anios * 12):
        saldo = saldo * (1 + tasa_mensual)
        if (mes % 12) < 12 - meses_sin_ahorrar:
            saldo = saldo + ahorro_mensual
            aportado = aportado + ahorro_mensual
    saldo_hoy = saldo / ((1 + inflacion_anual / 100) ** anios)
    return round(aportado), round(saldo), round(saldo_hoy)


def proyectar_serie(ahorro_mensual, anios, tasa_anual, meses_sin_ahorrar, inflacion_anual=INFLACION_ANUAL):
    """Saldo en pesos de hoy al cierre de cada año (para la gráfica)."""
    tasa_mensual = tasa_anual / 100 / 12
    saldo = 0.0
    serie = [(0, 0.0)]
    for mes in range(anios * 12):
        saldo = saldo * (1 + tasa_mensual)
        if (mes % 12) < 12 - meses_sin_ahorrar:
            saldo = saldo + ahorro_mensual
        if (mes + 1) % 12 == 0:
            anio = (mes + 1) // 12
            serie.append((anio, saldo / ((1 + inflacion_anual / 100) ** anio)))
    return serie


def parametros_escenarios(ingresos: dict) -> list[tuple[str, float, int]]:
    """Desplazamiento de tasa y meses sin ahorrar de cada trayectoria."""
    meses = min(12, round(ingresos["variacion"] * 12))
    return [
        ("conservadora", -1.0, meses),
        ("base", 0.0, round(meses / 2)),
        ("optimista", 1.0, 0),
    ]


def calcular_escenarios(perfil, ingresos, riesgo, elegibilidad, ahorro=None) -> list[dict]:
    """Tres escenarios por cada instrumento que no quedó como 'no elegible'."""
    anios = riesgo["horizonte_anios"]
    if not ingresos or not anios or anios <= 0:
        return []
    ahorro = ingresos["ahorro_mensual"] if ahorro is None else ahorro
    estatus = {f["instrumento"]: f["estatus"] for f in elegibilidad}

    filas = []
    for t in TASAS:
        instrumento, tasa = t["instrumento"], t["tasa_anual"]
        if estatus.get(instrumento) == "no elegible":
            continue
        for nombre, delta, meses in parametros_escenarios(ingresos):
            aportado, saldo, saldo_hoy = proyectar(ahorro, anios, tasa + delta, meses)
            filas.append({"instrumento": instrumento, "escenario": nombre,
                          "tasa": tasa + delta, "meses_sin_ahorrar": meses,
                          "total_aportado": aportado, "saldo_final": saldo,
                          "saldo_en_pesos_de_hoy": saldo_hoy})
    return filas


def serie_instrumento(perfil, ingresos, riesgo, instrumento, ahorro) -> list[dict]:
    """Datos de la gráfica del simulador: saldo por año y por trayectoria."""
    anios = riesgo["horizonte_anios"]
    if not ingresos or not anios or anios <= 0:
        return []
    tasa = next(t["tasa_anual"] for t in TASAS if t["instrumento"] == instrumento)
    filas = []
    for nombre, delta, meses in parametros_escenarios(ingresos):
        for anio, valor in proyectar_serie(ahorro, anios, tasa + delta, meses):
            filas.append({"anio": anio, "edad": perfil["edad"] + anio,
                          "escenario": nombre, "saldo_hoy": round(valor)})
    return filas


def rango_instrumento(escenarios: list[dict], instrumento: str) -> dict | None:
    filas = {e["escenario"]: e for e in escenarios if e["instrumento"] == instrumento}
    if not filas:
        return None
    return {k: v["saldo_en_pesos_de_hoy"] for k, v in filas.items()} | {
        "tasa_base": filas["base"]["tasa"],
        "total_aportado_base": filas["base"]["total_aportado"],
        "meses": {k: v["meses_sin_ahorrar"] for k, v in filas.items()},
    }


def verificar_orden(escenarios: list[dict]) -> bool:
    """Guardrail de la tarea de escenarios: conservadora ≤ base ≤ optimista."""
    for instrumento in {e["instrumento"] for e in escenarios}:
        r = rango_instrumento(escenarios, instrumento)
        if not (r["conservadora"] <= r["base"] <= r["optimista"]):
            return False
    return True


# ---------------------------------------------------------------------------
# Calidad de datos, faltantes y pendientes
# ---------------------------------------------------------------------------
def faltantes_criticos(perfil: dict) -> list[str]:
    """Datos sin los cuales el Crew no debe arrancar (guardrail de la tarea de perfil)."""
    faltan = []
    edad = perfil.get("edad")
    if not edad:
        faltan.append("edad")
    if perfil.get("modo_ingresos") == "detallado":
        if len(semanas_capturadas(perfil)) < 4:
            faltan.append("ingresos")
    elif perfil.get("ingreso_normal") in (None, "") or perfil.get("ingreso_bajo") in (None, ""):
        faltan.append("ingresos")
    if perfil.get("gastos_fijos_mensuales") in (None, ""):
        faltan.append("gastos_fijos_mensuales")
    if perfil.get("dependientes") is None:
        faltan.append("dependientes")
    edad_retiro = perfil.get("edad_retiro")
    if not edad_retiro or (edad and edad_retiro <= edad):
        faltan.append("edad_retiro")
    return faltan


def calidad_datos(perfil: dict) -> dict[str, str]:
    """Etiqueta cada dato como declarado, estimado o falta."""
    def d(valor):
        return "falta" if valor in (None, "") else "declarado"

    hay_ingresos = calcular_ingresos(perfil) is not None
    return {
        "edad": d(perfil.get("edad")),
        "ocupacion": d(perfil.get("ocupacion")),
        "dependientes": d(perfil.get("dependientes")),
        "frecuencia": d(perfil.get("frecuencia")),
        "ingreso_mensual": "estimado" if hay_ingresos else "falta",
        "gastos_fijos_mensuales": d(perfil.get("gastos_fijos_mensuales")),
        "ahorro_posible": "estimado" if hay_ingresos else "falta",
        "fondo_emergencia_meses": d(perfil.get("fondo_emergencia_meses")),
        "edad_retiro": d(perfil.get("edad_retiro")),
        "tiene_cuenta_afore": d(perfil.get("tiene_cuenta_afore")),
        "presenta_declaracion_anual": d(perfil.get("presenta_declaracion_anual")),
        "tolerancia_riesgo": d(perfil.get("tolerancia_riesgo")),
    }


def datos_por_confirmar(perfil: dict, ingresos: dict | None) -> list[dict]:
    pendientes = []
    if perfil.get("tiene_cuenta_afore") is True:
        pendientes.append({"dato": "Cuánto llevas hoy en tu Afore",
                           "ayuda": "Viene en el estado de cuenta que te envía tu Afore."})
    elif perfil.get("tiene_cuenta_afore") is None:
        pendientes.append({"dato": "Si ya tienes una cuenta Afore",
                           "ayuda": "Puedes consultarlo en la app AforeMóvil o en el sitio de la CONSAR."})
    pendientes.append({"dato": "Si tus ingresos son netos (ya sin insumos)",
                       "ayuda": "¿Ya restaste lo que gastas en mercancía o materiales?"})
    if perfil.get("presenta_declaracion_anual") is not True:
        pendientes.append({"dato": "Si debes presentar declaración anual",
                           "ayuda": "Puedes consultarlo con el SAT. Cambia si aplica beneficio fiscal."})
    if (perfil.get("fondo_emergencia_meses") or 0) < 3:
        pendientes.append({"dato": "Cuánto tienes hoy en tu fondo de emergencia",
                           "ayuda": "Un colchón de varios meses te protege antes de ahorrar a largo plazo."})
    if perfil.get("tolerancia_riesgo") is None:
        pendientes.append({"dato": "Cómo te sientes si tu ahorro baja un poco",
                           "ayuda": "Mientras no lo confirmes, usamos el perfil más prudente."})
    pendientes.append({"dato": "Las tasas de hoy",
                       "ayuda": f"Usamos tasas de referencia guardadas el {FECHA_TASAS}."})
    return pendientes


def siguientes_pasos(perfil: dict, ingresos: dict | None) -> list[dict]:
    pasos = [{"titulo": "Registra tus ingresos y gastos unos meses",
              "detalle": "Así tus cifras serán más precisas."},
             {"titulo": "Reúne tus datos pendientes",
              "detalle": "Mira la lista de «Datos que conviene confirmar»."}]
    if ingresos and ingresos["ahorro_mensual"] == 0:
        pasos.insert(0, {"titulo": "Revisa tus gastos fijos",
                         "detalle": "Busca uno o dos gastos que puedas bajar para abrir espacio al ahorro."})
    if (perfil.get("fondo_emergencia_meses") or 0) < 3:
        pasos.append({"titulo": "Define tu fondo de emergencia",
                      "detalle": "Un colchón para imprevistos, antes de apartar para tu retiro."})
    pasos.append({"titulo": "Lleva tu plan a un asesor certificado",
                  "detalle": "Busca uno en la lista oficial de la CNBV (ver «Ayuda»)."})
    return pasos


# ---------------------------------------------------------------------------
# Todo junto
# ---------------------------------------------------------------------------
def analizar(perfil: dict, ahorro: float | None = None) -> dict:
    """Ejecuta las cuatro etapas deterministas y devuelve un solo diccionario."""
    ingresos = calcular_ingresos(perfil)
    riesgo = calcular_riesgo(perfil)
    elegibilidad = calcular_elegibilidad(perfil, riesgo)
    escenarios = calcular_escenarios(perfil, ingresos, riesgo, elegibilidad, ahorro)
    return {
        "perfil": dict(perfil),
        "ingresos": ingresos,
        "riesgo": riesgo,
        "elegibilidad": elegibilidad,
        "escenarios": escenarios,
        "orden_valido": verificar_orden(escenarios) if escenarios else True,
        "calidad": calidad_datos(perfil),
        "por_confirmar": datos_por_confirmar(perfil, ingresos),
        "pasos": siguientes_pasos(perfil, ingresos),
        "supuestos": {
            "inflacion_anual": INFLACION_ANUAL,
            "uma_anual": UMA_ANUAL,
            "fecha_tasas": FECHA_TASAS,
            "tasas": TASAS,
        },
    }
