# Delta for source-pool

## ADDED Requirements

### Requirement: Build reads the pool without refreshing it
When `[pool] refresh_on_build` is `false`, a build fetch SHALL return the source's pooled items within the window without reading the feed, and SHALL read the feed (and update the entry) only when the pool holds no item within the window. When the feed fails and the pool holds items within the window, the fetch SHALL return those items instead of raising. `journal collect` SHALL always read the feed.

#### Scenario: Morning edition from the pool
- **WHEN** a build runs with `refresh_on_build = false` and a source has items pooled in the last `hours`
- **THEN** the build uses those items and the feed is not requested

#### Scenario: Feed down with a filled pool
- **WHEN** a feed does not answer and its pool entry holds recent items
- **THEN** the fetch returns the pooled items and the source is not reported as failed
