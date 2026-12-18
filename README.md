# Finalizações por time

Site com as médias por jogo de **finalizações**, **chutes a gol**, **escanteios** e **gols** de cada time, feitos e sofridos, separadas por jogos **em casa** e **fora**.

**Site:** https://ygor777r.github.io/finalizacoes-futebol/

## Ligas

- Brasileirão Série A (dados da ESPN)
- Premier League, Championship (2ª divisão inglesa), La Liga, Serie A, Bundesliga, Ligue 1, Liga Portugal, Eredivisie, Pro League (Bélgica) e Süper Lig (dados do [football-data.co.uk](https://www.football-data.co.uk/))

## Como funciona

- `gerar_dados.py` baixa todos os jogos, calcula as médias e gera `data.json` e `index.html` (a partir de `template.html`).
- Uma GitHub Action (`.github/workflows/atualizar.yml`) roda o script todo dia e publica os dados novos sozinha.

Para rodar localmente:

```
python gerar_dados.py           # baixa os dados e gera o site
python gerar_dados.py --build   # só gera o index.html com o data.json atual
```
