## ADDED Requirements

### Requirement: TF-IDF grouper
The TF-IDF grouper SHALL compare items by the cosine of TF-IDF vectors, half from the title and half from the text, over words of four letters or more without accents or common words. Oldest first, an item SHALL join the group with the highest average similarity to all its members when that average is at least 0.2, else start a group. Groups of one item SHALL be left out.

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

## MODIFIED Requirements

### Requirement: Stories ranked by coverage
The build SHALL rank stories by their distinct sources, most first, ties to the newest item; kept stories, one per theme, by their theme's distinct sources, ties by that rank. It SHALL keep at most `max_stories`, first the best-ranked story of each section, in configured order, then by rank. Kept stories SHALL appear in rank order, each led by its newest item from the source configured first.

#### Scenario: Big theme split into facts
- **WHEN** a theme has three stories with four distinct sources each, eight distinct sources in all, and another story has six sources
- **THEN** the theme's best story comes before the six-source story

#### Scenario: Ten stories, every section present
- **WHEN** 40 stories in 40 themes exist across Política, Economia, Mundo and Rio Grande do Sul, and `max_stories = 10`
- **THEN** the edition has 10 stories, at least one of each of those sections, ordered by number of sources

## REMOVED Requirements

### Requirement: DeepSeek grouper
**Reason**: the DeepSeek grouper grouped by theme (a 65-item story on 28/11); the TF-IDF grouper replaces it without a paid call.
**Migration**: none; `[stories]` now groups without `DEEPSEEK_API_KEY`, which the writer still needs.
