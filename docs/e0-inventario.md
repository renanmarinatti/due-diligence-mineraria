# E0 — Inventário das fontes

Coleta de 15/12/2026, por `uv run python -m dd.collect`. Fonte, data, tamanho e SHA-256 de cada
arquivo em `data/raw/manifesto.csv`; 88 MB no total. Coordenadas em SIRGAS 2000 (EPSG:4674).

## O cenário
A demanda pública de serviço de mineração mais comum no PNCP é municipal: a prefeitura que
regulariza a própria cascalheira. Em Minas Gerais, os editais que citam o processo apontam para
o **registro de extração**, o regime do órgão público que extrai substância de uso imediato na
construção civil para obra que ele mesmo executa, sem vender (Decreto 9.406/2018, art. 13,
parágrafo único, I). Os processos são a população da pergunta 2 do case.

## O que veio
| Arquivo | Feições | O que é |
|---|---:|---|
| `sigmine_mg_registro_extracao.geojson` | 548 | Registros de extração em MG: 226 concedidos e 322 requeridos |
| `sigmine_mg_licenciamento.geojson` | 5.772 | Licenciamentos em MG (3.412 e 2.360 requerimentos), de 5.607 processos |
| `sigmine_mg_vizinhos.geojson` | 1.847 | Todo processo da ANM a até cerca de 1 km de um registro de extração |
| `shp_cnuc_2025_08.zip` | 3.122 | UCs das três esferas no país; 339 em MG |
| `icmbio_ucs_federais_mg.geojson` | 65 | Limites oficiais das UCs federais no retângulo de MG |
| `funai_terras_indigenas_mg.geojson` | 28 | Terras indígenas no retângulo de MG; 16 com MG na lista de estados |
| `canie_cavernas_mg.geojson` | 16.101 | Cavernas do CANIE no retângulo; 14.981 em MG |
| `ibge_bc250_drenagem.geojson` | 1.619 | Trechos de drenagem 1:250.000 em volta dos registros de extração |
| `ibge_bc250_massa_dagua.geojson` | 32 | Massas d'água 1:250.000 em volta dos registros de extração |

## O que os dados mostram
- **Registro de extração é cascalho de prefeitura:** 454 de 548 são cascalho, 48 areia, 25
  saibro e 19 rocha (gnaisse, granito, basalto). Mediana de 4,1 ha; só um passa de 5 ha (10,4 ha).
  O limite de área está na resolução da ANM, ainda a conferir.
- **Um processo pode ter mais de um polígono:** no licenciamento, 5.772 polígonos para 5.607
  processos. A unidade da análise é o processo, com a união dos polígonos.
- **Geometrias:** nenhuma inválida nos registros de extração; 2 no licenciamento.
- **UCs em MG (CNUC):** 339, sendo 179 estaduais, 94 federais e 66 municipais; 125 de proteção
  integral. 165 são RPPN. A camada do ICMBio traz 65 federais no retângulo; o CNUC conta 94
  federais em MG porque inclui as RPPN federais.
- **O CANIE não traz a relevância da caverna**, só o nível de validação do registro (nível 1 em
  11.852). A regra de caverna não pode dizer "impedimento"; diz "condicionante: caverna a menos
  de 250 m, relevância a definir em estudo".
- **Drenagem em 1:250.000:** a base de 1:100.000 do IBGE não cobre MG (só ES, GO/DF, AL, SE,
  RS e AC). Em 1:250.000, a posição do rio tem incerteza da ordem de 100 m, maior que a faixa de
  APP de 30 m. A APP aqui é indicação, não medida.

## Armadilhas dos serviços
- **ArcGIS da ANM com recorte espacial:** a contagem e a paginação erram (a mesma feição duas
  vezes, ou feições a menos que a própria contagem). A coleta pede os OBJECTID que tocam o
  retângulo e depois as feições por ID, sem filtro espacial, e confere o conjunto.
- **FUNAI:** o servidor não envia o certificado intermediário (o Python usa o repositório do
  sistema, por `truststore`, com a verificação ligada), recusa a contagem e recusa `startIndex`
  no WFS 1.0.0 (vem um pedido só).
- **ICMBio e IBGE:** o retângulo só funciona em EPSG:4674, longitude primeiro, no WFS 1.1.0.
- **CNUC:** o arquivo é UTF-8, mas um campo foi cortado no meio de um caractere acentuado; a
  leitura decodifica campo a campo e troca só o caractere quebrado.
- **GeoServer devolve erro de parâmetro com status 200**, em XML; a coleta trata resposta que
  não é JSON como erro.

## Critério de parada
Passa. Há SIGMINE com fase e substância, terra indígena e UC das três esferas. O que falta, e o
relatório vai dizer: relevância das cavernas e drenagem em escala fina.
