"""Teoria fundamentada, paso 2: codificacion axial de los codigos abiertos.

Agrupa los codigos abiertos (salida de tf_abierta.py) en subcategorias y estas
en categorias axiales. La asignacion es una decision del analista: las reglas
de abajo son la forma en que quedo escrita, se aplican en orden (gana la
primera que coincide) y las excepciones estan en
qualcoder/teoria_fundamentada/asignacion_manual.tsv (codigo <TAB> subcategoria).

Vale solo para esta revision: los patrones salen de leer estos codigos.

Escribe en qualcoder/teoria_fundamentada/:
  asignacion_axial.tsv   codigo -> subcategoria -> categoria, con sus conteos
  estructura_axial.tsv   categorias y subcategorias con definicion y arraigo
  coocurrencia.tsv       documentos en que coinciden dos subcategorias
  sin_asignar.txt        codigos que ninguna regla recogio
"""
import csv
import json
import re
import sys
from collections import Counter, defaultdict
from itertools import combinations
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
TF = RAIZ / "qualcoder" / "teoria_fundamentada"

CATEGORIAS = {
    "A": ("Objeto de la medicion", "Que se dice que se mide: la competencia, creencia o disposicion nombrada en el resumen."),
    "B": ("Soporte de la medicion", "Con que tipo de instrumento se capta el objeto."),
    "C": ("Construccion del instrumento", "Que se hace para tener el instrumento: crearlo, adaptarlo, fundamentarlo, someterlo a expertos, pilotarlo o tomarlo ya validado."),
    "D": ("Evidencia de medicion", "Que propiedades de medida se informan y con que nombre."),
    "E": ("Uso analitico de las puntuaciones", "Que se hace con los datos una vez obtenidos."),
    "F": ("Resultado declarado", "Que se afirma al final: mejora, percepcion favorable, o variacion y limites."),
    "G": ("Contexto de la medicion", "Donde, con quien y en que marco pedagogico o normativo ocurre la medicion."),
}

