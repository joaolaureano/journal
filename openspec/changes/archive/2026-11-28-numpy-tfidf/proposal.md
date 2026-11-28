# TF-IDF em numpy

## Why

O agrupamento e os temas em Python puro levavam ~24 s em 450 notícias com texto completo (ensaio sintético), num laço O(n²), e a matriz era calculada duas vezes. Na Lambda de 256 MB (~1/7 de vCPU) isso poderia passar de um minuto, com os temas fora do orçamento de tempo.

## What Changes

- `clustering`: vetores TF-IDF e cosseno em numpy, com a mesma fórmula (resultado idêntico ao anterior, até 1e-12). Só palavras de mais de um documento entram no produto, em blocos de 512, o que limita a memória.
- `_single_pass` guarda a soma de similaridade de cada item a cada cluster: uma operação vetorial por unidade.
- A matriz da última chamada é reaproveitada quando o mesmo conjunto de itens (id, título e texto) é pedido de novo: os temas não recalculam o que o agrupador já fez.
- `copies`: histórias de uma fonte só não são comparadas; o Jaccard é descartado cedo pela razão de tamanhos.
- numpy é dependência; `deploy/build.sh` instala o wheel aarch64 (manylinux_2_28, Python 3.12). O teste de fronteira do núcleo permite numpy (cálculo puro, sem I/O).
- `scripts/profile_stories.py`: tempo e pico de memória de cada etapa, com o pool real ou notícias falsas; roda sob Scalene ou py-spy.

Ensaio (450 itens sintéticos): ~24 s / 25 MB antes, ~0,7 s / 19 MB depois.

## Capabilities

### Modified Capabilities

- `stories`: os temas reaproveitam a similaridade.
