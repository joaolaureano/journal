from datetime import UTC, datetime, timedelta

from fakes import article

from journal.app.copies import without_copies

T = datetime(2026, 11, 27, tzinfo=UTC)
AGENCY = "O ministro Flávio Dino suspendeu a tramitação das emendas do senador."
OWN = "Em Porto Alegre, deputados gaúchos comentaram a decisão nesta sexta-feira."
OTHER = "A defesa do senador disse que vai recorrer ao plenário do Supremo."


def item(slug, source, *paragraphs, hours=0):
    return article(
        f"https://{source}.com/{slug}",
        source=source,
        body="".join(f"<p>{p}</p>" for p in paragraphs),
        published_at=T + timedelta(hours=hours),
    )


def test_agency_paragraph_leaves_the_later_item():
    g1 = item("a", "g1", AGENCY, OTHER)
    edited = AGENCY.replace("suspendeu", "suspende")  # one word changed
    osul = item("b", "osul", "Dino decide.", edited, OWN, hours=1)
    (g1_out, osul_out), copies = without_copies((g1, osul))
    assert g1_out == g1  # the first to publish keeps it
    assert osul_out.body == f"<p>Dino decide.</p><p>{OWN}</p>"  # short ones stay
    assert copies == set()  # the copy is less than 60% of its text


def test_order_is_publication_not_story_order():
    g1 = item("a", "g1", AGENCY, OTHER, hours=2)
    osul = item("b", "osul", AGENCY, OWN)
    (g1_out, osul_out), _ = without_copies((g1, osul))
    assert osul_out == osul and AGENCY not in g1_out.body


def test_same_outlet_keeps_its_paragraphs():
    first = item("a", "g1", AGENCY, OTHER)
    second = item("b", "g1", AGENCY, OWN, hours=1)
    assert without_copies((first, second)) == ([first, second], set())


def test_whole_copy_is_marked_and_emptied():
    g1 = item("a", "g1", AGENCY, OTHER)
    osul = item("b", "osul", AGENCY, OTHER, hours=1)
    (_, osul_out), copies = without_copies((g1, osul))
    assert copies == {osul.id}
    assert osul_out.body == "" and osul_out.summary == ""  # nothing copied left


def test_summary_only_items_compare_too():
    g1 = article("https://g1.com/a", source="g1", summary=AGENCY, published_at=T)
    later = T + timedelta(hours=1)
    cnn = article("https://cnn.com/b", source="cnn", summary=AGENCY, published_at=later)
    (_, cnn_out), copies = without_copies((g1, cnn))
    assert copies == {cnn.id} and cnn_out.summary == "" and cnn_out.body is None
