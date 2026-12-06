"""Fluxo de Engenharia de Software (FGA/UnB), para quem entrou depois de 2024/2.

Transcrito do fluxograma oficial: 10 semestres, 235 créditos. Os
pré-requisitos são as setas do fluxograma. Algumas simplificações:
  - Teoria e Prática de Eletrônica Digital 1 são correquisitos no fluxograma
    (seta dupla); aqui as duas só dependem de Álgebra Linear;
  - Estágio e TCC 1 não têm seta: exigem um mínimo de créditos aprovados
    (os números abaixo são uma estimativa nossa, não do regulamento);
  - as optativas são "vagas" de 4 créditos sem pré-requisito.

tipo: comum (amarelo, comum às engenharias), especifica (verde),
      projeto (laranja: PI, estágio e TCC), optativa (magenta), extensao.
"""

CURSO = "Engenharia de Software"
TOTAL_CREDITOS = 235

# código, nome, créditos, semestre do fluxo, tipo, pré-requisitos
DISCIPLINAS = [
    # 1º semestre
    ("MAT0025", "Cálculo 1", 6, 1, "comum", []),
    ("CIC0004", "Algoritmos e Programação de Computadores", 6, 1, "comum", []),
    ("FGA0168", "Desenho Industrial Assistido por Computador", 6, 1, "comum", []),
    ("FGA0302", "Engenharia e Ambiente", 4, 1, "comum", []),
    ("FGA0163", "Introdução à Engenharia", 2, 1, "comum", []),
    # 2º semestre
    ("MAT0026", "Cálculo 2", 6, 2, "comum", ["MAT0025"]),
    ("IFD0171", "Física 1", 4, 2, "comum", []),
    ("IFD0173", "Física 1 Experimental", 2, 2, "comum", []),
    ("MAT0031", "Introdução à Álgebra Linear", 4, 2, "comum", []),
    ("FGA0157", "Probabilidade e Estatística Aplicada à Engenharia", 4, 2, "comum", ["MAT0025"]),
    ("FGA0084", "Desenvolvimento de Software", 4, 2, "optativa", ["CIC0004"]),
    # 3º semestre
    ("FGA0160", "Métodos Numéricos para Engenharia", 4, 3, "comum", ["MAT0026"]),
    ("FGA0133", "Engenharia Econômica", 4, 3, "comum", []),
    ("FGA0164", "Humanidades e Cidadania", 4, 3, "comum", []),
    ("FGA0073", "Teoria de Eletrônica Digital 1", 4, 3, "comum", ["MAT0031"]),
    ("FGA0071", "Prática de Eletrônica Digital 1", 2, 3, "comum", ["MAT0031"]),
    ("FGA0158", "Orientação a Objetos", 4, 3, "especifica", ["CIC0004"]),
    ("FGA0085", "Matemática Discreta 1", 4, 3, "especifica", []),
    # 4º semestre
    ("FGA0307", "Gestão da Produção e Qualidade", 4, 4, "comum", ["FGA0133"]),
    ("FGA0312", "Métodos de Desenvolvimento de Software", 4, 4, "especifica", ["FGA0158"]),
    ("FGA0146", "Estruturas de Dados 1", 4, 4, "especifica", ["CIC0004"]),
    ("FGA0142", "Fundamentos de Arquiteturas de Computadores", 4, 4, "especifica", ["FGA0073", "FGA0071"]),
    ("FGA0108", "Matemática Discreta 2", 4, 4, "especifica", ["FGA0085"]),
    ("FGA0303", "Projeto Integrador de Engenharia 1", 4, 4, "projeto", []),
    # 5º semestre
    ("FGA0173", "Interação Humano Computador", 4, 5, "especifica", ["FGA0312"]),
    ("FGA0313", "Requisitos de Software", 4, 5, "especifica", ["FGA0312"]),
    ("FGA0003", "Compiladores 1", 4, 5, "especifica", ["FGA0146"]),
    ("FGA0170", "Fundamentos de Sistemas Operacionais", 4, 5, "especifica", ["FGA0142"]),
    ("FGA0137", "Sistemas de Banco de Dados 1", 4, 5, "especifica", ["FGA0108"]),
    ("FGA0030", "Estruturas de Dados 2", 4, 5, "especifica", ["FGA0146"]),
    # 6º semestre
    ("FGA0315", "Qualidade de Software 1", 4, 6, "especifica", ["FGA0307", "FGA0173"]),
    ("FGA0314", "Testes de Software", 4, 6, "especifica", ["FGA0313", "FGA0312"]),
    ("FGA0208", "Arquitetura e Desenho de Software", 4, 6, "especifica", ["FGA0313"]),
    ("FGA0211", "Fundamentos de Redes de Computadores", 4, 6, "especifica", ["FGA0170"]),
    ("FGA0060", "Sistemas de Banco de Dados 2", 4, 6, "especifica", ["FGA0137"]),
    ("FGA0124", "Projeto e Análise de Algoritmos", 4, 6, "especifica", ["FGA0146"]),
    # 7º semestre
    ("FGA0242", "Técnicas de Programação em Plataformas Emergentes", 4, 7, "especifica", ["FGA0314", "FGA0208"]),
    ("FGA0210", "Paradigmas de Programação", 4, 7, "especifica", ["FGA0030"]),
    ("FGA0103", "Fundamentos de Sistemas Embarcados", 4, 7, "especifica", ["FGA0170"]),
    ("FGA0244", "Programação para Sistemas Paralelos e Distribuídos", 4, 7, "especifica", ["FGA0211", "FGA0170"]),
    ("OPT01", "Optativa", 4, 7, "optativa", []),
    ("OPT02", "Optativa", 4, 7, "optativa", []),
    # 8º semestre
    ("FGA0316", "Engenharia de Produto de Software", 4, 8, "especifica", ["FGA0242"]),
    ("FGA0317", "Gerência de Configuração e Evolução de Software", 4, 8, "especifica", ["FGA0314"]),
    ("FGA0288", "Estágio Supervisionado", 14, 8, "projeto", []),
    ("OPT03", "Optativa", 4, 8, "optativa", []),
    # 9º semestre
    ("FGA0287", "Trabalho de Conclusão de Curso 1", 4, 9, "projeto", []),
    ("FGA0304", "Projeto Integrador de Engenharia 2", 6, 9, "projeto", ["FGA0303"]),
    ("OPT04", "Optativa", 4, 9, "optativa", []),
    ("OPT05", "Optativa", 4, 9, "optativa", []),
    ("OPT06", "Optativa", 4, 9, "optativa", []),
    # 10º semestre
    ("FGA0290", "Trabalho de Conclusão de Curso 2", 6, 10, "projeto", ["FGA0287"]),
    ("FGA0318", "Atividade de Extensão de Eng. de Software", 3, 10, "extensao", []),
    ("OPT07", "Optativa", 4, 10, "optativa", []),
    ("OPT08", "Optativa", 4, 10, "optativa", []),
]

# disciplinas que, além das setas, pedem um mínimo de créditos aprovados
CREDITOS_MINIMOS = {
    "FGA0288": 140,  # estágio
    "FGA0287": 160,  # TCC 1
}
