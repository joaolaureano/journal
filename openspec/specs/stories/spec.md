# stories Specification

## Purpose

Junta as notícias que contam o mesmo fato em histórias (TF-IDF, sem LLM), liga os fatos de um mesmo tema, escolhe uma história por tema pela cobertura e define o escritor com LLM.

## Requirements

### Requirement: News grouped into stories
When the build has a grouper, it SHALL hand it every news item (kind `noticia`) that passed the time window, the filter and the history, before the per-section limit, and turn its answer into stories: each group of items becomes one story, and every item in no group becomes a story of its own. An item SHALL belong to at most one story. A story's section SHALL be its lead item's section, so a section configured last, like a regional one, keeps only stories that no earlier section covered.

#### Scenario: Same fact, three outlets
- **WHEN** the grouper puts the g1, CNN Brasil and JOTA items about the same STF decision in one group
- **THEN** the edition has one story with those three items

#### Scenario: Item left alone
- **WHEN** an item is in no group
- **THEN** it becomes a story with that item only

#### Scenario: Many items from one regional outlet
- **WHEN** a story has three items from O Sul (Rio Grande do Sul) and one each from g1 política and JOTA (Política)
- **THEN** its section is Política

### Requirement: Stories ranked by coverage
The build SHALL rank stories by their distinct sources, most first, ties to the newest item; kept stories, one per theme, by their theme's distinct sources, ties by that rank. It SHALL keep at most `max_stories`, first the best-ranked story of each section, in configured order, then by rank. Kept stories SHALL appear in rank order, each led by its newest item from the source configured first.

#### Scenario: Big theme split into facts
- **WHEN** a theme has three stories with four distinct sources each, eight distinct sources in all, and another story has six sources
- **THEN** the theme's best story comes before the six-source story

#### Scenario: Ten stories, every section present
- **WHEN** 40 stories in 40 themes exist across Política, Economia, Mundo and Rio Grande do Sul, and `max_stories = 10`
- **THEN** the edition has 10 stories, at least one of each of those sections, ordered by number of sources

### Requirement: Grouper failures keep the edition
A grouper error or timeout SHALL be reported in the build result and SHALL leave the edition without stories, published as it would be without a grouper.

#### Scenario: API down
- **WHEN** the grouper raises
- **THEN** the edition is published with its news list and no stories, and the build result names the error

### Requirement: Written stories
When the build has a writer, it SHALL ask it, after ranking, for the text of every kept story: a title and paragraphs, each paragraph naming the items that support it, and the points where items disagree. Requests SHALL run in parallel, and stories not answered within 240 seconds SHALL be published without text. A writer error or an empty answer SHALL leave that story without text, and distinct error messages SHALL be reported in the build result.

#### Scenario: Story with text
- **WHEN** the writer answers for a kept story
- **THEN** the edition's story carries the title, the paragraphs and their supporting items

#### Scenario: Writer down
- **WHEN** the writer raises for every story
- **THEN** the edition still has its stories, without text, and the build result names the error

### Requirement: Story text supported by its items
A story text SHALL only cite items of its own story. Every paragraph SHALL cite at least one of them, and every divergence SHALL hold at least two versions from different items. The domain SHALL reject a text that breaks these rules for its story.

#### Scenario: Citation outside the story
- **WHEN** a paragraph cites an item that is not in the story
- **THEN** creating the story with that text fails

### Requirement: DeepSeek writer
The DeepSeek writer SHALL send each item's source, title, publication time in the edition's zone and text, numbered and marked as data, and ask for JSON with a title, flowing paragraphs covering what each item adds, with their sources, and divergences, which exclude values that change over the day when items were published apart. It SHALL drop invalid citations, uncited paragraphs and divergences without two distinct sources, and SHALL fail when no paragraph remains.

#### Scenario: Invalid citations
- **WHEN** the answer has a paragraph citing sources 1 and 9 for a story of two items, and a paragraph citing only 9
- **THEN** the first paragraph keeps source 1 and the second is dropped

