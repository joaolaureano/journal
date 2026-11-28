# Delta for journal-build

## MODIFIED Requirements

### Requirement: Articles get an AI warm-up
When the build has a summarizer, it SHALL ask it for a warm-up for every selected item of kind `artigo`, after selection and before publishing, several at a time, and publish each item with the warm-up returned. When the summarizer offers `warmup_batch` and `batch_size`, the build SHALL send it the articles in chunks of that size, one result per article; a chunk that fails SHALL only leave its own articles without warm-up. News items SHALL never be sent to the summarizer.

#### Scenario: Article and news item
- **WHEN** the selection holds one article and one news item and the summarizer answers `Resumo.`
- **THEN** the published article has warm-up `Resumo.` and the news item has none
- **AND** the summarizer was asked only about the article

#### Scenario: No summarizer
- **WHEN** the build has no summarizer
- **THEN** the edition is published without warm-ups

#### Scenario: Articles in batches
- **WHEN** the summarizer has `batch_size = 2` and the selection holds five articles
- **THEN** it is asked three times, with two, two and one article
