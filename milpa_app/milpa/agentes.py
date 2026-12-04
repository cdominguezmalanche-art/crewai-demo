"""
Modo opcional "Agentes CrewAI".

Reproduce el Crew del notebook MILPA_Agentes.ipynb (Fase 3): cuatro agentes,
cuatro tareas, Process.sequential. La diferencia es que las herramientas leen
el perfil que capturó la app en lugar del archivo formulario_usuario.json.

Para usarlo hay que instalar requirements-agentes.txt y configurar el modelo en
el archivo .env (ver README). Si CrewAI no está instalado, la app funciona
igual en modo "Cálculo local".
"""
from __future__ import annotations

import importlib.util
import json
import os
from pathlib import Path

from . import calculos as calc
from .sintesis import SECCIONES, revisar_secciones

CARPETA_SALIDAS = Path(__file__).resolve().parent.parent / "salidas"

# El perfil confirmado por el usuario; las herramientas lo leen de aquí.
_CONTEXTO: dict = {}


def disponible() -> tuple[bool, str]:
    """Indica si se puede usar el modo CrewAI y, si no, por qué."""
    if importlib.util.find_spec("crewai") is None:
        return False, "CrewAI no está instalado (pip install -r requirements-agentes.txt)."
    try:
        from dotenv import load_dotenv
        load_dotenv(Path(__file__).resolve().parent.parent / ".env")
    except ImportError:
        pass
    modelo = os.getenv("MILPA_MODELO", "anthropic/claude-haiku-5-5")
    if modelo.startswith("anthropic/") and not os.getenv("ANTHROPIC_API_KEY"):
        return False, "Falta ANTHROPIC_API_KEY en el archivo .env."
    return True, f"Modelo: {modelo}"


def _crear_llm():
    from crewai import LLM
    modelo = os.getenv("MILPA_MODELO", "anthropic/claude-haiku-5-5")
    if modelo.startswith("ollama/"):
        return LLM(model=modelo, base_url=os.getenv("OLLAMA_URL", "http://localhost:11434"))
    return LLM(model=modelo, api_key=os.getenv("ANTHROPIC_API_KEY"))


def _texto(datos) -> str:
    """Convierte dicts o listas a texto legible para el agente."""
    if isinstance(datos, list):
        return "\n".join(json.dumps(d, ensure_ascii=False) for d in datos)
    return json.dumps(datos, ensure_ascii=False, indent=2)


