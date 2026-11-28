## MODIFIED Requirements

### Requirement: Story page
Publishing SHALL write `historias/<id>.html` in the edition folder for every story with text. It SHALL show the story header, each paragraph followed by the sources that support it, a `Divergências` block with each point and the version of each source when there are any, and a list of the sources with a link to each original that opens in a new tab. All text from the model SHALL be HTML-escaped.

#### Scenario: Story page with sources
- **WHEN** a story with text from g1 política and JOTA is published
- **THEN** its page credits both, shows each paragraph's sources and links to both originals

#### Scenario: Markup in the model's text
- **WHEN** a paragraph from the model contains `<script>`
- **THEN** the story page shows it as text

## ADDED Requirements

### Requirement: Story page header
The story page SHALL open with the story's section, then the written title, then the first item's publication date, the label `Texto por IA` and one link per distinct source, to that source's first item, then the first item's image with its credit when the feed has one.

#### Scenario: Header of a story
- **WHEN** a Política story with two items from O Sul and one from JOTA, the first with an image, is published
- **THEN** its page shows `Política`, the title, the date, `Texto por IA`, O Sul and JOTA linked once each, and the credited image

#### Scenario: Story without image
- **WHEN** the first item of a story has no image
- **THEN** its page has no figure

### Requirement: Section colours
Each section label of a story SHALL carry the class `kicker s-<section>`, with the section name lowercase, without accents, words joined by hyphens, so each section can have its own colour. A section without its own colour SHALL use the accent colour. Every section colour SHALL contrast at least 4.5:1 with the white page.

#### Scenario: Class from the section name
- **WHEN** a story of section Rio Grande do Sul is on the front page
- **THEN** its label is `<p class="kicker s-rio-grande-do-sul">Rio Grande do Sul</p>`
