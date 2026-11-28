# Cores de jornal e cabeçalho da história

## Why

O dono achou que faltava "alguma coisa" de cor. Comparando com UOL, Folha e Guardian: os três usam papel branco, um bloco de cor sólido como marca e, no Guardian, uma cor por editoria. O Journal usava cinza frio de painel de aplicativo, com o vermelho só em letras miúdas. A página da história não mostrava seção, data nem foto, e o quadro de divergências sumia no fundo branco. O dono aprovou o esboço, sem o fio vermelho no topo.

## What Changes

- Paleta: fundo branco, tinta `#121212`, cinzas neutros, vermelho `#c8102e`. O ícone acompanha o vermelho novo.
- Barra de navegação (abas e seções) numa faixa escura de largura total.
- O chapéu de cada história ganha uma classe por seção (`kicker s-politica`), e cada editoria de notícia ganha sua cor; uma seção sem cor própria fica no vermelho.
- A página da história abre com o chapéu da seção, o título, a data do primeiro item, o selo `Texto por IA` com um link por fonte distinta, e a foto do primeiro item com crédito.
- O quadro `Divergências` ganha fundo creme e borda laranja-terra; a lista de fontes vira linhas separadas por fios, com `Ler na fonte` em destaque.
- As edições antigas mantêm a folha de estilo delas.

## Capabilities

### Modified Capabilities

- `static-site`: página da história com cabeçalho; classe de seção no chapéu.