def ejecutar_crew(perfil: dict, al_terminar_tarea=None) -> dict:
    """
    Corre el Crew completo. `al_terminar_tarea(indice, salida)` se llama al
    cerrar cada tarea para que la pantalla «MILPA está trabajando» se actualice.
    """
    from crewai import Agent, Crew, Process, Task
    from crewai.tools import tool

    _CONTEXTO.clear()
    _CONTEXTO.update(perfil)
    CARPETA_SALIDAS.mkdir(exist_ok=True)
    llm = _crear_llm()

    # Herramientas (mismos nombres del notebook) --------------------------------
    @tool
    def leer_formulario() -> str:
        """Devuelve los datos que el usuario escribió en el formulario."""
        return _texto({k: v for k, v in _CONTEXTO.items() if k != "gastos_confirmados_valor"})

    @tool
    def obtener_ingresos() -> str:
        """Devuelve los ingresos mensuales del usuario y cuánto puede ahorrar al mes."""
        return _texto(calc.calcular_ingresos(_CONTEXTO))

    @tool
    def obtener_riesgo() -> str:
        """Devuelve el perfil de riesgo del usuario y los años que le faltan para el retiro."""
        return _texto(calc.calcular_riesgo(_CONTEXTO))

    @tool
    def obtener_elegibilidad() -> str:
        """Devuelve qué instrumentos de ahorro puede usar el usuario, con su motivo y advertencias."""
        return _texto(calc.calcular_elegibilidad(_CONTEXTO))

    @tool
    def obtener_uma() -> str:
        """Devuelve el valor anual de la UMA 2026 publicado por el INEGI."""
        return f"UMA anual 2026: {calc.UMA_ANUAL} pesos (INEGI)"

    @tool
    def obtener_tasas() -> str:
        """Devuelve las tasas de cada instrumento y la inflación usada en las proyecciones."""
        return (_texto(calc.TASAS) + f"\nInflación anual: {calc.INFLACION_ANUAL}%"
                f"\nTasas de referencia guardadas el {calc.FECHA_TASAS}")

    @tool
    def obtener_escenarios() -> str:
        """Devuelve los escenarios de ahorro hasta el retiro, en pesos de hoy."""
        a = calc.analizar(_CONTEXTO)
        return _texto(a["escenarios"])

    # Agentes ------------------------------------------------------------------
    perfilador = Agent(
        role="Analista de Perfil Financiero del Trabajador Informal",
        goal="Construir el perfil financiero del usuario e indicar qué datos faltan o son estimados.",
        backstory=(
            "Fuiste asesor de educación financiera en programas comunitarios de Puebla. "
            "Sabes que los trabajadores informales cobran por día o por semana, así que nunca "
            "supones un dato que el usuario no dio. No recomiendas productos ni opinas sobre inversiones."
        ),
        tools=[leer_formulario, obtener_ingresos, obtener_riesgo],
        allow_delegation=False, verbose=True, llm=llm,
    )
    auditor_normativo = Agent(
        role="Auditor Normativo de Ahorro para el Retiro y Fiscalidad",
        goal="Definir qué instrumentos de ahorro puede usar el usuario y qué advertencias se le deben comunicar.",
        backstory=(
            "Eres especialista en normatividad financiera y conoces la LISR y la LSAR. "
            "No citas límites ni requisitos de memoria: usas solo lo que te dan tus herramientas. "
            "Si necesitas aclarar un dato, se lo preguntas al analista de perfil y no a otro agente."
        ),
        tools=[obtener_elegibilidad, obtener_uma],
        allow_delegation=True, verbose=True, llm=llm,
    )
    analista_escenarios = Agent(
        role="Analista Actuarial de Escenarios de Ahorro para el Retiro",
        goal="Comparar escenarios de ahorro para los instrumentos autorizados, con supuestos claros.",
        backstory=(
            "Eres actuario y trabajas con planes de retiro de personas con ingresos variables. "
            "No haces cálculos de memoria: todas las cifras salen de tus herramientas. "
            "Si tienes una duda sobre una regla, se la preguntas al auditor normativo."
        ),
        tools=[obtener_tasas, obtener_escenarios],
        allow_delegation=True, verbose=True, llm=llm,
    )
    sintetizador = Agent(
        role="Sintetizador Educativo Financiero",
        goal="Explicar los resultados al usuario en lenguaje sencillo y sin recomendar un producto.",
        backstory=(
            "Eres educador financiero para público general. Explicas conceptos complicados de forma "
            "simple y nunca presentas una opción como la mejor."
        ),
        allow_delegation=False, verbose=True, llm=llm,
    )

    # Tareas -------------------------------------------------------------------
    tarea_perfil = Task(
        name="Perfil",
        description=(
            "Construye el perfil financiero del usuario. Usa 'leer_formulario' para ver sus datos, "
            "'obtener_ingresos' para saber cuánto gana al mes y cuánto puede ahorrar, y 'obtener_riesgo' "
            "para su perfil de riesgo. Indica qué datos son declarados y cuáles son estimados. "
            "No recomiendes instrumentos ni hagas proyecciones."
        ),
        expected_output=(
            "Un JSON con la edad, la ocupación, el ingreso mensual, los gastos fijos, los dependientes, "
            "los años que faltan para el retiro, el ahorro mensual posible, el perfil de riesgo y la "
            "lista de datos estimados."
        ),
        agent=perfilador,
    )
    tarea_dictamen = Task(
        name="Dictamen",
        description=(
            "Define qué instrumentos de ahorro se le pueden presentar al usuario: aportaciones voluntarias "
            "a la Afore, PPR, CETES y fondos de inversión. Usa 'obtener_elegibilidad' para el estatus y las "
            "advertencias de cada uno, y 'obtener_uma' para los topes en pesos. "
            "No calcules rendimientos ni ordenes los instrumentos por conveniencia."
        ),
        expected_output="Un JSON con cada instrumento, su estatus, el motivo, el beneficio fiscal y las advertencias.",
        agent=auditor_normativo,
        context=[tarea_perfil],
    )
    tarea_escenarios = Task(
        name="Escenarios",
        description=(
            "Compara escenarios de ahorro solo para los instrumentos que el dictamen marcó como elegibles. "
            "Usa 'obtener_tasas' para las tasas y la inflación, y 'obtener_escenarios' para las proyecciones. "
            "Copia las cifras tal como te las da la herramienta y anota los supuestos. "
            "Compara por rendimiento, liquidez y riesgo, sin recomendar ninguno."
        ),
        expected_output=(
            "Una tabla con el instrumento, el escenario, el total aportado, el saldo final y el saldo "
            "en pesos de hoy, más la lista de supuestos."
        ),
        agent=analista_escenarios,
        context=[tarea_perfil, tarea_dictamen],
    )
    titulos = ", ".join(f"'{s}'" for s in SECCIONES)
    tarea_sintesis = Task(
        name="Sintesis",
        description=(
            "Escribe la respuesta final para el usuario, hablándole de tú, con frases cortas y cantidades "
            "en pesos de hoy. Usa solo la información del perfil, el dictamen y los escenarios. "
            f"Organiza el texto en seis secciones con estos títulos (como encabezados ##): {titulos}. "
            "En el aviso menciona que MILPA da orientación educativa y no sustituye a un asesor "
            "financiero certificado. No presentes ninguna opción como la mejor."
        ),
        expected_output="Un reporte en Markdown de máximo 600 palabras con las seis secciones.",
        agent=sintetizador,
        context=[tarea_perfil, tarea_dictamen, tarea_escenarios],
        guardrail=revisar_secciones,
        guardrail_max_retries=2,
        output_file=str(CARPETA_SALIDAS / "respuesta_final.md"),
    )

    contador = {"i": 0}

    def _callback(salida):
        if al_terminar_tarea:
            al_terminar_tarea(contador["i"], salida)
        contador["i"] += 1

    crew = Crew(
        name="Equipo_MILPA",
        agents=[perfilador, auditor_normativo, analista_escenarios, sintetizador],
        tasks=[tarea_perfil, tarea_dictamen, tarea_escenarios, tarea_sintesis],
        process=Process.sequential,
        verbose=True,
        task_callback=_callback,
        output_log_file=str(CARPETA_SALIDAS / "log_crew.txt"),
    )
    resultado = crew.kickoff()
    return {
        "reporte": resultado.raw,
        "tareas": [{"nombre": t.name, "texto": t.raw} for t in resultado.tasks_output],
    }
