## ADDED Requirements

### Requirement: DeepSeek warm-up batches keep articles apart
In a batch, each article SHALL get up to `max_input_chars` of text. A warm-up sharing more words with another article of the batch than with its own SHALL be dropped. A dropped, missing or malformed warm-up SHALL be asked again alone, once; a request that fails (timeout, HTTP error) SHALL NOT be retried. A warm-up that cannot be cached SHALL still be returned.

#### Scenario: Swapped warm-ups
- **WHEN** a batch answer gives article 1 the warm-up about article 2 and the other way round
- **THEN** both are dropped and each article is asked alone

#### Scenario: Request timed out
- **WHEN** the batch request for three articles times out
- **THEN** no article is asked again, and the three are left without warm-up
