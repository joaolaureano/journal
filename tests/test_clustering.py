from datetime import UTC, datetime, timedelta

from fakes import article

from journal.app.clustering import TfidfGrouper, themes

T = datetime(2026, 11, 27, tzinfo=UTC)


def item(slug, source, title, text, hours=0):
    return article(
        f"https://{source}.com/{slug}",
        source=source,
        title=title,
        summary=text,
        published_at=T + timedelta(hours=hours),
    )


# other news of the day: they give the words their weight
FILLER = [
    item(f"f{i}", f"x{i}", title, text, hours=10 + i)
    for i, (title, text) in enumerate(
        [
            ("Expectativa de vida chega a 76,9 anos", "Instituto divulga tábua"),
            ("Black Friday tem descontos reais", "Pesquisa compara preços"),
            ("Zelensky critica Trump e Putin", "Presidente ucraniano deu entrevista"),
            ("Dólar cai a R$ 5,51 na semana", "Moeda americana recuou com força"),
        ]
    )
]
MEGA = item(
    "mega", "g1", "Mega-Sena acumula e prêmio vai a R$ 82 milhões", "Sorteio acumulou"
)


def urls(groups):
    return [[a.url for a in g] for g in groups]


def test_same_fact_in_different_words_is_one_group():
    dino = [
        item(
            "a",
            "g1",
            "Dino suspende tramitação de emendas de Flávio Bolsonaro",
            "Ministro do STF suspendeu emendas do senador ao orçamento de 2027",
        ),
        item(
            "b",
            "jota",
            "Dino suspende emendas de autoria de Flávio Bolsonaro",
            "Flávio Dino suspendeu a tramitação das emendas parlamentares",
            hours=1,
        ),
        item(
            "c",
            "jovempan",
            "Dino suspende emendas parlamentares de Flávio Bolsonaro",
            "As emendas ao orçamento de 2027 ficam suspensas",
            hours=2,
        ),
    ]
    groups = TfidfGrouper().group([*dino, MEGA, *FILLER])
    assert urls(groups) == [[a.url for a in dino]]  # Mega-Sena in no group


def test_no_chaining_through_a_bridge():
    a = item(
        "a",
        "g1",
        "Dino suspende emendas de Flávio Bolsonaro",
        "Ministro suspendeu emendas parlamentares do senador ao orçamento",
    )
    bridge = item(
        "b",
        "cnn",
        "Flávio Bolsonaro tem emendas suspensas e inquérito prorrogado",
        "Senador teve emendas suspensas; Fachin prorrogou inquérito sobre filme",
        hours=1,
    )
    c = item(
        "c",
        "jota",
        "Fachin tem inquérito prorrogado sobre filme",
        "Fachin prorrogou inquérito sobre filme Dark Horse por sessenta dias",
        hours=2,
    )
    # the bridge is close to both (0.31 and 0.34); a and c share no word, so c's
    # average to the group (0.17) stays under the threshold
    groups = TfidfGrouper().group([a, bridge, c, MEGA, *FILLER])
    assert urls(groups) == [[a.url, bridge.url]]


def test_facts_of_one_theme_share_a_theme():
    accepts = [
        item(
            "a",
            "g1",
            "Trabuco aceita convite de Lula para o Ministério da Fazenda",
            "Luiz Carlos Trabuco, do Bradesco, será ministro da Fazenda",
        ),
        item(
            "b",
            "jota",
            "Trabuco será ministro da Fazenda no governo Lula",
            "O ex-presidente do Bradesco aceitou o convite",
        ),
    ]
    praise = [
        item(
            "c",
            "g1",
            "Alcolumbre elogia escolha de Trabuco para a Fazenda",
            "Presidentes do Senado e da Câmara elogiaram Trabuco, ministro da Fazenda",
        ),
        item(
            "d",
            "osul",
            "Motta e Alcolumbre elogiam escolha de Trabuco",
            "Congresso defende diálogo com Trabuco, futuro ministro da Fazenda de Lula",
        ),
    ]
    theme = themes([accepts, praise, [MEGA], *([a] for a in FILLER)])
    assert theme[0] == theme[1]
    assert len(set(theme)) == 2 + len(FILLER)  # Mega-Sena and each filler alone
