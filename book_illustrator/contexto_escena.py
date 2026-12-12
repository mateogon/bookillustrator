"""Literal evidence and deterministic visual directions for a cut."""

import re

VERSION = "scene-context-v1"
CITATION_POLICY = "unique-literal-reanchor-v1"
KINDS = ("lugar", "tiempo", "luz", "clima", "identidad", "edad", "vestuario", "rasgo", "posicion",
         "gesto", "utileria", "encuadre")
MAX_FACTS = 8
SUBJECT_VERSION = "visible-subject-v1"
SUBJECT_RULES = """El ilustrador solo verá el núcleo, la descripción y los datos visibles, sin título ni citas. Resuelve primero a quién aluden los nombres y pronombres, incluido el narrador. Si hay seres vivos, indica en el núcleo qué clase de sujeto se ve (persona, animal y especie si consta) y quién realiza cada acción. Un nombre propio no basta.
Cuando importe para distinguirlos, vincula en scene_context un rasgo visible de cada participante con su función en ese instante. Usa identidad, edad, vestuario o gesto con citas literales. Separa a quien actúa de quien observa o recibe la acción. Si hay un recuerdo, usa la edad de ese momento. Distingue también una figura viva de una estatua o un dibujo.
Separa los hechos de las comparaciones. Puedes sugerir una impresión con la composición, sin convertir un símil en personas, atributos o sucesos reales. Si se menciona una cifra o inscripción sin revelar su contenido, encuádralo de modo que no se pueda leer.
Comprueba si el gesto se podría asignar a otra figura sin contradecir tu descripción. Si es así, precisa el encuadre o muestra solo al sujeto inequívoco. Si falta información, usa las reglas de contexto anterior. No inventes atributos distintivos."""
SUBJECT_AUDIT = (
    " Lee el prompt como lo recibirá el ilustrador, sin acceso al título, las citas ni la novela. "
    "Comprueba si se entiende qué tipo de ser u objeto es el protagonista, su edad cuando importa, "
    "quién realiza cada gesto y quién observa. Un nombre solo o dos figuras intercambiables pueden "
    "ocultar una omisión material si permiten dibujar otra especie o invertir los papeles. "
    "No exijas detalles que no afecten la interpretación del encuadre."
)


def subject_questions(questions):
    """Keep each profile's polarity and thresholds. Reuse the existing grouped call."""
    return [
        {**q, "instructions": q["instructions"] + SUBJECT_AUDIT}
        if q["name"] in {"omision_material", "prompt_representable"} else q
        for q in questions
    ]


RULES = """Centra el núcleo en la última acción o reacción visible del párrafo de corte. Si allí una persona suplica o se dirige a alguien, encuadra ese gesto o reacción y, cuando sea pertinente, a la persona a quien se dirige. Únicamente usa el contexto de atrás para precisar el motivo del corte. No sustituyas el motivo con una acción anterior más fácil de ilustrar ni la agregues como segunda acción. Si la escena culmina en un estado visible en lugar de un gesto, representa ese estado.
En `scene_context`, anota únicamente los datos que cambian cómo debe verse o encuadrarse este motivo. Usa frases cortas e independientes. Considera lugar, hora, luz, clima, identidad física, edad, vestuario, rasgos, posición, gesto y estado de objetos. Confirma que el contexto previo todavía corresponde al instante mostrado. Separa los datos del encuadre. Para un dato conocido pero fuera de campo, o un dato sin determinar que importe a la imagen, usa `encuadre` para indicar cómo dejarlo fuera de vista sin resolverlo. Incluye una cita literal de la condición que hace necesario ese encuadre. No conviertas conjeturas, recuerdos contados ni acciones posteriores en hechos visibles. No añadas nombres como dirección visual si puedes señalar al sujeto por su relación con el motivo. Si no hace falta precisar ni excluir ningún dato para que el núcleo funcione, devuelve una lista vacía. En una omisión deja esta lista vacía. Para cada entrada adjunta 1–3 citas literales disponibles hasta el corte.
Usa `context_needs_earlier: true` junto a una omisión y una cita diagnóstica únicamente cuando falta un dato material que puede estar descrito antes del texto disponible y que tampoco puedes dejar fuera de campo con una composición fiel. En los demás casos, usa `false`."""

QUESTIONS = [
    {"name": "fidelidad_contexto", "type": "predicate", "instructions": (
        "¿El pasaje hasta el corte sustenta cada dato material de la ficha en el mismo instante y lugar, "
        "incluidos los datos del contexto y los límites de encuadre? Comprueba lo que dice cada fragmento, "
        "si su sujeto y tiempo coinciden y si el pasaje ha mostrado una condición distinta desde la cita. "
        "Valora si una condición visual explícita y necesaria falta de la ficha. Una expresión estética "
        "o el ángulo de cámara no son afirmaciones sobre la novela."
    )},
    {"name": "prompt_representable", "type": "predicate", "instructions": (
        "¿El prompt de imagen exacto permite dibujar un solo instante fiel y sin ambigüedad material? "
        "Comprueba que conserve el significado visual de la ficha, evite resolver datos indeterminados "
        "y mantenga fuera de campo lo recordado por otros, oculto, futuro o imposible de observar. "
        "Si faltan precisiones indispensables para impedir que se invente un lugar, edad, identidad, "
        "vestuario, gesto u objeto determinante, o si las instrucciones de encuadre son incompatibles "
        "con mostrar el motivo, reduce la probabilidad. No penalices las decisiones gráficas libres "
        "que no cambian el significado narrativo."
    )},
]

