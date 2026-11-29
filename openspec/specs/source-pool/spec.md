# source-pool Specification

## Purpose

Feeds keep only their latest items, and the edition runs once a day. The pool stores what each feed showed over the last hours, fed by an hourly collection, so the edition sees the whole day even from short feeds; a source filter by link path lets one general feed serve more than one section.

## Requirements

### Requirement: Pooled reading of a source
When the pool is configured, every fetch of a source SHALL return its feed's articles published within the last `hours` hours together with the articles earlier fetches stored in that window, one per key, the feed's version winning. It SHALL store that set under `pool/`, at most the 1000 newest, with the time it was written. An RSS entry unchanged since it was stored SHALL reuse the stored article.

#### Scenario: Item that left the feed
- **WHEN** an hourly fetch stored an item at 03:30 and the feed no longer lists it at 08:00, 4.5 hours later, with `hours = 48`
- **THEN** the 08:00 build still receives that item

#### Scenario: Item outside the window
- **WHEN** a stored item was published 50 hours before the fetch and `hours = 48`
- **THEN** the fetch does not return it and it is no longer stored

#### Scenario: Same item in feed and pool
- **WHEN** the feed and the pool both hold an item with the same key and the feed's title changed
- **THEN** the fetch returns it once, with the feed's title

#### Scenario: Unchanged entry
- **WHEN** an hourly fetch finds an entry exactly as the previous fetch stored it, and the parsing code and the source's options did not change
- **THEN** the stored article is reused without parsing the entry's HTML again

### Requirement: Pool failures stay with their source
A missing or unreadable pool entry SHALL count as empty, so the fetch returns the feed's articles and replaces the entry. When the feed fails, the fetch SHALL raise the source error as without a pool and SHALL leave the stored entry unchanged. When the storage cannot save the entry, the fetch SHALL raise a source error naming the source.

#### Scenario: Corrupt pool entry
- **WHEN** a source's pool entry is not valid JSON
- **THEN** the fetch returns the feed's articles and stores a valid entry with them

#### Scenario: Feed down during a collection
- **WHEN** a feed does not answer during an hourly collection
- **THEN** that source is reported as failed and its stored items are still available to the next fetch

### Requirement: Build reads the pool without refreshing it
When `[pool] refresh_on_build` is `false`, a build fetch SHALL return the pooled items within the window without reading the feed when the pool holds such items or was written in the last 3 hours, and SHALL otherwise read the feed and update the entry. When the feed fails and the pool holds items within the window, the fetch SHALL return them instead of raising. `journal collect` SHALL always read the feed.

#### Scenario: Morning edition from the pool
- **WHEN** a build runs with `refresh_on_build = false` and a source has items pooled in the last `hours`
- **THEN** the build uses those items and the feed is not requested

#### Scenario: Weekly blog collected half an hour ago
- **WHEN** a build runs at 08:00 and a blog's pool, written at 07:30, holds no item in the window
- **THEN** the build gets no item from it and the feed is not requested

#### Scenario: Feed down with a filled pool
- **WHEN** a feed does not answer and its pool entry holds recent items
- **THEN** the fetch returns the pooled items and the source is not reported as failed

### Requirement: Collection without publishing
The `journal collect` command SHALL fetch every configured source except `rss-archive` ones through the pool, with the configuration given by `--config` (default `journal.toml`), and SHALL NOT publish, update the history or call the summarizer. It SHALL print each source failure and the number of articles returned, after `paths`, and exit non-zero without `[pool]`, on a bad configuration, or when no source fetched successfully.

#### Scenario: Hourly collection
- **WHEN** `journal collect` runs with a `[pool]` table and sources that respond
- **THEN** each source's pool entry is updated and no page, edition list or AI text is written

#### Scenario: Collection without a pool
- **WHEN** `journal collect` runs with a configuration that has no `[pool]` table
- **THEN** it exits with a non-zero status saying the pool is not configured, and fetches nothing

#### Scenario: Archive left alone
- **WHEN** the configuration has an `rss` source and an `rss-archive` source
- **THEN** the collect reads only the `rss` source, and a build reads the archive directly
