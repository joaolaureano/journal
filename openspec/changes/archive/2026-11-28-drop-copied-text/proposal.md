# Texto copiado não conta duas vezes

## Why

Veículos republicam texto de agência ou de concorrente. Nos 75 grupos de fato das notícias de 28/11 (agrupador TF-IDF de `fact-stories`), 146 parágrafos tinham Jaccard ≥ 0,8 com um parágrafo de outra fonte do grupo, 4% do texto. Pouco em tokens, mas 9 matérias eram 60% ou mais cópia:

- O Sul ← g1: desocupação de 5,1%, Dark Horse e Lula sobre FHC, com 100% de cópia; e Moretti, com 83%;
- Jovem Pan ← Money Times: "Dino suspende emendas", com 100%;
- Money Times e CNN ← InfoMoney: petróleo, com 65% e 83%.

Com isso, 7 grupos contam fontes a mais: a capa mostra "4 fontes" quando há 3 apurações. E o escritor atribui a um veículo o texto de outro.

A pesquisa no LeapSpace recomendou comparar parágrafo a parágrafo, com Jaccard sobre trechos de 5 caracteres e limiar estrito, entre 0,8 e 0,9. MinHash e SimHash ficam como pré-filtro, e não fazem falta em grupos de 5 a 10 matérias.

## What Changes

- **Antes do escritor:** em ordem de publicação, sai cada parágrafo de 40 caracteres ou mais que tenha Jaccard ≥ 0,8 com um parágrafo de uma matéria anterior de outra fonte da história. Fica a versão de quem publicou primeiro.
- **Na contagem de fontes:** uma matéria com 60% ou mais do texto removido assim não conta como fonte distinta no ranking nem no "N fontes". O link dela continua na lista de fontes.

## Capabilities

### Modified Capabilities

- `stories`: parágrafos repetidos fora da entrada do escritor; matérias copiadas fora da contagem de fontes.

## Impact

- `src/journal/app/` (função pura de parágrafos repetidos), `src/journal/app/build.py` (ranking e entrada do escritor), `src/journal/domain/story.py` (fontes distintas), `src/journal/adapters/static_site.py` (contagem na capa).
- Depende de `fact-stories`: com os grupos por tema de hoje, a comparação seria entre 65 matérias.
- O cache do escritor é por história (os mesmos itens). Uma história já escrita não é reescrita.
