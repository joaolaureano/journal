## MODIFIED Requirements

### Requirement: Entry image comes from feed media
The article image SHALL be the first absolute http or https URL among, in order: the entry's media content items that are images (medium `image`, an `image/*` type, or no declared type), its media thumbnails, its enclosures with an `image/*` type and, last, the first `<img>` of the entry's full content (`content:encoded` or Atom content) outside any `<aside>`. Images inside the summary HTML SHALL NOT be used. An entry without a usable image SHALL still become an article, without image.

#### Scenario: Media thumbnail
- **WHEN** an entry has a `media:thumbnail` with URL `https://cdn.example.com/t.jpg`
- **THEN** the article image is `https://cdn.example.com/t.jpg`

#### Scenario: Image enclosure
- **WHEN** an entry has an enclosure of type `image/jpeg`
- **THEN** the article image is the enclosure URL

#### Scenario: Non-image enclosure
- **WHEN** an entry's only enclosure has type `audio/mpeg`
- **THEN** the article has no image

#### Scenario: Image only in summary HTML
- **WHEN** an entry's only image is an `<img>` inside its summary
- **THEN** the article has no image

#### Scenario: Invalid image URL is dropped
- **WHEN** an entry's only media URL is not http or https
- **THEN** the article is still returned, without image

#### Scenario: Image only in full content
- **WHEN** an entry has no media fields and its `content:encoded` starts with `<img src="https://wp.example.com/a.webp">`
- **THEN** the article image is `https://wp.example.com/a.webp`

#### Scenario: Related-links thumbnail is not the image
- **WHEN** an entry has no media fields and the only images of its full content are inside an `<aside>` of related links
- **THEN** the article has no image

### Requirement: Body markup is rebuilt through an allowlist
The body SHALL be rebuilt from parsed feed HTML, never passed through. It SHALL keep only the tags p, br, h2–h4 (h1 as h2, h5–h6 as h4), ul, ol, li, blockquote, pre, code, strong, em, b, i, sub, sup, figure, figcaption, a with `href` and img with `src` and `alt`. Script, style, iframe, object, embed, form, svg, video, audio, noscript, template, button, select, textarea and aside SHALL be dropped with their content; other tags SHALL be dropped and their text kept. Text SHALL be escaped.

#### Scenario: Script and handlers removed
- **WHEN** the full text is `<p onclick="x()">Oi <script>alert(1)</script><iframe src="https://e.com"></iframe></p>`
- **THEN** the body is `<p>Oi </p>`

#### Scenario: Unknown tags unwrapped
- **WHEN** the full text is `<div class="x"><span style="color:red">texto</span></div>`
- **THEN** the body contains `texto` and no div, span, class or style

#### Scenario: Related-links aside removed
- **WHEN** the full text is `<p>Texto</p><aside><a href="https://c.com/b"><img src="https://c.com/b.jpg">Outra</a></aside>`
- **THEN** the body is `<p>Texto</p>`
