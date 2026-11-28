## ADDED Requirements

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
