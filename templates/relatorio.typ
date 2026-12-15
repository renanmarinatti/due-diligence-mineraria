// Relatório de due diligence de uma área para mineração. Gerado por script (dd.report):
// os dados vêm de dados.json e o mapa de mapa.png, na mesma pasta.
#let d = json("dados.json")

#set document(title: "Due diligence " + d.processo)
#set page(
  paper: "a4",
  margin: (x: 2cm, top: 2cm, bottom: 2.2cm),
  footer: context [
    #set text(7.5pt, fill: luma(110))
    Due diligence #d.processo · gerado em #d.gerado_em por script#if d.versao != "" [ (versão #d.versao)] · não é parecer jurídico
    #h(1fr) #counter(page).display("1 de 1", both: true)
  ],
)
#set text(lang: "pt", size: 9.5pt)
#set par(justify: false, leading: 0.55em)
#show heading.where(level: 1): set text(15pt)
#show heading.where(level: 2): set text(11pt)
#show heading.where(level: 2): it => block(above: 1.1em, below: 0.6em, it)

#let cores = (
  "Impedimento": rgb("#c0392b"),
  "Condicionante": rgb("#d35400"),
  "Indicação": rgb("#2471a3"),
  "Informação": rgb("#566573"),
  "Só borda": rgb("#7f8c8d"),
  "Sem achado": rgb("#1e8449"),
)
#let selo(classe) = box(
  fill: cores.at(classe).lighten(85%),
  stroke: 0.6pt + cores.at(classe),
  inset: (x: 5pt, y: 2.5pt),
  radius: 2pt,
  text(fill: cores.at(classe).darken(20%), weight: "bold", classe),
)

= Due diligence de área para mineração

#block(fill: luma(245), inset: 8pt, radius: 3pt, width: 100%)[
  #set text(8.5pt)
  *Não é parecer jurídico.* Este relatório cruza a área com camadas públicas e aponta a norma
  que torna cada achado relevante. A conclusão é de quem assina o parecer. Camada que não
  existe ou não foi consultada aparece como _não verificado_, nunca como área livre.
]

#grid(
  columns: (1fr, 1fr),
  gutter: 10pt,
  [
    #set text(9pt)
    #table(
      columns: (2.3cm, 1fr),
      stroke: none,
      inset: (x: 0pt, y: 3pt),
      [*Processo*], [#d.processo],
      [*Fase*], [#lower(d.fase)],
      [*Substância*], [#lower(d.substancia)],
      [*Área*], [#d.area_ha ha (no elipsoide)],
    )
  ],
  align(right + horizon)[
    #text(8pt, fill: luma(90))[Veredito] \
    #text(13pt, selo(d.veredito))
  ],
)

== Achados

#if d.achados.len() == 0 [
  Nenhum achado nas camadas consultadas.
] else [
  #table(
    columns: (auto, 1.25fr, 1.6fr),
    stroke: (x, y) => if y > 0 { (top: 0.4pt + luma(210)) },
    inset: (x: 4pt, y: 5pt),
    table.header([*Classe*], [*Achado*], [*Por quê, e a norma*]),
    ..d.achados.map(a => (
      selo(a.classe),
      [*#a.camada* \ #text(8.5pt)[#a.achado] \ #text(8.5pt, fill: luma(90))[#a.onde]],
      [
        #text(8.5pt)[#a.motivo]
        #if a.norma != "" [ \ #text(8pt, fill: luma(80), style: "italic")[#a.norma]]
        #if a.conferir [ \ #text(7.5pt, fill: rgb("#d35400"))[norma a conferir na fonte]]
      ],
    )).flatten(),
  )
]

#if d.bordas > 0 [
  #text(8.5pt)[
    Mais #d.bordas sobreposição(ões) de borda, mais finas que a incerteza das camadas, não
    contadas como interferência.
  ]
]

== Como foi medido

#set text(8.5pt)
- Distâncias e sobreposições no UTM da zona da área, em SIRGAS 2000; área no elipsoide, como a
  ANM registra.
- Sobreposição é *borda* quando a largura média da faixa sobreposta é menor que a incerteza da
  camada: #d.tolerancias.direitos_minerarios m entre processos da ANM,
  #d.tolerancias.ucs m para unidade de conservação e terra indígena.
- O veredito é a classe mais grave entre os achados: impedimento, condicionante, indicação,
  informação, só borda, sem achado.

== Não verificado

#for item in d.nao_verificado [- #item \ ]

#pagebreak()

== Mapa

#figure(image("mapa.png", width: 100%))

== Fontes

#table(
  columns: (1fr, auto),
  stroke: (x, y) => if y > 0 { (top: 0.4pt + luma(210)) },
  inset: (x: 4pt, y: 4pt),
  table.header([*Camada*], [*Consultada em*]),
  ..d.fontes.map(f => ([#f.fonte], [#f.data])).flatten(),
)