CALIBRATED_QUESTIONS = [
    {"name": "contradiccion_material", "type": "predicate", "instructions": (
        "Una ilustración fiel puede elegir un detalle, usar fondo neutro y omitir elementos que quedan fuera de campo. "
        "El estilo, el color de la técnica y el ángulo son libres cuando conservan el sentido del pasaje. "
        "¿La ficha o su prompt contradicen un hecho narrativo concreto que importa para interpretar lo que veríamos? "
        "Piensa en cambiar la edad o la identidad de la figura mostrada, invertir un gesto, cambiar el lugar explícito "
        "o mostrar otra acción como si ocurriera en ese instante. Marca probable solo si puedes identificar el hecho "
        "concreto del pasaje y la instrucción incompatible. Un elemento que queda fuera del encuadre no es negado."
    )},
    {"name": "adicion_material", "type": "predicate", "instructions": (
        "Una composición fiel puede resolver decisiones gráficas como escala en la página, paleta, distribución, "
        "fondo neutro y foco. ¿La ficha o su prompt piden añadir un hecho narrativo material que el texto hasta el corte "
        "no establece, como otra figura, un objeto importante, otro gesto, una identidad o una revelación oculta? "
        "Marca probable solo si puedes señalar en la ficha o el prompt una adición concreta que afecte lo que el lector "
        "entendería. Una libertad gráfica inocua, una posibilidad que el prompt no pide ni exige, o la mera falta de "
        "una cita para un detalle gráfico no son una adición material."
    )},
    {"name": "omision_material", "type": "predicate", "instructions": (
        "Seleccionar una parte visible del motivo, recortar una figura, dejar un rasgo fuera de campo o usar un fondo "
        "sin especificar son decisiones válidas cuando la imagen conserva el sentido de lo que sí muestra. ¿La ficha "
        "o el prompt omiten un dato concreto del pasaje que resulta indispensable para interpretar fielmente la parte "
        "de la escena que muestran? Marca probable solo si puedes identificar el dato y por qué, dado el encuadre real, "
        "su ausencia invita a una lectura materialmente distinta. No exijas inventariar el ambiente, otros personajes "
        "u objetos opcionales. Si el encuadre evita presentar el dato ausente y el motivo sigue anclado, responde no."
    )},
]

AUDIT_PROFILES = {
    "strict": (QUESTIONS, lambda probability: probability >= 0.70),
    "calibrated": (CALIBRATED_QUESTIONS, lambda probability: probability <= 0.30),
}
DEFAULT_AUDIT = "calibrated"

COMMON_WORDS = set("algo ante aquella aquel aquí cada como con cuál cuando donde ella ellos entre esta estas este esto estos "
                   "había hasta hacia himself itself mismo mucha mucho nadie para pero poca poco porque pues quien sobre "
                   "some that thee their them then there these they those though whom while with without would your".split())


def literal_citation(citation, paragraphs, position, lower, upper, part, *, reanchor):
    item = citation if isinstance(citation, dict) else {}
    pid = item.get("id")
    original = item.get("reported_id", pid)
    quote = item.get("quote")
    quote = quote.strip() if isinstance(quote, str) else ""
    record = {"id": pid, "quote": quote, "part": part}
    row = position.get(original, -1) if isinstance(original, str) else -1
    if not quote or not lower <= row <= upper:
        return record, False
    if quote in paragraphs[row]["text"]:
        return record, pid == original
    if not reanchor:
        return record, False
    words = {word for word in re.findall(r"[^\W\d_]+", quote.casefold()) if len(word) >= 4} - COMMON_WORDS
    if len(words) < 4:
        return record, False
    matches = [paragraph["id"] for paragraph in paragraphs[lower:upper + 1] if quote in paragraph["text"]]
    if len(matches) != 1 or ("reported_id" in item and pid != matches[0]):
        return record, False
    return {**record, "id": matches[0], "reported_id": original}, True


def validate(items, paragraphs, position, lower, upper, *, reanchor=True):
    if not isinstance(items, list) or len(items) > MAX_FACTS:
        return [], [{"reason": "lista_de_contexto_invalida"}]
    facts, errors = [], []
    for number, item in enumerate(items, 1):
        part = f"scene_context_{number}"
        if not isinstance(item, dict):
            errors.append({"part": part, "reason": "dato_invalido"})
            continue
        kind, detail, citations = item.get("kind"), item.get("text"), item.get("evidence")
        if (kind not in KINDS or not isinstance(detail, str) or not detail.strip() or
                not isinstance(citations, list) or not 1 <= len(citations) <= 3):
            errors.append({"part": part, "reason": "dato_sin_tipo_texto_o_cita"})
            continue
        evidence, invalid = [], []
        for citation in citations:
            record, valid = literal_citation(citation, paragraphs, position, lower, upper, part, reanchor=reanchor)
            if valid:
                evidence.append(record)
            else:
                invalid.append(record)
        if invalid:
            errors.extend({**record, "reason": "cita_fuera_del_corte_o_no_literal"} for record in invalid)
        else:
            facts.append({"kind": kind, "text": detail.strip(), "evidence": evidence})
    return facts, errors


def scene_prompt(pick):
    facts, framing = [], []
    for fact in pick["scene_context"]:
        target = framing if fact["kind"] == "encuadre" else facts
        target.append(fact["text"].rstrip(".") + ".")
    lines = [f"Motivo principal: {pick['core']['text']}"]
    if pick["brief"] != pick["core"]["text"]:
        lines.append(f"Escena: {pick['brief']}")
    if facts:
        lines.append(f"Datos visibles: {' '.join(facts)}")
    if framing:
        lines.append(f"Encuadre: {' '.join(framing)}")
    return "\n".join(lines)