SUBCATEGORIAS = {
    "A1": ("Creencia en la propia capacidad", "Autoeficacia, confianza y competencia percibida."),
    "A2": ("Pensamiento de orden superior", "Pensamiento critico, resolucion de problemas, creatividad, pensamiento sistemico o computacional, metacognicion, toma de decisiones."),
    "A3": ("Competencias sociales y comunicativas", "Comunicacion, trabajo en equipo, colaboracion, liderazgo, interculturalidad, empatia."),
    "A4": ("Autogestion y aprendizaje autonomo", "Autorregulacion, autonomia, adaptabilidad, gestion del tiempo, reflexion, aprendizaje permanente."),
    "A5": ("Etica, sostenibilidad y compromiso social", "Etica, responsabilidad social, sostenibilidad, civismo."),
    "A6": ("Competencias para el mercado", "Empleabilidad, emprendimiento, innovacion, competencias profesionales y laborales."),
    "A7": ("Competencias tecnicas y disciplinares", "Programacion, diseno, modelado, comprension conceptual, matematica, habilidades practicas de una especialidad."),
    "A8": ("Competencias digitales y de inteligencia artificial", "Alfabetizacion digital, de datos y en IA generativa."),
    "A9": ("Disposiciones afectivas y motivacionales", "Motivacion, implicacion, identidad, resiliencia, ansiedad, actitudes, intereses."),
    "A10": ("Competencia sin especificar", "Rotulos genericos: competencia, habilidad, habilidades blandas o tecnicas, sin decir cual."),
    "B1": ("Autoinforme", "Cuestionario, encuesta, escala, Likert, inventario."),
    "B2": ("Prueba objetiva o de desempeno", "Test, inventario conceptual, opcion multiple, tarea, juicio situacional, prueba estandarizada."),
    "B3": ("Rubrica y juicio de evaluadores", "Rubricas, puntuacion por jueces, evaluacion entre pares, observacion."),
    "B4": ("Instrumento identificado por su nombre", "Siglas o nombres propios de instrumentos, o instrumentos nombrados por su constructo."),
    "B5": ("Fuente cualitativa o abierta", "Entrevistas, grupos focales, preguntas abiertas, reflexiones."),
    "B6": ("Calificaciones y registros", "Notas, examenes del curso, entregables, registros de sistema, tiempos."),
    "B7": ("Instrumento sin especificar", "Rotulos genericos: instrumento, herramienta de evaluacion."),
    "C1": ("Creacion del instrumento", "Desarrollo de un instrumento nuevo y de sus items."),
    "C2": ("Adaptacion y traduccion", "Modificar, abreviar, traducir o adaptar culturalmente un instrumento."),
    "C3": ("Fundamentacion en teoria o marco", "Teorias, modelos y marcos con nombre que sostienen el instrumento."),
    "C4": ("Juicio de expertos y contenido", "Validez de contenido y aparente, revision por expertos, indices de contenido."),
    "C5": ("Pilotaje y refinamiento", "Estudios piloto, iteraciones, depuracion de items."),
    "C6": ("Instrumento tomado como ya validado", "El instrumento se presenta como 'validado' de antemano."),
    "D1": ("Consistencia interna", "Alfa de Cronbach, omega, consistencia interna o un coeficiente o indice de fiabilidad."),
    "D2": ("Estabilidad y acuerdo", "Test-retest, acuerdo entre evaluadores, kappa, correlacion intraclase."),
    "D3": ("Estructura interna", "Analisis factorial exploratorio y confirmatorio, ajuste del modelo, dimensionalidad."),
    "D4": ("Validez y fiabilidad en general", "Validez, validacion, fiabilidad o propiedades psicometricas nombradas sin precisar el tipo de evidencia."),
    "D5": ("Relacion con otras variables", "Validez convergente, discriminante, de criterio, predictiva o concurrente."),
    "D6": ("Analisis de items", "Dificultad, discriminacion, Rasch, teoria de respuesta al item."),
    "D7": ("Invarianza y equidad", "Invarianza de medida, analisis multigrupo, equidad."),
    "D8": ("Procesos de respuesta", "Pensamiento en voz alta, validez cognitiva."),
    "D9": ("Practicidad y usabilidad", "Usabilidad, viabilidad, practicidad del instrumento."),
    "D10": ("Validacion en sentido laxo", "El termino 'validar' se aplica a un curso, un modelo, una hipotesis o a la opinion de los estudiantes, no a una propiedad de medida."),
    "E1": ("Comparacion de grupos e inferencia", "Pruebas de diferencia, significacion, tamano del efecto."),
    "E2": ("Diseno de intervencion", "Antes y despues, cuasiexperimento, grupo de control, ganancia."),
    "E3": ("Modelos explicativos", "Regresion, ecuaciones estructurales, mediacion, correlacion entre constructos."),
    "E4": ("Descripcion de niveles", "Estadistica descriptiva, medias, porcentajes, niveles."),
    "E5": ("Analisis cualitativo y mixto", "Analisis tematico o de contenido, metodos mixtos, triangulacion."),
    "E6": ("Analitica computacional", "Aprendizaje automatico, procesamiento de lenguaje, analitica de aprendizaje."),
    "E7": ("Analisis sin especificar", "Rotulos genericos: analisis estadistico, analisis cuantitativo."),
    "F1": ("Mejora atribuida a una intervencion", "Eficacia, mejora, ganancia de aprendizaje, efecto positivo."),
    "F2": ("Percepcion y satisfaccion", "Percepcion del estudiante, satisfaccion, retroalimentacion."),
    "F3": ("Variacion y limites", "Variacion de las propiedades, resultados nulos, limitaciones reconocidas."),
    "G1": ("Pais o region", "Lugar donde se hizo el estudio."),
    "G2": ("Institucion", "Universidades y tipos de institucion."),
    "G3": ("Disciplina o asignatura", "Rama de la ingenieria o curso en que se mide."),
    "G4": ("Poblacion", "Quienes responden y sus caracteristicas."),
    "G5": ("Entorno pedagogico", "Metodologia, recurso o tecnologia didactica que rodea la medicion."),
    "G6": ("Marco curricular y de acreditacion", "Resultados de aprendizaje, estandares y organismos acreditadores."),
}

