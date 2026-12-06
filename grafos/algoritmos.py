"""Algoritmos de grafo usados pelo fluxo do curso.

Todos contam vértices visitados e arestas olhadas em `grafo.metricas`, para
a tela mostrar quanto cada consulta custou.
"""

import heapq
from collections import deque

BRANCO, CINZA, PRETO = 0, 1, 2


def bfs(grafo, origens, vizinhos=None):
    """Busca em largura a partir de uma ou mais origens.

    Devolve {vértice: distância} de tudo que é alcançável (a origem tem
    distância 0). `vizinhos` troca a direção: com grafo.predecessores a busca
    anda "para trás" (de uma disciplina até os pré-requisitos dela)."""
    vizinhos = vizinhos or grafo.sucessores
    m = grafo.metricas
    if not isinstance(origens, (list, tuple, set)):
        origens = [origens]
    dist = {}
    fila = deque()
    for o in origens:
        if o not in dist:
            dist[o] = 0
            fila.append(o)
    while fila:
        u = fila.popleft()
        m.vertices += 1
        for v in vizinhos(u):
            m.arestas += 1
            if v not in dist:
                dist[v] = dist[u] + 1
                fila.append(v)
    return dist


def encontrar_ciclo(grafo):
    """DFS com 3 cores. Uma aresta para um vértice CINZA (ainda na pilha)
    fecha um ciclo. Devolve a lista de vértices do ciclo, ou None.

    A DFS é iterativa (pilha explícita), então não depende do limite de
    recursão do Python."""
    m = grafo.metricas
    cor = {v: BRANCO for v in grafo.vertices()}
    pai = {}
    for inicio in grafo.vertices():
        if cor[inicio] != BRANCO:
            continue
        cor[inicio] = CINZA
        m.vertices += 1
        pilha = [(inicio, iter(grafo.sucessores(inicio)))]
        while pilha:
            u, filhos = pilha[-1]
            avancou = False
            for v in filhos:
                m.arestas += 1
                if cor[v] == CINZA:
                    # volta pelo caminho de pais de u até v
                    ciclo = [u]
                    while ciclo[-1] != v:
                        ciclo.append(pai[ciclo[-1]])
                    ciclo.reverse()
                    return ciclo + [v]
                if cor[v] == BRANCO:
                    cor[v] = CINZA
                    pai[v] = u
                    m.vertices += 1
                    pilha.append((v, iter(grafo.sucessores(v))))
                    avancou = True
                    break
            if not avancou:
                cor[u] = PRETO
                pilha.pop()
    return None


def ordenacao_topologica(grafo, chave=None):
    """Algoritmo de Kahn: começa pelos vértices sem predecessor e, a cada
    vértice retirado, diminui o grau de entrada dos sucessores.

    `chave` desempata quem sai primeiro entre os disponíveis (sem ela, sai
    na ordem em que ficaram disponíveis). Levanta ValueError se sobrar
    vértice: é sinal de ciclo."""
    m = grafo.metricas
    grau = {v: grafo.grau_entrada(v) for v in grafo.vertices()}
    chave = chave or (lambda v: 0)
    contador = 0  # mantém a ordem de chegada entre chaves iguais
    prontos = []
    for v in grafo.vertices():
        if grau[v] == 0:
            heapq.heappush(prontos, (chave(v), contador, v))
            contador += 1
    ordem = []
    while prontos:
        _, _, u = heapq.heappop(prontos)
        m.vertices += 1
        ordem.append(u)
        for v in grafo.sucessores(u):
            m.arestas += 1
            grau[v] -= 1
            if grau[v] == 0:
                heapq.heappush(prontos, (chave(v), contador, v))
                contador += 1
    if len(ordem) != len(grafo):
        raise ValueError("O grafo tem ciclo: não existe ordenação topológica.")
    return ordem


def caminhos_mais_longos(grafo, ordem=None):
    """Num DAG, o caminho mais longo sai em O(V + E) seguindo a ordem
    topológica (em grafo com ciclo esse problema é NP-difícil).

    Conta vértices, não arestas: uma disciplina sozinha vale 1 (1 semestre).
    Devolve (profundidade, altura):
      profundidade[v] = maior caminho que TERMINA em v (quantos semestres,
                        no mínimo, até poder cursar v, contando o de v);
      altura[v]       = maior caminho que COMEÇA em v (quantos semestres v
                        ainda segura na frente dela, contando o de v)."""
    ordem = ordem or ordenacao_topologica(grafo)
    m = grafo.metricas
    profundidade = {}
    for v in ordem:
        m.vertices += 1
        preds = grafo.predecessores(v)
        m.arestas += len(preds)
        profundidade[v] = 1 + max((profundidade[p] for p in preds), default=0)
    altura = {}
    for v in reversed(ordem):
        m.vertices += 1
        sucs = grafo.sucessores(v)
        m.arestas += len(sucs)
        altura[v] = 1 + max((altura[s] for s in sucs), default=0)
    return profundidade, altura


def caminho_critico(grafo, ordem=None):
    """O maior caminho do DAG, vértice a vértice, e a folga de cada vértice.

    Folga 0 = está num caminho mais longo: atrasar esse vértice atrasa o fim.
    Devolve (caminho, folga)."""
    profundidade, altura = caminhos_mais_longos(grafo, ordem)
    if not profundidade:
        return [], {}
    total = max(altura.values())
    folga = {v: total - (profundidade[v] + altura[v] - 1) for v in profundidade}
    # começa numa fonte de altura máxima e segue sempre por um sucessor crítico
    atual = min((v for v in altura if altura[v] == total and not grafo.predecessores(v)),
                key=str)
    caminho = [atual]
    while altura[atual] > 1:
        atual = min((s for s in grafo.sucessores(atual) if altura[s] == altura[atual] - 1),
                    key=str)
        caminho.append(atual)
    return caminho, folga
