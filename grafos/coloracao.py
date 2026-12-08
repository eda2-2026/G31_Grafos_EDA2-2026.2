"""Coloração de grafo: dois vértices vizinhos nunca ficam com a mesma cor.

No sistema, cada turma é um vértice e duas turmas são vizinhas quando têm
aluno em comum. Cada cor é um horário, então colorir o grafo é montar uma
grade sem choque, e o número de cores é quantos horários diferentes ela usa.

Achar o MENOR número de cores (o número cromático) é NP-difícil. Por isso
usamos duas heurísticas gulosas e comparamos com um limite inferior:
  - Welsh-Powell: ordena pelo grau (quem tem mais vizinhos vai primeiro) e
    pinta uma cor por vez, varrendo a lista;
  - DSatur: a cada passo pinta o vértice mais "apertado" (com mais cores
    diferentes na vizinhança), com a menor cor que ele aceita;
  - clique máximo (Bron-Kerbosch): k vértices todos vizinhos entre si
    precisam de k cores diferentes, então nenhuma coloração usa menos que
    isso. Se a heurística usou exatamente k cores, ela achou o ótimo.

Todos contam vértices visitados e arestas olhadas em `grafo.metricas`.
"""

import heapq


def welsh_powell(grafo, chave=str):
    """Devolve {vértice: cor}, com cores 0, 1, 2, ...

    Ordena os vértices por grau decrescente (desempate pela `chave`). Para
    cada cor nova, varre a lista e pinta todo vértice ainda sem cor que não
    tem vizinho com essa cor. Repete até não sobrar vértice sem cor.
    O(V² + V·E) no pior caso: cada cor varre a lista inteira."""
    m = grafo.metricas
    ordem = sorted(grafo.vertices(), key=lambda v: (-grafo.grau_saida(v), chave(v)))
    cor = {}
    atual = 0
    while len(cor) < len(ordem):
        nesta_cor = set()
        for v in ordem:
            if v in cor:
                continue
            m.vertices += 1
            livre = True
            for u in grafo.sucessores(v):
                m.arestas += 1
                if u in nesta_cor:
                    livre = False
                    break
            if livre:
                cor[v] = atual
                nesta_cor.add(v)
        atual += 1
    return cor


def dsatur(grafo, chave=str):
    """Devolve {vértice: cor}, com cores 0, 1, 2, ...

    Saturação de v = quantas cores diferentes já aparecem nos vizinhos de v.
    A cada passo pinta o vértice sem cor de MAIOR saturação (desempate: maior
    grau, depois a `chave`) com a menor cor que nenhum vizinho usa.

    O "próximo vértice" sai de uma heap de prioridade. Quando a saturação de
    um vértice sobe, entra uma entrada nova na heap e a velha fica lá; ao
    sair da heap, a entrada velha é reconhecida (saturação não bate ou o
    vértice já tem cor) e descartada. O((V + E) log V)."""
    m = grafo.metricas
    cor = {}
    cores_vizinhas = {v: set() for v in grafo.vertices()}
    grau = {v: grafo.grau_saida(v) for v in grafo.vertices()}
    heap = [(0, -grau[v], chave(v), v) for v in grafo.vertices()]
    heapq.heapify(heap)
    while heap:
        menos_saturacao, _, _, v = heapq.heappop(heap)
        if v in cor or -menos_saturacao != len(cores_vizinhas[v]):
            continue  # entrada velha
        m.vertices += 1
        c = 0
        while c in cores_vizinhas[v]:
            c += 1
        cor[v] = c
        for u in grafo.sucessores(v):
            m.arestas += 1
            if u not in cor and c not in cores_vizinhas[u]:
                cores_vizinhas[u].add(c)
                heapq.heappush(heap, (-len(cores_vizinhas[u]), -grau[u], chave(u), u))
    return cor


def clique_maximo(grafo, chave=str):
    """Maior conjunto de vértices todos vizinhos entre si (Bron-Kerbosch com
    pivô). Exponencial no pior caso, mas o pivô e a poda ("nem pegando todos
    os candidatos passa o melhor") deixam rápido em grafos pequenos.

    R = clique sendo montado, P = quem ainda pode entrar, X = quem já foi
    testado (evita achar o mesmo clique de novo)."""
    m = grafo.metricas
    vizinhos = {v: set(grafo.sucessores(v)) for v in grafo.vertices()}
    melhor = []

    def expandir(r, p, x):
        nonlocal melhor
        m.vertices += 1
        if not p and not x:
            if len(r) > len(melhor):
                melhor = r
            return
        if len(r) + len(p) <= len(melhor):
            return
        # o pivô é quem tem mais vizinhos em P: os vizinhos dele não precisam
        # ser testados agora (vão aparecer em algum clique junto com ele)
        pivo = max(sorted(p | x, key=chave), key=lambda u: len(p & vizinhos[u]))
        for v in sorted(p - vizinhos[pivo], key=chave):
            m.arestas += len(vizinhos[v])
            expandir(r + [v], p & vizinhos[v], x & vizinhos[v])
            p.discard(v)
            x.add(v)

    expandir([], set(vizinhos), set())
    return sorted(melhor, key=chave)


def qtd_cores(cor):
    return len(set(cor.values()))


def eh_valida(grafo, cor):
    """Todo vértice tem cor e nenhuma aresta liga duas pontas da mesma cor."""
    return (all(v in cor for v in grafo.vertices())
            and all(cor[u] != cor[v] for u, v, _ in grafo.arestas()))
