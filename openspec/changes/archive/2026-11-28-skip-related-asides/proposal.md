# Ignorar blocos "Leia mais"

## Why

O dono viu três notícias da CNN Brasil internacional com a mesma foto (Pedro Sánchez), sem relação com o texto. O feed da CNN não traz mídia; as únicas imagens do `content:encoded` são miniaturas do bloco "Leia mais", um `<aside>` com links para outras matérias. A última opção da regra de imagem (a primeira `<img>` do conteúdo) pegava a miniatura de outra matéria. O mesmo bloco aparecia no corpo da notícia e no texto que vai para as histórias.

## What Changes

- A imagem tirada do conteúdo ignora imagens dentro de `<aside>`.
- O corpo descarta `<aside>` com o seu conteúdo, como já faz com script e iframe.
- Uma entrada da CNN sem foto própria fica sem imagem, em vez de mostrar a foto errada.

## Capabilities

### Modified Capabilities

- `rss-source`: imagem do conteúdo e lista de elementos descartados.
