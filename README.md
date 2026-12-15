# Due diligence de direitos minerários

Uma área está livre na ANM e sem impedimento legal? Este projeto responde por script, com dados
públicos: cruza a poligonal com os processos minerários (SIGMINE), unidades de conservação,
terras indígenas, cavernas e drenagem, e aponta a norma por trás de cada achado.

O cenário é o da prefeitura de Minas Gerais que regulariza a própria cascalheira pelo registro
de extração. **Não é parecer jurídico.**

Em construção. Inventário das fontes em [`docs/e0-inventario.md`](docs/e0-inventario.md); o núcleo de sobreposição em [`docs/e1.md`](docs/e1.md); as regras em [`docs/e2.md`](docs/e2.md); o relatório em [`docs/e3.md`](docs/e3.md), com um [exemplo em PDF](docs/exemplo/due-diligence-832879-2021.pdf); o estado inteiro em [`docs/e4.md`](docs/e4.md).

## Como rodar
```bash
uv sync
uv run python -m dd.collect   # baixa as fontes para data/raw/ (cerca de 90 MB)
uv run python -m dd.e2        # regras nos 548 registros de extração de MG
uv run python -m dd.report 832879/2021   # relatório em PDF de um processo
uv run python -m dd.e4        # regras territoriais nos 6.155 processos de agregado de MG
uv run pytest
```

## Fontes
SIGMINE (ANM); Cadastro Nacional de Unidades de Conservação (MMA); limites de UCs federais e
CANIE (ICMBio); terras indígenas (FUNAI); Base Cartográfica Contínua 1:250.000 (IBGE). Dados
públicos, citados pela fonte; os brutos não são redistribuídos.
