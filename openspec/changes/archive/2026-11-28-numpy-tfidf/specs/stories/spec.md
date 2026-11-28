# Delta for stories

## MODIFIED Requirements

### Requirement: TF-IDF grouper
The TF-IDF grouper SHALL compare items by the cosine of TF-IDF vectors, half from the title and half from the text, over words of four letters or more without accents or common words. Oldest first, an item SHALL join the group with the highest average similarity to all its members when that average is at least 0.2, else start a group. Groups of one item SHALL be left out. The themes SHALL reuse the similarity computed for the same items instead of computing it again.
#### Scenario: Same fact, different wording
- **WHEN** g1, JOTA and Jovem Pan report that Dino suspended Flávio Bolsonaro's amendments, and an unrelated item reports the Mega-Sena draw
- **THEN** the three amendment items form one group and the Mega-Sena item is in none

#### Scenario: No chaining through a bridge
- **WHEN** item B is similar to A and to C, but A and C share nothing
- **THEN** A and C are not in one group with B
