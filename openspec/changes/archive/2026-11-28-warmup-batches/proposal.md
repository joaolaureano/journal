# Aquecimento em lotes e prefixo fixo para o cache do DeepSeek

## Why

O dono pediu para cortar custo de IA com cache de prompt e lotes. Cada aquecimento era uma chamada: as regras (~350 tokens) iam em todas, e cada artigo mandava até 16 mil caracteres. O DeepSeek cobra bem menos pelo prefixo que repete o de uma chamada anterior, mas os dois prompts do jornal terminavam com o estilo, então não tinham prefixo em comum.

## What Changes

- Prompts começam pelo mesmo texto fixo (`VOICE`), depois as regras da etapa; o variável (artigos, fontes) fica no fim.
- Aquecimento em lotes de 6 artigos por chamada, resposta JSON `{"aquecimentos": [{"n", "texto"}]}`, 48 mil caracteres por lote divididos entre os artigos. O que a resposta deixar de fora é pedido de novo sozinho, uma vez; o cache em S3 continua por artigo.
- `max_calls` do aquecimento conta artigos enviados (o teto de custo não muda).
- O build manda lotes do tamanho que o adaptador pede (`batch_size`); lote que falha só deixa os seus artigos sem aquecimento.
- Log com os tokens servidos pelo cache do DeepSeek em cada chamada.
- O novo prompt muda a chave do cache: os aquecimentos são gerados de novo uma vez.

## Capabilities

### Modified Capabilities

- `journal-build`: aquecimento em lotes.
