# Seção pela categoria do feed

## Why

O dono viu uma coluna sobre Alckmin e a Segurança Pública na seção Rio Grande do Sul. O O Sul é um jornal gaúcho, mas publica sobretudo notícias nacionais e do mundo, e a seção vinha da fonte inteira. O feed dele marca cada matéria com categorias (`Política`, `Economia`, `Mundo`, `Rio Grande do Sul`, `Porto Alegre`, `Esporte`...), que dizem onde ela pertence.

## What Changes

- Fonte `rss` ganha `categories`: uma tabela que liga categoria do feed a seção. Cada entrada vai para a seção da primeira categoria da tabela que ela traz; uma entrada sem nenhuma delas é descartada.
- A `section` da fonte vale só para artigos que a fonte deixou sem seção. Assim, o que o O Sul guardou no pool antes desta mudança continua em Rio Grande do Sul até sair da janela de 48 h.
- O O Sul passa a usar `categories`: Rio Grande do Sul e Porto Alegre primeiro (política gaúcha fica no RS), depois Política, Economia e Mundo. Esporte, Saúde, Brasil e o resto deixam de entrar.

## Capabilities

### Modified Capabilities

- `journal-config`: opção `categories` da fonte `rss`; a `section` da fonte como padrão.
- `rss-source`: seção pela categoria da entrada.
