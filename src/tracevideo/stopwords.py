"""Mots courants ignorés quand on compare les mots importants de deux phrases.

« avant/après », « plus/moins », « tous/certains » n'y figurent pas
volontairement : les échanger change le sens de la phrase.
"""

ENGLISH = """
the and but for nor yet so that this these those there here then than thus
are was were been being have has had having does did doing done would could
should might must shall will can may
you she her hers him his they them their theirs our ours your yours its itself
myself yourself himself herself themselves ourselves who whom whose which what
where when why how with from into onto upon about through during of off out
also just very really quite even too still only such own same other another
because while until though although unless whether
get gets got getting gonna wanna gotta let lets like well okay yeah yes
say says said going goes went know mean think thing things
um uhm hmm kind sort actually basically
"""

FRENCH = """
les des une aux ces ses mes tes nos vos leur leurs mon ton son notre votre cet
cette ceux celle celles celui cela ceci que qui quoi dont quel quelle quels
quelles lequel laquelle
elle elles ils nous vous lui eux moi toi soi
est sont suis sommes etes etait etaient etre ete sera seront serait soit
ont ai avait avaient avoir aura auront aurait avons avez
fait faire font fais faisait dit dire
avec dans pour par sur chez vers entre comme mais donc car puis alors ainsi
quand comment pourquoi lorsque tres bien aussi meme encore deja juste
tout voila voici bon ben euh hein oui truc chose choses genre
"""

SPANISH = """
los las una unos unas del que quien quienes cual cuales cuyo este esta estos
estas ese esa esos esas aquel aquella esto eso
ella ellos ellas nosotros usted ustedes les nos mis tus sus nuestro nuestra
son ser soy eres somos era eran fue fueron sido siendo estar estoy estamos
estan estaba estaban hay haber habia han has hemos tener tengo tiene tienen
hacer hace hacen hizo decir dice
con por para desde entre como pero porque pues entonces cuando donde tambien
muy bien asi aqui ahi cosa cosas bueno este eh
"""

STOPWORDS = {
    "en": frozenset(ENGLISH.split()),
    "fr": frozenset(FRENCH.split()),
    "es": frozenset(SPANISH.split()),
}
# Petits mots qui servent seulement à reconnaître la langue.
MARKERS = {
    "en": STOPWORDS["en"] | {"i", "a", "is", "in", "it", "at", "to", "my", "we", "he"},
    "fr": STOPWORDS["fr"] | {"je", "tu", "il", "le", "la", "un", "de", "et", "au", "a"},
    "es": STOPWORDS["es"] | {"yo", "el", "la", "un", "de", "y", "en", "al", "mi", "se"},
}


def stopwords_for(tokens):
    """Mots courants de la langue dominante : « car » est banal en français seulement.

    Aucun mot reconnu (autre langue) : rien n'est ignoré.
    """
    hits = {lang: sum(t in known for t in tokens) for lang, known in MARKERS.items()}
    best = max(hits, key=hits.get)
    return STOPWORDS[best] if hits[best] else frozenset()
