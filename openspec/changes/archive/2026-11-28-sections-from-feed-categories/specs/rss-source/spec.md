## ADDED Requirements

### Requirement: Section from the entry's categories
With `categories`, each entry SHALL get the section mapped to the first category of the table, in table order, that the entry carries, compared after trimming spaces. An entry with none of them SHALL be skipped. Without `categories`, entries SHALL get no section from the source.

#### Scenario: First mapped category wins
- **WHEN** the table maps `Rio Grande do Sul` and then `Política`, and an entry carries `Política` and `Rio Grande do Sul`
- **THEN** the article's section is the one mapped to `Rio Grande do Sul`

#### Scenario: Entry without a mapped category
- **WHEN** an entry carries only `Esporte` and the table does not map it
- **THEN** the entry is skipped
