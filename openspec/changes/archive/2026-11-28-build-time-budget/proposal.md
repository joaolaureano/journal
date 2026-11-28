# Edição dentro do tempo da Lambda

## Why

A revisão achou quatro riscos: a edição relia ~30 feeds em série e depois fazia três etapas de IA (até 120 + 240 + 180 s) dentro de 600 s; o `tofu apply` voltava a Lambda para o pacote local, desfazendo o deploy do CI; o nome `deepseek-flash` não pôde ser confirmado e um 400 derrubaria toda a IA; e o cache não mudava com modelo ou prompt, servindo texto antigo depois de uma troca.

## What Changes

- Feeds lidos em paralelo (`fetch_all`, 8 por vez) no build e no `collect`.
- `[pool] refresh_on_build` (padrão `true`; `journal.toml` usa `false`): a edição lê só o pool e só busca ao vivo a fonte sem nada recente; feed fora do ar cai para o pool.
- `BuildJournal(remaining=...)`: cada etapa de IA usa no máximo o tempo restante menos 45 s; o agrupamento tem prazo (150 s). A Lambda passa o relógio do `context`.
- Lambda com 900 s e `ignore_changes = [filename, source_code_hash]`.
- DeepSeek: HTTP 400 por modelo desconhecido troca para `deepseek-chat`; 400 pelo campo `thinking` tira o campo. A troca vale até o fim do processo.
- Chave de cache = hash de modelo + prompt + item (regera uma vez).

## Capabilities

### Modified Capabilities

- `source-pool`: leitura só do pool na edição e queda para o pool com feed fora do ar.
