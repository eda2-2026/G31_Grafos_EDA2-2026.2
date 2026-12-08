# G31_Grafos_EDA2-2026.2
Repositório dedicado ao Trabalho 4 (Grafos) de Estruturas de Dados 2 do 2º semestre de 2026.

## Alunos
| Matrícula | Nome |
|-----------------------|---------------------|
| 23/2000660 | ANA LUISA VIEIRA NUNES |
| 22/2006113 | JOÃO MARCOS MORAES DE ANDRADE |

## Descrição do projeto

Continuação dos trabalhos [1 (Busca)](https://github.com/eda2-2026/G31_Busca_EDA2-2026.2), [2 (Ordenação)](https://github.com/eda2-2026/G31_Ordenacao_EDA2-2026.2) e [3 (Árvores)](https://github.com/eda2-2026/G31_Arvores_EDA2-2026.2). O **SIGAA Pokémon** simula a matrícula numa universidade com 100 mil alunos, cada um com um Pokémon parceiro. Ele já tinha:
- busca de aluno por matrícula ou CPF;
- processamento da matrícula por prioridade;
- fila de espera dinâmica numa rubro-negra.

Faltava responder a pergunta que todo aluno faz: **"o que eu posso cursar agora e quando eu me formo?"**

### O problema: o fluxo do curso

O fluxo de Engenharia de Software da FGA tem 10 semestres, 55 disciplinas (contando as vagas de optativa) e 235 créditos. Cada seta do fluxograma é um pré-requisito: Cálculo 1 → Cálculo 2 quer dizer "precisa de Cálculo 1 antes de Cálculo 2". Isso é um **grafo dirigido acíclico** (DAG), transcrito em [`curriculo.py`](curriculo.py).

Em cima dele, cada pergunta vira um algoritmo de grafo:

| Pergunta do aluno | Algoritmo | Onde |
|---|---|---|
| "O que eu posso cursar agora?" | Grau de entrada: todos os predecessores aprovados | `Fluxo.liberadas` |
| "Se eu reprovar em X, o que trava?" | **BFS** a partir de X (a distância diz quantos semestres de atraso em cadeia) | `Fluxo.dependentes` |
| "O que eu preciso antes de X?" | **BFS para trás**, pelos predecessores | `Fluxo.requisitos` |
| "Monta meu plano até a formatura" | **Ordenação topológica (Kahn)**, um semestre por vez, com limite de créditos | `Fluxo.planejar` |
| "No mínimo, em quantos semestres eu formo?" | **Caminho mais longo no DAG** (caminho crítico) | `caminho_critico` |
| "Essa seta nova no fluxo pode ser cadastrada?" | **DFS de 3 cores**: aresta para vértice cinza = ciclo | `encontrar_ciclo` |

O fluxo também passou a valer na matrícula: um aluno de Engenharia de Software **não consegue pedir vaga** numa turma sem ter os pré-requisitos ("Falta pré-requisito: Estruturas de Dados 1 (FGA0146)").

### O segundo problema: choque de horários

Cada turma tinha um horário sorteado. Quando duas turmas com aluno em comum caem no mesmo horário, esses alunos têm **choque**. Isso vira um problema de **coloração de grafo**, em [`horarios.py`](horarios.py):
- cada turma é um vértice;
- duas turmas são ligadas quando têm aluno matriculado em comum, e o peso da aresta é quantos alunos elas dividem;
- cada cor é um horário. Turmas ligadas não podem ter a mesma cor, então uma coloração válida é uma grade sem choque, e o número de cores é quantos horários ela usa.

| Pergunta | Algoritmo | Onde |
|---|---|---|
| "Quem tem choque na grade de hoje?" | Arestas cujas pontas estão em horários que se sobrepõem | `GradeHorarios.choques` |
| "Monta uma grade sem choque" | **Welsh-Powell** e **DSatur** | `welsh_powell`, `dsatur` |
| "Dá para usar menos horários?" | **Clique máximo (Bron-Kerbosch)**, o limite de baixo | `clique_maximo` |
| "O meu horário tem choque?" | Pares de turmas do aluno que se sobrepõem, hoje e na grade nova | `GradeHorarios.do_aluno` |

Na aba **Choque de horários** dá para aplicar a grade nova e ver os choques zerarem. Num período novo (outros alunos matriculados), a grade aplicada pode voltar a ter choque.

## Prints

**Fluxo do aluno:** o fluxograma com o que ele já passou (verde), o que pode cursar agora (azul) e o caminho crítico (vermelho). Embaixo ficam o plano semestre a semestre e o caminho crítico.

![Fluxo do aluno](assets/fluxo-aluno.png)

**"E se eu reprovar em Estruturas de Dados 2?":**
- Clicar na disciplina roda a BFS: ela trava Paradigmas (1 passo), e para frente aparecem ED1 e APC.
- Simulando a reprovação, ED2 fica para 2027/1 e Paradigmas para 2027/2. A formatura passa de **2027/1 para 2027/2**.

![Simulação de reprovação](assets/fluxo-reprovar.png)

**Consulta do aluno:** créditos, disciplinas liberadas e formatura prevista, junto com as solicitações de matrícula.

![Consulta do aluno](assets/busca-aluno.png)

## Os algoritmos

O grafo ([`grafos/grafo.py`](grafos/grafo.py)) é uma **lista de adjacência** com dicionários. No dirigido, cada vértice também guarda seus **predecessores**, então "quais os pré-requisitos de X" sai em O(grau). Todos os algoritmos ([`grafos/algoritmos.py`](grafos/algoritmos.py)) contam vértices visitados e arestas olhadas, e a tela mostra esses números.

| Algoritmo | Complexidade | Para quê |
|---|---|---|
| BFS | O(V + E) | O que trava / o que vem antes, com a distância em passos |
| DFS de 3 cores (iterativa) | O(V + E) | Achar ciclo e devolver o ciclo inteiro (A → B → A) |
| Kahn com fila de prioridade | O((V + E) log V) | Ordenação topológica |
| Caminho mais longo no DAG | O(V + E) | Profundidade e altura de cada disciplina, caminho crítico e folga |

**Caminho crítico e folga:** seguindo a ordem topológica, `profundidade[v]` é o maior caminho que termina em v e `altura[v]` é o maior caminho que começa em v. A folga de v é `total - (profundidade + altura - 1)`. Folga 0 quer dizer que atrasar v atrasa a formatura. Do zero, o caminho crítico do curso tem 7 semestres: APC → OO → MDS → Requisitos → Arquitetura → TPPE → Produto de Software.

### O plano até a formatura

[`Fluxo.planejar`](fluxo.py) é o algoritmo de Kahn rodando um semestre por vez:
1. Só o que falta entra no grafo. As disciplinas com grau de entrada 0 estão disponíveis.
2. Escolhe-se o que cabe no limite de créditos do semestre (padrão 28).
3. No fim do semestre, as escolhidas diminuem o grau de entrada dos sucessores. Esses só ficam disponíveis no semestre **seguinte**, porque pré-requisito não pode ser cursado junto.

Escolher o que cabe no semestre é uma **mochila 0/1**. A primeira versão era gulosa (pega na ordem de prioridade o que couber) e às vezes deixava 2 créditos sobrando, sem nada que coubesse. Isso custava um semestre inteiro a mais. A versão final usa **programação dinâmica** O(n × créditos):
- valor = (altura − 1) × 1000 + créditos;
- primeiro entram as disciplinas que seguram cadeias longas, depois o semestre é completado com o máximo de créditos.

Nenhum plano pode ser menor que dois limites inferiores: o **caminho crítico** e o **teto de créditos restantes ÷ limite**. Do zero, a mochila sempre forma exatamente no maior dos dois. Por exemplo, a 28 créditos por semestre: 235 ÷ 28 dá 9 semestres. Os testes conferem isso.

### Coloração: a grade sem choque

Achar o menor número de cores (o número cromático) é NP-difícil. Por isso usamos duas heurísticas gulosas ([`grafos/coloracao.py`](grafos/coloracao.py)) e comparamos com um limite inferior:

| Algoritmo | Complexidade | Como funciona |
|---|---|---|
| Welsh-Powell | O(V² + V·E) | Ordena por grau decrescente e pinta uma cor por vez, varrendo a lista inteira |
| DSatur | O((V + E) log V) | Pinta primeiro o vértice com mais cores diferentes na vizinhança (saturação), com a menor cor livre. O próximo sai de uma heap; entradas velhas são descartadas ao sair |
| Clique máximo (Bron-Kerbosch com pivô) | exponencial no pior caso | k turmas todas ligadas entre si precisam de k horários. Se a heurística usou k cores, achou o ótimo |

- Em 15 períodos simulados, as duas heurísticas usaram sempre o mesmo número de horários (7 ou 8), igual ao tamanho do clique máximo: acharam o ótimo todas as vezes. A diferença está no trabalho: o Welsh-Powell olha cerca de 2,2 vezes mais arestas, porque varre a lista a cada cor nova.
- Onde as duas se separam: no grafo "coroa" (bipartido, com todos os graus iguais), o Welsh-Powell segue a ordem dos nomes e usa n cores. O DSatur acha as 2. O teste `test_dsatur_acerta_bipartido_e_welsh_powell_nao` mostra isso.

**De cor para horário:** cada cor vira um horário da lista `HORARIOS`: os 8 que as turmas já usavam e mais 11 que não se sobrepõem a nenhum. Qualquer atribuição dá uma grade sem choque, então escolhemos (de forma gulosa) a que muda menos turmas de horário: cada cor fica com o horário que mais turmas dela já tinham.

**Matrícula por grade:** antes, cada turma sorteava seus alunos entre os 100 mil, uma independente da outra. Quase ninguém caía em duas turmas (2 alunos em 668 matrículas), então não havia choque a resolver. Agora metade dos pedidos vem de alunos de Engenharia de Software que pedem **a grade inteira** do semestre, ou seja, o 1º semestre do plano deles no fluxo (`grade_do_semestre` em [`app.py`](app.py)). Com isso, turmas do mesmo semestre do fluxo passam a dividir muitos alunos, como na matrícula de verdade.

### O histórico dos alunos

Guardar o histórico de 100 mil alunos no CSV seria pesado. O histórico ([`historico.py`](historico.py)) é gerado na hora com o próprio grafo, sempre igual (a semente é a matrícula):
- a cada semestre que já passou, o aluno se matricula no que o fluxo sugere;
- ele passa em cada disciplina com uma chance que cresce com o IRA;
- quem reprova trava o que depende da disciplina.

### Simplificações

- Teoria e Prática de Eletrônica Digital 1 são correquisitos no fluxograma (seta dupla). Aqui, as duas só dependem de Álgebra Linear.
- Estágio e TCC 1 não têm seta no fluxograma. Aqui eles exigem um mínimo de créditos aprovados (140 e 160, valores estimados por nós).
- As optativas são vagas de 4 créditos sem pré-requisito.
- Alunos de outros cursos pegam as disciplinas da FGA como módulo livre, sem conferir o fluxo.
- Os horários seguem o formato do SIGAA (`24M12` = segunda e quarta, manhã, aulas 1 e 2). Dois horários chocam quando têm algum dia, turno e aula em comum. Só os matriculados contam para o choque; quem está na fila de espera, não.

## Quem fez o quê

| Parte | Quem fez |
|---|---|
| Grafo, BFS, DFS/ciclo, Kahn, caminho crítico ([`grafos/`](grafos)) | João |
| Fluxo do curso, plano com mochila, histórico, página do fluxo | João |
| Choque de horários com coloração de grafo: Welsh-Powell, DSatur, clique máximo ([`grafos/coloracao.py`](grafos/coloracao.py), [`horarios.py`](horarios.py)) | Ana |
| Matrícula por grade, página de choque de horários | Ana |

## Testes

```bash
py -m unittest -v
```

- [`tests/test_grafo.py`](tests/test_grafo.py):
  - BFS;
  - ciclo em DAGs aleatórios com uma aresta de volta (cada passo do ciclo devolvido tem que ser uma aresta);
  - Kahn;
  - caminho mais longo contra força bruta (todos os caminhos).
- [`tests/test_fluxo.py`](tests/test_fluxo.py):
  - totais do fluxograma (235 créditos e o total de cada semestre);
  - recusa de ciclo;
  - planos válidos para alunos sorteados no meio do curso (pré-requisito sempre em semestre anterior, limite de créditos, mínimo de créditos);
  - plano do zero no limite inferior;
  - reprovação no caminho crítico atrasando a formatura;
  - histórico respeitando os pré-requisitos.
- [`tests/test_coloracao.py`](tests/test_coloracao.py):
  - grafos conhecidos (completo, ciclo par e ímpar, sem aresta);
  - coloração sempre válida e com no máximo (maior grau + 1) cores, em grafos aleatórios;
  - nunca menos cores que o número cromático da força bruta;
  - clique máximo contra força bruta;
  - grafo coroa, onde o DSatur acerta e o Welsh-Powell não;
  - formato de horário do SIGAA e lista de horários sem sobreposição;
  - grafo de conflitos, choques e grade de um aluno;
  - matrícula por grade (alunos em várias turmas, sem pedido repetido).
- Os testes dos trabalhos anteriores (árvores e fila de espera) continuam no repositório.

## Como rodar

```bash
pip install -r requirements.txt
py app.py
```

Abra http://127.0.0.1:5000/fluxo. Na primeira execução é gerada uma base com 100 mil alunos em `data/`.
- Digite uma matrícula de Engenharia de Software (ex.: 222006113).
- Clique numa disciplina para ver o que ela trava. Se ela estiver liberada, use **"E se eu reprovar agora?"**.
- Em **Cadastrar pré-requisito**, teste "Cálculo 1 passa a exigir Cálculo 2" para ver o ciclo ser recusado.

Abra http://127.0.0.1:5000/horarios para o choque de horários.
- Alterne entre **Horário atual**, **Welsh-Powell** e **DSatur**. As linhas vermelhas tracejadas são choques.
- Clique numa turma para ver com quais ela divide alunos.
- **Aplicar esta grade** troca os horários das turmas. **Sortear horários** volta ao sorteio.
- Em **Grade de um aluno**, clique num dos alunos com choque.
- Se a base em `data/` é de antes da matrícula por grade, quase ninguém está em duas turmas. Clique em **Simular novo período**.

## Estrutura

```
grafos/         grafo (lista de adjacência) e algoritmos: BFS, DFS/ciclo, Kahn, caminho crítico,
                coloração (Welsh-Powell, DSatur) e clique máximo
curriculo.py    fluxo de Engenharia de Software transcrito do fluxograma
fluxo.py        perguntas do aluno em cima do grafo + plano até a formatura (Kahn + mochila)
horarios.py     grafo de conflitos das turmas, choques e grade nova por coloração
historico.py    histórico simulado dos alunos do curso
fila.py         fila de espera da turma (rubro-negra, trabalho 3)
arvores/        BST, AVL e rubro-negra (trabalho 3)
matricula.py    processamento do período de matrícula (trabalho 2)
ordenacao.py    merge, radix, insertion, quick e heap sort (trabalho 2)
busca.py        kindex + hash (trabalho 1)
dados.py        geração e leitura dos CSVs
app.py          servidor Flask + API
templates/      páginas
tests/          testes
```

## Vídeo

[Apresentação no YouTube](https://youtu.be/VIlq1dBoTIc) (4 min): primeiro o João mostra o fluxo do curso, depois a Ana mostra o choque de horários.