PAISES = (
    r"united state|^usa?$|indonesia|malaysia|mexico|china$|^china|india$|south india|thailand|portugal|chile|colombia|spain|ecuador|"
    r"hong kong|iran|oman|peru$|ghana|^romania$|russia|vietnam|africa|australia|bali|bandung|bangladesh|bogot|brazil|canada|caribbean|"
    r"denmark|europe|finland|france|germany|greece|guangzhou|ho chi minh|ireland|italy|japan|kenya|korea|morocco|moscow|norway|poland|"
    r"punjab|saudi arabia|south sulawesi|taiwan|netherland|turkey|türkiye|ukraine|wuhan|yogyakarta|semarang|são paulo|^texa$|"
    r"latin america|midwestern|northeast|nyanza|nakhon sawan|pereira|valledupar|geographical|administrative region|9 country|"
    r"developing country|various nationality|international participation|peruvian|portuguese context|southeastern united"
)

# (subcategoria, patron). Se aplican en orden; gana la primera coincidencia.
REGLAS = [
    # --- limites y variacion (antes que contexto e instrumento, porque comparten palabras)
    ("F3", r"limitation|single-site|single-institution|limited diversity|unpaired sample|lack of|low consistency|institutional constraint|"
           r"no significant difference|negative impact|variation$|variability|instability|deficiency|identical result|future research|"
           r"item-dependent|different construct|reliability variation|measurement variation|score variation|guessing|learning barrier"),
    # --- contexto
    ("G1", PAISES),
    ("G2", r"universit|universidad|universitas|college|\binstitution|tec de monterrey|tecnol[oó]gico de|tu berlin|^unne$|^mtun$|vocational school|"
           r"research 1|research-intensive|multi-institutional|^higher education$|^public |^private |^regional |^rural |^state "),
    ("G6", r"\babet\b|cdio|learning outcome|educational objective|program learning|^plo |course outcome|quality assurance|criterion-referenced|"
           r"curricul|labor market alignment|industry matching|leed"),
    # --- evidencia de medicion (antes que instrumento)
    ("D7", r"invarian|multigroup|^equity$"),
    ("D8", r"think-aloud|cognitive validity|response processe"),
    ("D6", r"item analysis|item discrimination|item calibration|item distinct|misfit|rasch|^irt$|item response theory|^ctt$|"
           r"discrimination score|difficulty (score|comparison)|^difficulty$"),
    ("D2", r"test-retest|inter-?rater|interrater|intra-rater|inter-reliability|\bkappa|κ|agreement$|^agreement|temporal stability|"
           r"stability (coefficient|test)|reproducibility|dependability|multiple reader|average deviation"),
    ("D5", r"convergent|discriminant|criterion validity|^criterion$|predictive validity|predictive utility|concurrent validity|structural validity$^"),
    ("D3", r"factor analys|\befa\b|\bcfa\b|factor structure|principal component|model fit|^fit|\bkmo\b|bartlett|sample adequacy|communalit|"
           r"explained variance|dimensionalit|unidimensional|multidimensional$|^factor$|sub-factor|four-factor|latent construct|"
           r"manifest variable|structural validity|confirmatory analysis|exploratory analysis|^exploratory$|^confirmatory|"
           r"one-dimensionality|scale factor|reliable factor|validated factor|pls-cca"),
    # Solo cuenta como consistencia interna el rotulo que precisa el coeficiente o la propiedad. Nombrar la
    # fiabilidad sin mas ("reliability", "reliability analysis") es un rotulo generico y va con la validez en general.
    ("D1", r"cronbach|alpha|omega|mcdonald|internal consistency|internal reliability|reliability (coefficient|index)|indicator reliability"),
    ("D4", r"reliab|^consistency$"),
    ("C4", r"content valid|face validity|expert|^cvi$|\bcvc\b|^ioc$|validation sheet|jury evaluation"),
    ("C6", r"^validated"),
    ("D9", r"usab|practicalit|feasib|^sus$|viab|suitab|^utility$|user (experience|satisfaction)|time efficiency"),
    ("D4", r"valid|psychometric|measurement(-| )propert|measurement evidence|empirical evidence|statistical evidence|^evidence$|credibility|accuracy$"),
    # --- construccion
    ("C2", r"adapt(?!ab|ive)|translat|modified|modification|romanian version|spanish validation|cultural adaptation"),
    ("C5", r"pilot|refinement|\biterat|survey iteration|successive analys|three phase|two-stage|structured step"),
    ("C3", r"theor|framework|\bmodel of\b|bloom|^tpb$|taxonomy|arcs|music model$|pathways model|technology acceptance|hinkin's|"
           r"competency model|dual-layer model|hypothetical model|structured motivation model|eml principle|litman"),
    ("C1", r"instrument (creation|development)|scale development|tool development|new scale|item$|item pool|^development$|"
           r"content development|objective formulation|^construct$|^indicator$|composite indicator|^dimension$|subscale|subcomponent|"
           r"subcompetency|evaluation dimension|analysis dimension|22-item|multi-item|^criterion|performance criteria"),
    # --- uso analitico
    ("E6", r"machine learning|neural network|\bnlp\b|random forest|clustering|classification|learning analytics|process analytics|"
           r"sentiment analysis|predictive (analytics|accuracy)|\bllm\b|ai (evaluation|feedback|validation)|ai-assessment|nrmse|"
           r"cart method|syntax tree|system logs|manual annotation|inference speed|memory usage"),
    ("E2", r"pre-?/?-?(and-?)? ?post|pretest|pre-test|post-?test|pre-?survey|post-?survey|presurvey|postsurvey|quasi-experimental|"
           r"control group|experimental (group|design)|pilot group|^gain$|n-gain|learning gain|contrast gain|longitudinal|"
           r"repeated-?measure|cluster-randomized|baseline|pre-evaluation|post-evaluation|post-activity|cohort|^trial$|retrospective survey"),
    ("E3", r"\bsem\b|structural equation|pls|regression|mediation|path analysis|(in)?direct (effect|relationship)|predictor|"
           r"predictive rel|correlation|^association$|^relationship$|positive relationship|process macro|^amos$|smartpl|"
           r"spearman|pearson|statistical link|influence analysis|interaction effect|hierarchical"),
    ("F1", r"significant (development|gain|improvement|increase)|statistically significant gain"),
    ("E1", r"t-test|anova|ancova|\bmanova\b|comparison|comparative|significan|effect size|cohen's d|kruskal|wilcoxon|chi-square|"
           r"non-parametric|group difference|score difference|hypothesis|inferential|f-test|analyses of variance|^variance$|"
           r"post-hoc|normality|normal distribution|kolmogorov|bootstrap|gender (analysis|difference)|subgroup analysis|"
           r"disciplinary (analysis|difference)|cross-comparison|cross-table|cross-sectional|comparability|industry comparison"),
    ("E5", r"qualitative|\bthematic|content analysis|mixed.?method|triangulation|discourse analysis|deductive categor|coding scheme|"
           r"^coding$|document review|case study|design-based research|rhetorical pattern|textual structure"),
    ("E4", r"descriptive|^mean|average score|standard deviation|percentage|^frequency$|(competenc[ey]|skill|proficiency|achievement|"
           r"performance|perception|measurement|cognitive|trust|stress) level|score range|^score$|needs analysis|gap analysis|"
           r"latent profile|^index$|^norm$|^pattern$"),
    ("E7", r"statistic|^analysis$|quantitative|data (analysis|collection|gathering|sets|submission|usage)|measurement analysis|"
           r"analysis method|methodolog|^spss$|result analysis|study design|survey (data|method|response)|primary data|"
           r"psychometric analysis|^processe?$|sample size|systematic approach|multivariate data|successive"),
    # --- resultado declarado
    ("F2", r"perception|satisfaction|feedback|positive perception|appreciation|^expectation$|^experience$|subjective experience|"
           r"student (response|reflection|validation)|^reflection$|^insight$|qualitative insight|difficulty perception"),
    ("F1", r"effective|improve|increase|^gain|positive (effect|gain|influence|trend)|growth$|progress|enhanced|^efficacy$|"
           r"significant development|competence gain|performance gain|^impact|training effectiveness|anxiety reduction|"
           r"^learning effect$|^retention$|measurable"),
    # --- soporte: instrumentos
    ("B3", r"rubric|scoring|peer (assessment|evaluation|review)|incognito|observation|checklist|hand scoring|faculty (evaluation|observation)|"
           r"teacher evaluation|teaching assistant|grading|work checklist|performance evaluation"),
    ("B5", r"interview|focus group|open-?ended|open item|constructed-?response|diagnostic essay|reflective article|exam wrapper|"
           r"socratic|can-do statement|qualitative question"),
    ("B6", r"exam|grade|\bgpa\b|course project score|project score|task (completion|quality)|^completion$|failure rate|time tracking|"
           r"study time|debugging|publication (record|acceptance)|achievement level|quizze|worksheet|response quality"),
    ("B2", r"concept inventory|\btest\b|multiple-choice|performance (task|test|assessment|measure|metrics)|\bsjt\b|objective (test|measure)|"
           r"knowledge assessment|authentic assessment|^task$|problem-solving task|statistical task|transfer problem|"
           r"standardized|watson-glaser|computational assessment|scenario-based|clinical question|competency test|assessment test"),
    ("B4", r"^(mslq|mlsq|em-psi|t-gase|cpse|laese|weq|iese|peep|comm-flow|e-ese|e-tml|ese|ese-abet|ese-sf|ccsce|cpe|covia|cts-sr-23|"
           r"dms|dts|e-cq|erbq|epra|f-komp|funskill|genaicomp|gspq|gspq-cl|gsr|icca|ipmq|mai|mdi-ee|mpq|pcq|pepa|pprs|pro-sdl|rimm|"
           r"salg|seda|sel|ssi|tcsa|teique-sf|tmms-24|uwes|wocs|casem|competea|artid|aa|cat|cba|ncc|p-ct|ise\.5|m-guds-|tlo tool|"
           r"cd survey|eml survey|pbl-test|dts|lsp activity|uta training|modelo dxrs gitova|mamaril et al|berkeley innovation index|"
           r"system usability scale|lotus blossom)( .*)?$"),
    ("B4", r"\w+ \S+.* (scale|questionnaire|inventory|index|instrument)$"),
    ("B1", r"questionnaire|survey|scale|likert|inventory|self-report|agreement scale|sociodemographic|demographic question"),
    ("B7", r"instrument|assessment (tool|method|technique|type|framework)|measurement (tool|scale)|evaluation (tool|method|model|instrument)|"
           r"^tool$|^assessment$|^evaluation$|diagnostic tool|competenc[ey] (assessment|measurement|evaluation)|competence (assessment|measurement)|"
           r"skill measurement|structured evaluation|multidimensional evaluation"),
    # --- contexto pedagogico, poblacion, disciplina
    ("G5", r"project-based|problem-based|challenge-based|\bcbl\b|\bpbl\b|ic-pbl|dbl approach|learning (model|medi|management|environment|approach)|"
           r"\bvr\b|augmented reality|gamif|simulation|remote laboratory|hands-on|internship|capstone|video|e-module|e-learning|"
           r"teaching|pedagogical (approach|measure|effectiveness)|interactive learning|collaborative learning|personalized learning|"
           r"inductive learning|deep learning|ai tutor|adaptive feedback|notebook|matlab|mathematica|platrob|iot|kit|model kits|physical model|"
           r"scaled structure|experimental lab|computer lab|laboratory practice|hardware-in-the-loop|role-playing|puzzle|scrum framework|"
           r"study abroad|training programme|class exercise|exercise$|educational (content|platform|instrument)|online$|technology-supported|"
           r"instructional|delivery technique|course (experience|validation)|hdstem|bim|activity$|study methodology|tool use|"
           r"ai-supported|automated e-learning|genai$|generative ai$|^ai$|text-based generator|vr-based|prototype (assessment|measurement)|"
           r"experiential tool|checkpoint|feedback session|rehearsal|dissemination"),
    ("G4", r"engineering student|^student |cohort|gender$|\bstudent$|engineer$|characteristics$|prior experience|nationalit|low-income|"
           r"fields of study|diverse discipline|^it student|it/ite|national sample|background"),
    ("G3", r"^engineering$|engineering education|(electrical|civil|biomedical|industrial|general|safety|technical|sustainable) engineering$|"
           r"mechanics$|^statics$|^physics|calculus$|linear algebra|^mathematics$|electronics$|microelectronics|geomatics|topography|"
           r"occupational health|vocational (education|college)|automotive|polymer|robotics|control system|digital system|dynamic system|"
           r"software (development|engineer)|requirements engineering|building|construction$|manufacturing|machining|esp$|english|french|"
           r"^technology$|embedded system|iot system|electromagnetic|magnetism|relativity|vibration|frequency modulation|analog communication|"
           r"process dynamics|medical device|complex system|design education|interprofessional"),
    # --- objeto de la medicion
    ("A1", r"self-efficacy|efficacy$|confidence|self-perce|perceived (competence|improvement|challenge)|self-assessment|self-reported|belief$|"
           r"self-perceived"),
    ("A8", r"\bai\b|genai|generative|digital|data literacy|information literacy|media literacy|prompt|misinformation|ict knowledge|"
           r"online learning readiness|informational skill|technical literacy|content (creation|evaluation|accuracy)|responsible use|"
           r"regulated use|reflective use|data safeguarding"),
    ("A6", r"employab|entrepreneur|innovat|professional|\bwork(place)? |readiness|value creat|creating value|opportunity recognition|"
           r"startup|business|career|vocational (competency|skill)|industrial adaptability|implementing|pitch|triple impact|frugality|"
           r"\blabor|technical-business|^preparedness$|stakeholder engagement|idea networking|^networking$"),
    ("A5", r"ethic|sustainab|social (responsibility|justice|impact|awareness|entrepreneurship)|civic|environmental|pro-?ecological|"
           r"pro-environmental|humanitarian|altruism|critical consciousness|global (awareness|perspective)|national identity"),
    ("A3", r"communicat|teamwork|team |collaborat|leadership|interpersonal|intercultural|cross-?cultural|cultural|empath|social (skill|competency|"
           r"integration|support)|negotiation|conflict|cooperation|\boral|writ|\bpresentation|listening|argument|foreign language|conversation|"
           r"interaction|assertiveness|group interaction|co-regulation|scholarly|report|proposal|rhetoric|stylistic|language element|"
           r"non-verbal|relatedness|connection$|trust$"),
    ("A4", r"self-regulat|autonom|self-manag|adaptab|time management|self-reflection|reflective|self-learning|lifelong|self-direct|"
           r"self-leadership|self-awareness|self-control|personal (control|skill|quality|project)|planning|organi[sz]ation|initiative|"
           r"responsib|metacogni|monitoring|learning strateg|strategic processing|independent|self-critical|self-determin|agility|"
           r"flexibility|persistence|commitment|dedication|management( skill)?$|project management|rehearsal|self-compassion|"
           r"emotional|tolerance|learner autonomy|self-executing"),
    ("A9", r"motivat|engagement|identity|resilien|anxiety|attitude|interest$|belonging|grit|mindset|curiosity|burnout|stress|cynicism|"
           r"vigor|frustration|fear|optimism|affect|passion|intention|intent |persist|psychological|agency|recognition$|inspiration|"
           r"self-confidence|habits of mind|disposition|achievement (goal|motivation)|procrastination|inertia|value$|expectancy|"
           r"cognitive (bias|load|resource|engagement)|attention$|relevance$|imagination|awareness$|familiarity|^behavior|behavioral$|"
           r"participation$|transformative experience|^affective|intrinsic|well-being|discomfort"),
    ("A2", r"critical|problem.?solving|problem (solving|identification|analysis|definition)|creativ|systems?.?thinking|systemic|"
           r"computational (thinking|understanding|competency|creativity)|algorithmic|reasoning|decision-making|thinking|higher-order|"
           r"\bhots\b|analytical|synthesis|^analysis dimension|logical|ideation|judgment|intuition|evaluation skill|evaluative|"
           r"cognitive (skill|competenc|level|outcome|test)|^cognitive$|questioning|observing|experimenting|troubleshooting|"
           r"interpretation$|justification|complex-thinking|^solve$|^identify$|verification|optimisation"),
    ("A7", r"programming|coding|design|model+ing|conceptual|concept (knowledge|test)|core concept|mathemat|technical|engineering (skill|"
           r"competenc|practice|thinking|analysis|application|task|activity|judgment|problem|design|mechanics|leadership)|practical|"
           r"psychomotor|spatial|representation|cad|3d|three-dimensional|hazard|safety|damage|risk|circuit|electric|plc|automation|"
           r"controller|experiment|prototyp|system (design|identification|integration)|systems analysis|integration skill|knowledge|"
           r"comprehension|understanding|calculation|statistical (reasoning|modeling)|graphical|visual|geospatial|research (skill|compet|"
           r"attitude|exposure|-oriented)|methodological|domain-specific|hard|hands-on skill|orthographic|algorithm|pseudocode|"
           r"software (review|testing|evaluation)|configuration|code management|logic|vector|force$|moment$|reaction force|static equilibrium|"
           r"derivative|symbolic|slope|functional|dimensioning|iso 286|transient|assembly|processing technique|technological mastery|"
           r"tinkering|simulation modeling|data (analytics|interpretation|clustering)|image classification|math/science|analytic geometry|"
           r"planar curve|2d to 3d|application$|skill application|transfer$|applied knowledge|documentation|searching|information (collecting|management)"),
    ("A10", r"competenc|skill|ability|capability|aptitude|proficiency|literacy|^learning$|^performance|^knowledge|outcome"),
]


