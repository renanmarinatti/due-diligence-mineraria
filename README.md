# Due diligence de direitos minerários

**Uma área está livre na ANM e sem impedimento legal? E, nos processos de agregado de Minas
Gerais, onde estão os conflitos?**

**Selo de proveniência:** dados públicos reais da ANM (SIGMINE), do MMA (CNUC), do ICMBio (UCs
federais e CANIE), da FUNAI e do IBGE (BC250), consultados em dezembro de 2026. Nada é
sintético. Projeto pessoal. **Não é parecer jurídico:** o relatório aponta a sobreposição e a
norma; a conclusão é de quem assina.

## O que faz
Para uma poligonal ou um processo do SIGMINE, um comando cruza a área com os outros processos
minerários, as unidades de conservação, as terras indígenas, as cavernas e a drenagem, aplica
regras com a norma de cada achado e gera um relatório em PDF com mapa. O relatório diz também o
que **não** verificou.

Exemplo: [`docs/exemplo/due-diligence-832879-2021.pdf`](docs/exemplo/due-diligence-832879-2021.pdf),
um requerimento de cascalho de prefeitura inteiro dentro de um requerimento de lavra de bauxita
de 1980, com um rio a 45 m.

## Resultado no estado
6.155 processos de agregado de MG: 548 de registro de extração e 5.607 de licenciamento.

| Veredito (classe mais grave) | Licenciamento | Registro de extração |
|---|---:|---:|
| Livre | 461 | 185 |
| Só borda | 533 | 99 |
| Informação | 178 | 41 |
| Indicação (possível APP) | 2.990 | 96 |
| Condicionante | 1.392 | 126 |
| **Impedimento** | **53** | **1** |

- **33 dos 54 impedimentos estão no Parque Nacional da Serra da Canastra**, todos de 1981 a 1988,
  num parque de 1972 que nunca foi todo regularizado. Os 54 foram conferidos um a um.
- **A fase muda a pergunta:** 5 dos 6 licenciamentos em terra indígena estão em terra delimitada;
  em 9 dos 48 impedimentos por UC, o processo é anterior à UC.
- **O licenciamento é rio:** 71% têm rio a até 80 m, e 2.617 de areia têm o rio dentro da área.
- **Prioridade:** título mais novo sobre um processo é informação, não ônus; a regra mudou 611
  vereditos.

![Veredito por regime](docs/figuras/e5_veredito.png)

![Os processos dentro da Serra da Canastra](docs/figuras/e5_canastra.png)

## Leia
| Etapa | Documento |
|---|---|
| Fontes e viabilidade | [docs/e0-inventario.md](docs/e0-inventario.md) |
| Núcleo de sobreposição | [docs/e1.md](docs/e1.md) |
| Regras, limiar de borda e área geodésica | [docs/e2.md](docs/e2.md) |
| Relatório e mapa | [docs/e3.md](docs/e3.md) |
| O estado inteiro e a prioridade entre títulos | [docs/e4.md](docs/e4.md) |
| As regras, com a norma | [config/regras.yaml](config/regras.yaml) |

O texto completo, em português e inglês, está no
[estudo de caso](https://renanmarinatti.com.br/pt/casos/due-diligence-mineraria).

## Como reproduzir
Precisa de [uv](https://docs.astral.sh/uv/). Os arquivos brutos não ficam aqui: a coleta baixa
da fonte (cerca de 170 MB) e grava o manifesto com os hashes. A coleta vai em lotes e, se cair,
retoma de onde parou.

```bash
uv sync
uv run python -m dd.collect               # baixa as fontes para data/raw/
uv run python -m dd.e2                    # regras nos 548 registros de extração
uv run python -m dd.report 832879/2021    # relatório em PDF de um processo (ou area.geojson)
uv run python -m dd.e4                    # regras nos 6.155 processos de agregado de MG
uv run python -m dd.e5                    # figuras
uv run pytest
```

## Fontes
Processos minerários: ANM, SIGMINE. Unidades de conservação: CNUC (MMA, agosto de 2025) e
limites das UCs federais (ICMBio). Terras indígenas: FUNAI. Cavernas: CANIE (ICMBio/CECAV, maio
de 2026). Drenagem: Base Cartográfica Contínua 1:250.000 (IBGE, 2023). Dados públicos, citados
pela fonte; os brutos não são redistribuídos.

Licença do código: ver [LICENSE](LICENSE).
