# Lotes de aquecimento sem perder o isolamento entre artigos

## Why

Os lotes de 6 artigos por chamada (`warmup-batches`) trouxeram quatro riscos, apontados na revisão de 28/11:

1. **Resumo no artigo errado:** o código aceitava qualquer número válido. Um resumo trocado pelo modelo, ou guiado pelo texto de outro artigo do lote (injeção), ia para o cache pelo link do artigo e se repetia.
2. **Chamada que falha vira até 6 chamadas:** quando o lote inteiro falhava (timeout, erro HTTP), cada artigo era pedido de novo sozinho, em sequência. Isso pagava de novo um lote que a DeepSeek provavelmente já tinha cobrado e passava do prazo da etapa.
3. **Metade do texto:** os 48 mil caracteres do lote eram divididos entre os 6 artigos, 8 mil para cada, contra os 16 mil de `max_input_chars`.
4. **Cache que falha descartava o lote pago:** um erro ao gravar no S3 transformava os 6 resultados em erro.

## What Changes

- **Resumo trocado:** num lote, cai o resumo que tem mais palavras em comum com outro artigo do lote do que com o seu. Ele é pedido de novo sozinho.
- **Retentativa:** só quando a resposta chegou e veio malformada ou cortada, porque essa chamada já foi paga. Timeout ou erro HTTP não geram retentativa.
- **Texto:** cada artigo leva até `max_input_chars`, como antes dos lotes.
- **Cache:** uma falha ao gravar só gera um aviso no log, e o resumo é publicado mesmo assim.

## Capabilities

### Modified Capabilities

- `journal-build`: regras do lote de aquecimento do DeepSeek.