#### Scenario: Divergence within one outlet
- **WHEN** a divergence has versions from two g1 economia items only
- **THEN** it is dropped

#### Scenario: Publication time in the edition's zone
- **WHEN** an item published at 2026-01-01 00:00 UTC is sent for an edition in America/Sao_Paulo
- **THEN** its source block reads `Publicado: 31/12/2025 21:00`

### Requirement: Writer cache and budget
The DeepSeek writer SHALL cache each answer by story in the storage, so the same group of items is written once, and SHALL stop making paid requests after `max_calls` in an edition.

#### Scenario: Same group, later revision
- **WHEN** a story with the same items is written again on a later revision
- **THEN** the text comes from the cache, without a paid request

### Requirement: Groups checked for shared words
Before turning groups into stories, the build SHALL drop from each group every item whose title shares no word of four letters or more (accents, case and common words aside) with the titles of the group's other items, with at least two of them in groups of four or more. A dropped item SHALL become a story of its own.

#### Scenario: Unrelated item in a group
- **WHEN** the grouper puts three items about Camilo Santana in the Casa Civil and one about fake ads on Black Friday in one group
- **THEN** the edition has one story with the three Camilo items and one with the Black Friday item alone

### Requirement: TF-IDF grouper
The TF-IDF grouper SHALL compare items by the cosine of TF-IDF vectors, half from the title and half from the text, over words of four letters or more without accents or common words. Oldest first, an item SHALL join the group with the highest average similarity to all its members when that average is at least 0.2, else start a group. Groups of one item SHALL be left out. The themes SHALL reuse the similarity computed for the same items instead of computing it again.

#### Scenario: Same fact, different wording
- **WHEN** g1, JOTA and Jovem Pan report that Dino suspended Flávio Bolsonaro's amendments, and an unrelated item reports the Mega-Sena draw
- **THEN** the three amendment items form one group and the Mega-Sena item is in none

#### Scenario: No chaining through a bridge
- **WHEN** item B is similar to A and to C, but A and C share nothing
- **THEN** A and C are not in one group with B

### Requirement: Stories grouped into themes
The build SHALL link stories into themes: largest story first, a story SHALL join the theme whose stories' items have the highest average similarity to its own items when that average is at least 0.1, else start a theme.

#### Scenario: Facts of one theme
- **WHEN** one story reports Trabuco accepting the Finance Ministry and another reports Congress leaders praising the choice
- **THEN** both stories are in the same theme

### Requirement: One story per theme, with related stories
The build SHALL keep at most one story per theme, the best ranked, before applying `max_stories`. A kept story SHALL carry as related the first item of each other story of its theme, best ranked first, up to four.

#### Scenario: Three facts of one theme
- **WHEN** the three best-ranked stories are in one theme
- **THEN** only the first is kept, and it carries the first items of the other two as related

### Requirement: Repeated paragraphs left out of the writer's input
Before asking the writer, the build SHALL take the story's items in publication order and drop each paragraph of 40 characters or more whose Jaccard similarity over character 5-grams (case and spacing aside) with a paragraph of an earlier item from another source is at least 0.8. The edition SHALL keep the items' full text.

#### Scenario: Agency text republished
- **WHEN** O Sul publishes, after g1, an item whose second paragraph repeats g1's with one word changed, and whose third paragraph is its own
- **THEN** the writer receives g1's paragraph once, from g1, and O Sul's third paragraph

#### Scenario: Same outlet
- **WHEN** two g1 items of one story share a paragraph
- **THEN** both keep it

### Requirement: Copied items do not count as sources
An item with 60% or more of its paragraph text dropped as repeated SHALL NOT count as a distinct source when ranking stories or in the number of sources shown, unless its source has another item in the story that does count. It SHALL stay in the story and in its list of sources.

#### Scenario: Copy of g1
- **WHEN** a story has items from g1 política, JOTA and O Sul, and O Sul's text is all g1's
- **THEN** the story ranks and shows as `2 fontes`, and still links O Sul
