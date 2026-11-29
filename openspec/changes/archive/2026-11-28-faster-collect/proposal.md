# Coleta e edição mais rápidas

## Why

O profiling de 28/11 mostrou duas coisas:

- **A coleta, que roda 24 vezes por dia, gastava 5,0 s de CPU por rodada no Mac** (62 s cobrados na Lambda, com 256 MB). Desse tempo, 60% ia para o `feedparser` e 38% para converter as entradas: interpretar HTML, extrair o texto e o resumo. Três desperdícios:
  - o sanitizador e a resolução de links do próprio `feedparser` repetem o que o nosso `body_html` já faz;
  - as entradas que o feed traz igual toda hora eram convertidas de novo;
  - as entradas mais antigas que a janela (O Sul lista 400) eram convertidas só para o pool descartá-las.
- **A edição lia 11 feeds ao vivo (~5,5 s).** Blogs que publicam menos de uma vez a cada 48 h deixam o pool vazio, e pool vazio fazia a edição ler o feed, embora a coleta o tivesse lido meia hora antes.

## What Changes

- **`feedparser`:** sem sanitizador e sem resolução de links. Nos 31 feeds reais, 1.389 de 1.403 matérias saíram idênticas. As outras 14 mudam só para melhor: o `alt=""` deixa de virar `alt="alt"`. A foto de último recurso passa a resolver o endereço relativo ela mesma.
- **Reaproveitamento:** uma entrada cuja impressão digital já está no pool reaproveita a matéria guardada. A impressão cobre a entrada, as opções da fonte e o código do `rss.py`.
- **Janela:** a coleta não converte entradas mais antigas que a janela do pool.
- **Pool confiável:** o pool guarda `collected_at`. Na edição, um pool gravado há até 3 h vale como o estado do feed, mesmo vazio. Mais velho que isso, ou sem o campo, o feed é lido como antes.
- **Arquivo:** o `rss-archive` não passa pelo pool, e a coleta não o lê.

**Resultado local:** a coleta caiu de 5,0 s para 2,1 s de CPU. A edição sem o escritor caiu de 8,7 s para 2,1 s, e só o arquivo ainda é lido ao vivo.

**Medido e descartado:**
- calcular as cópias uma vez só: o segundo cálculo custa ~0,05 s;
- remover acentos mais rápido: as alternativas exatas não são mais rápidas, e a versão em ASCII muda os tokens de 68 dos 2.550 textos.

## Capabilities

### Modified Capabilities

- `source-pool`: janela antes de converter, reaproveitamento, pool confiável e arquivo fora do pool.
- `rss-source`: o `feedparser` não limpa o HTML; isso fica com a nossa lista de tags permitidas.