def main() -> int:
    filas = list(csv.DictReader((TF / "codigos_abiertos.tsv").open(encoding="utf-8"), delimiter="\t"))
    citas = json.loads((TF / "citas.json").read_text(encoding="utf-8"))
    manual = {}
    ruta_manual = TF / "asignacion_manual.tsv"
    if ruta_manual.exists():
        for linea in ruta_manual.read_text(encoding="utf-8").splitlines():
            if linea.strip() and not linea.startswith("#"):
                cod, sub = [x.strip() for x in linea.split("\t")[:2]]
                if sub not in SUBCATEGORIAS:
                    sys.stderr.write(f"asignacion_manual.tsv: subcategoria desconocida {sub!r} para {cod!r}\n")
                    return 1
                manual[cod] = sub
    compiladas = [(s, re.compile(p)) for s, p in REGLAS]
    asign, origen, sin = {}, {}, []
    for f in filas:
        cod = f["codigo"]
        if cod in manual:
            asign[cod], origen[cod] = manual[cod], "manual"
            continue
        for sub, pat in compiladas:
            if pat.search(cod):
                asign[cod], origen[cod] = sub, "regla"
                break
        else:
            sin.append((cod, int(f["citas"])))

    (TF / "sin_asignar.txt").write_text(" | ".join(f"{c}:{n}" for c, n in sin), encoding="utf-8")
    with (TF / "asignacion_axial.tsv").open("w", encoding="utf-8", newline="\n") as out:
        out.write("codigo\tsubcategoria\tnombre_subcategoria\tcategoria\tnombre_categoria\tcitas\tdocumentos\torigen\n")
        for f in filas:
            sub = asign.get(f["codigo"])
            if sub:
                out.write(f"{f['codigo']}\t{sub}\t{SUBCATEGORIAS[sub][0]}\t{sub[:1]}\t{CATEGORIAS[sub[:1]][0]}\t{f['citas']}\t{f['documentos']}\t{origen[f['codigo']]}\n")

    # Arraigo: citas y documentos por subcategoria y categoria
    docs_sub, citas_sub, cods_sub = defaultdict(set), Counter(), Counter()
    docs_cat = defaultdict(set)
    subs_por_doc = defaultdict(set)
    for c in citas:
        subs = {asign[k] for k in c["codigos"] if k in asign}
        for s in subs:
            citas_sub[s] += 1
            docs_sub[s].add(c["doc"])
            docs_cat[s[0]].add(c["doc"])
        subs_por_doc[c["doc"]] |= subs
    for cod, s in asign.items():
        cods_sub[s] += 1
    n_docs = len(subs_por_doc)
    with (TF / "estructura_axial.tsv").open("w", encoding="utf-8", newline="\n") as out:
        out.write("nivel\tid\tnombre\tdefinicion\tcodigos_abiertos\tcitas\tdocumentos\tpct_documentos\n")
        for cat, (nombre, definicion) in CATEGORIAS.items():
            n = len(docs_cat[cat])
            out.write(f"categoria\t{cat}\t{nombre}\t{definicion}\t{sum(v for k, v in cods_sub.items() if k[0] == cat)}\t\t{n}\t{100 * n / n_docs:.1f}\n")
            for sub, (ns, ds) in SUBCATEGORIAS.items():
                if sub[:1] == cat:
                    n = len(docs_sub[sub])
                    out.write(f"subcategoria\t{sub}\t{ns}\t{ds}\t{cods_sub[sub]}\t{citas_sub[sub]}\t{n}\t{100 * n / n_docs:.1f}\n")
    pares = Counter()
    for subs in subs_por_doc.values():
        for a, b in combinations(sorted(subs), 2):
            pares[(a, b)] += 1
    with (TF / "coocurrencia.tsv").open("w", encoding="utf-8", newline="\n") as out:
        out.write("a\tb\tdocumentos_juntos\tdocs_a\tdocs_b\tjaccard\n")
        for (a, b), n in pares.most_common():
            da, db = len(docs_sub[a]), len(docs_sub[b])
            out.write(f"{a}\t{b}\t{n}\t{da}\t{db}\t{n / (da + db - n):.3f}\n")
    (TF / "subcategorias_por_documento.json").write_text(
        json.dumps({k: sorted(v) for k, v in subs_por_doc.items()}), encoding="utf-8")

    total = len(filas)
    print(f"codigos: {total} | asignados: {len(asign)} ({100 * len(asign) / total:.1f}%) | por excepcion manual: {sum(1 for v in origen.values() if v == 'manual')} | sin asignar: {len(sin)}")
    print(f"asignaciones sin recoger: {sum(n for _, n in sin)}")
    for cat, (nombre, _) in CATEGORIAS.items():
        print(f"{cat} {nombre}: {len(docs_cat[cat])} docs")
        for sub in SUBCATEGORIAS:
            if sub[:1] == cat:
                print(f"    {sub:4s} {SUBCATEGORIAS[sub][0]:45s} cod={cods_sub[sub]:4d} citas={citas_sub[sub]:4d} docs={len(docs_sub[sub]):4d}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
