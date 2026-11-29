## ADDED Requirements

### Requirement: Feed HTML cleaned by the journal's allowlist only
The RSS source SHALL parse feeds without feedparser's HTML sanitizing and relative URL resolution, and SHALL rely on its own allowlist to rebuild every kept HTML and resolve its links and images against the entry's link. Script, event handlers and `javascript:` links SHALL never reach a body.

#### Scenario: Hostile entry
- **WHEN** an entry's full text has a `<script>`, an `onclick`, a `javascript:` link, a relative link and a relative image
- **THEN** the body has none of the first three, the link is absolute and the article's image is the absolute image URL
