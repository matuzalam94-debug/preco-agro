# Preço Agro — cotação da arroba do boi gordo por estado

Site (instalável no celular como app) que mostra o preço da arroba do boi gordo
por estado e praça, atualizado automaticamente todo dia útil.

```
site/                 o app (HTML único + dados.json) — vai pro GitHub Pages
  index.html          mapa por estado, brincos com preço por praça, calculadora, ranking
  dados.json          gerado pelo coletor (não editar à mão)
  manifest.json, sw.js, icon*.png/svg   → PWA: "Adicionar à tela inicial" e uso offline
coletor/
  coletor.py          baixa Scot (33 praças), Cepea, Datagro e IMEA e grava site/dados.json
  tests/              teste com HTML de exemplo: `python -m pytest coletor/tests`
.github/workflows/atualizar.yml   roda o coletor seg–sex às 19h e 21h (Brasília) e publica
```

## Colocar no ar (grátis, ~10 min)

1. Crie um repositório no GitHub e envie esta pasta.
2. Em **Settings → Pages**, escolha *Source: GitHub Actions*.
3. Em **Actions**, rode "Atualizar cotações do boi" uma vez (*Run workflow*).
4. O site fica em `https://SEU-USUARIO.github.io/NOME-DO-REPO/`. Daí em diante ele
   se atualiza sozinho e guarda até 120 dias de histórico por praça (aparece um
   minigráfico e a variação do dia em cada praça).

Rodar localmente: `pip install -r coletor/requirements.txt && python coletor/coletor.py`,
depois `cd site && python -m http.server` e abra http://localhost:8000.

## Virar APK (Play Store)

O site já é um PWA. Para gerar um APK sem reescrever nada:

- **PWABuilder** (mais fácil): cole a URL do GitHub Pages em https://www.pwabuilder.com
  → *Package for stores → Android*. Ele gera o `.aab` (Play Store) e um `.apk` de teste.
- **Bubblewrap** (linha de comando, mesma coisa): `npx @bubblewrap/cli init --manifest https://.../manifest.json`.
- Para o app abrir sem barra do navegador, publique o arquivo `/.well-known/assetlinks.json`
  que o PWABuilder fornece (exige domínio próprio ou repo `usuario.github.io`).

## Fontes e cuidados

- Os números vêm de Scot Consultoria, Cepea/Esalq, Datagro e IMEA, republicados no
  Notícias Agrícolas. São dados de terceiros: para app **comercial** (pago, com anúncio)
  peça autorização ou contrate o feed (Scot e Datagro vendem assinatura; Cepea tem
  "Cotações do Cepea no seu site"). Mantenha sempre o crédito da fonte visível.
- Se o site mudar o layout, o coletor detecta (menos de 5 praças lidas), não
  sobrescreve os dados e o workflow fica vermelho no GitHub — aí é ajustar `parse_scot`.
- RS é cotado em R$/kg pela Scot; o app mostra separado e não entra na escala de cores.
- Para mais praças (ex.: Acrimat, Agrolink, Datagro por município), crie outra função
  `parse_*` e adicione em `FONTES`.
