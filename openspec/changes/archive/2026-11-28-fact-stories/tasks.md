# Tasks

- [x] 1 `app/clustering.py`: tokens, TF-IDF, similaridade (título 0,5), `TfidfGrouper` (uma passada, média ≥ 0,2) e `themes` (média ≥ 0,1)
- [x] 2 `Story.related` (artigos, fora do id da história)
- [x] 3 `BuildJournal._stories`: temas, uma história por tema, até 4 relacionadas
- [x] 4 `cli.grouper`: TF-IDF quando há `[stories]`, sem chave; sai o `DeepSeekGrouper` e o prompt de agrupamento
- [x] 5 Site: `Leia também` na capa e na página da história; páginas das relacionadas
- [x] 6 Testes: agrupador (mesmo fato, sem encadear), temas, uma por tema, site
- [x] 7 Prévia local com o pool real (`scripts/preview_stories.py` sem o `OverlapGrouper`), conferida no Chrome, desktop e celular
- [x] 8 `journal.toml` e README: o `[stories]` agrupa sem a chave
