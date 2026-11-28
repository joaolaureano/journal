## MODIFIED Requirements

### Requirement: Any source can belong to a section
Every source entry, whatever its type, MAY have a `section` (non-empty string) naming the section of its articles. An article the source already placed in a section SHALL keep it. Any other value SHALL be rejected with a configuration error mentioning `section`.

#### Scenario: RSS source with section
- **WHEN** an `rss` source declares `section = "Ciência"`
- **THEN** its articles belong to the section "Ciência"

#### Scenario: Section chosen by the source wins
- **WHEN** an `rss` source declares `section = "Rio Grande do Sul"` and its categories place an entry in "Política"
- **THEN** that article belongs to "Política"

## ADDED Requirements

### Requirement: Sections from feed categories
An `rss` source MAY have `categories`, a non-empty table mapping feed category names to section names, both non-empty strings. Any other value SHALL be rejected with a configuration error naming `categories`.

#### Scenario: Invalid categories
- **WHEN** an `rss` source has `categories = ["Política"]`
- **THEN** loading fails with a configuration error naming `categories`
