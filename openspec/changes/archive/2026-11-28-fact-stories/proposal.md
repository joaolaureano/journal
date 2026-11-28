# Histórias por fato, com relacionadas do mesmo tema

## Why

A DeepSeek agrupa por tema, apesar de o prompt pedir o fato. Na edição de 28/11, a história do Trabuco juntou 65 matérias: dólar, Ibovespa, Tesouro, perfil e reações. O escritor cortou a entrada no limite de 120.000 caracteres. O caso Master misturou um artigo de opinião com a Fictor.

A pesquisa no LeapSpace indicou TF-IDF por cosseno, com peso no título, agrupamento de uma passada e limiar conservador. Testado nas 446 notícias reais de 28/11, sem LLM, esse método formou grupos de um fato só. Nas 10 histórias publicadas, nunca juntou duas histórias diferentes da DeepSeek. Ligando os fatos numa segunda camada, mais frouxa, o Trabuco virou dois temas: governo e mercado. O dono escolheu "fato + relacionadas": cada história é um fato, e os outros fatos do mesmo tema aparecem como "Leia também".

## What Changes

- **Agrupador TF-IDF em Python puro**, no lugar do agrupador da DeepSeek, que sai:
  - o título e o corpo têm pesos iguais (0,5 cada);
  - uma passada, da notícia mais antiga para a mais nova;
  - a notícia entra no grupo com a maior similaridade média a todos os membros, se ela for ≥ 0,2;
  - sem chamada paga e sem limite de tempo da API.
- **Temas:** os fatos com similaridade média ≥ 0,1 entre si formam um tema, também em uma passada, dos maiores para os menores.
- **Escolha das histórias:**
  - no máximo uma história por tema, a mais bem colocada, e os outros fatos do tema, até 4, viram as relacionadas dela;
  - as histórias mantidas são ordenadas pelas fontes distintas do tema inteiro. Sem isso, o Trabuco, partido em fatos de 4 fontes cada, saía da capa da prévia de 28/11.
- **Site:** a capa e a página da história mostram `Leia também`, com o título de cada relacionada ligando à página da matéria.
- O filtro `_coherent` continua.

## Descartado

- **Portão por nomes próprios** (pesquisa no LeapSpace sobre entidades). Testado no mesmo pool, exigindo um nome raro em comum:
  - com limiar 0,2, desfez grupos certos: "Trabuco" aparece em mais de 5% das notícias, deixa de ser raro, e "Trabuco aceita a Fazenda" se partiu;
  - com limiar 0,12, voltou a juntar por tema através de uma pessoa: "Fachin prorroga Dark Horse" com "Fachin libera R$ 316 milhões ao BRB".
- **Compressão extrativa** (TextRank): os grupos por fato cabem no limite do escritor, então não há o que cortar.

## Capabilities

### Modified Capabilities

- `stories`: agrupador TF-IDF, temas, uma história por tema com relacionadas; o requisito do agrupador da DeepSeek sai.
- `static-site`: `Leia também` na capa e na página da história.

## Impact

- `src/journal/app/clustering.py` (novo), `src/journal/app/build.py`, `src/journal/domain/story.py` (`related`), `src/journal/adapters/static_site.py`, `src/journal/cli.py`, `src/journal/adapters/deepseek.py` (o `DeepSeekGrouper` e o prompt de agrupamento saem).
- O `[stories]` agrupa sem a `DEEPSEEK_API_KEY`. A chave segue necessária para o escritor. Uma chamada paga a menos por edição.
- Os limiares foram ajustados numa edição só, a de 28/11. Conferir as próximas.
