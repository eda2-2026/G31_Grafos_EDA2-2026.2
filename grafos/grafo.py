"""Grafo com lista de adjacência.

Serve para os dois tipos de grafo do trabalho:
  - dirigido: o fluxo do curso (aresta A -> B = "A é pré-requisito de B");
  - não dirigido e/ou com peso: fica disponível para outras partes do sistema.

No dirigido também guardamos a lista de predecessores. Assim, "quais são os
pré-requisitos de B?" sai em O(grau) sem percorrer o grafo inteiro.
"""


class Metricas:
    """Quanto trabalho um algoritmo fez: vértices visitados e arestas olhadas."""

    def __init__(self):
        self.zerar()

    def zerar(self):
        self.vertices = 0
        self.arestas = 0

    def como_dict(self):
        return {"vertices": self.vertices, "arestas": self.arestas}


class Grafo:
    def __init__(self, dirigido=True):
        self.dirigido = dirigido
        self._adj = {}    # vértice -> {vizinho: peso}
        self._pred = {}   # vértice -> {predecessor: peso} (só no dirigido)
        self.metricas = Metricas()

    # ---- montagem ----

    def adicionar_vertice(self, v):
        if v not in self._adj:
            self._adj[v] = {}
            self._pred[v] = {}

    def adicionar_aresta(self, u, v, peso=1):
        self.adicionar_vertice(u)
        self.adicionar_vertice(v)
        self._adj[u][v] = peso
        if self.dirigido:
            self._pred[v][u] = peso
        else:
            self._adj[v][u] = peso

    def remover_aresta(self, u, v):
        self._adj[u].pop(v, None)
        if self.dirigido:
            self._pred[v].pop(u, None)
        else:
            self._adj[v].pop(u, None)

    # ---- consulta ----

    def __contains__(self, v):
        return v in self._adj

    def __len__(self):
        return len(self._adj)

    def vertices(self):
        return list(self._adj)

    def arestas(self):
        saida, vistas = [], set()
        for u, vizinhos in self._adj.items():
            for v, peso in vizinhos.items():
                if not self.dirigido:
                    if (v, u) in vistas:
                        continue
                    vistas.add((u, v))
                saida.append((u, v, peso))
        return saida

    def qtd_arestas(self):
        total = sum(len(viz) for viz in self._adj.values())
        return total if self.dirigido else total // 2

    def sucessores(self, v):
        return list(self._adj[v])

    def predecessores(self, v):
        if not self.dirigido:
            return list(self._adj[v])
        return list(self._pred[v])

    def peso(self, u, v):
        return self._adj[u][v]

    def grau_saida(self, v):
        return len(self._adj[v])

    def grau_entrada(self, v):
        return len(self._pred[v]) if self.dirigido else len(self._adj[v])

    def subgrafo(self, manter):
        """Grafo só com os vértices de `manter` (e as arestas entre eles)."""
        manter = set(manter)
        novo = Grafo(self.dirigido)
        for v in self._adj:
            if v in manter:
                novo.adicionar_vertice(v)
        for u, v, peso in self.arestas():
            if u in manter and v in manter:
                novo.adicionar_aresta(u, v, peso)
        return novo
