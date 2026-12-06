import itertools
import random
import unittest

from grafos import (Grafo, bfs, caminho_critico, caminhos_mais_longos, encontrar_ciclo,
                    ordenacao_topologica)


def dag_aleatorio(rng, n, chance=0.25):
    """Só cria aresta i -> j com i < j, então nunca tem ciclo."""
    g = Grafo()
    for i in range(n):
        g.adicionar_vertice(i)
    for i, j in itertools.combinations(range(n), 2):
        if rng.random() < chance:
            g.adicionar_aresta(i, j)
    return g


def todos_os_caminhos(g, v):
    """Força bruta: todos os caminhos que começam em v."""
    caminhos = [[v]]
    for s in g.sucessores(v):
        caminhos += [[v] + c for c in todos_os_caminhos(g, s)]
    return caminhos


class TestGrafo(unittest.TestCase):
    def test_dirigido_guarda_predecessores(self):
        """No grafo dirigido, a aresta aparece como sucessor de um lado e predecessor do outro."""
        g = Grafo()
        g.adicionar_aresta("CALC1", "CALC2")
        g.adicionar_aresta("CALC2", "METNUM")
        self.assertEqual(g.sucessores("CALC1"), ["CALC2"])
        self.assertEqual(g.predecessores("CALC2"), ["CALC1"])
        self.assertEqual(g.grau_entrada("CALC1"), 0)
        self.assertEqual(g.qtd_arestas(), 2)

    def test_nao_dirigido(self):
        """No não dirigido, a aresta vale para os dois lados e conta uma vez só."""
        g = Grafo(dirigido=False)
        g.adicionar_aresta("UAC", "UED", 7)
        self.assertEqual(g.sucessores("UED"), ["UAC"])
        self.assertEqual(g.peso("UED", "UAC"), 7)
        self.assertEqual(g.qtd_arestas(), 1)
        self.assertEqual(len(g.arestas()), 1)

    def test_subgrafo(self):
        """O subgrafo mantém só os vértices pedidos e as arestas entre eles."""
        g = Grafo()
        g.adicionar_aresta(1, 2)
        g.adicionar_aresta(2, 3)
        sub = g.subgrafo([2, 3])
        self.assertEqual(sorted(sub.vertices()), [2, 3])
        self.assertEqual(sub.grau_entrada(2), 0)


class TestBfs(unittest.TestCase):
    def test_distancias(self):
        """A BFS devolve a menor quantidade de arestas até cada vértice alcançável."""
        g = Grafo()
        for u, v in [("a", "b"), ("b", "c"), ("a", "c"), ("c", "d"), ("x", "a")]:
            g.adicionar_aresta(u, v)
        self.assertEqual(bfs(g, "a"), {"a": 0, "b": 1, "c": 1, "d": 2})

    def test_para_tras(self):
        """Com predecessores, a BFS acha tudo que vem antes (os pré-requisitos)."""
        g = Grafo()
        for u, v in [("a", "b"), ("b", "c"), ("x", "c")]:
            g.adicionar_aresta(u, v)
        self.assertEqual(set(bfs(g, "c", g.predecessores)), {"a", "b", "c", "x"})


class TestCiclo(unittest.TestCase):
    def test_sem_ciclo(self):
        """Em DAGs aleatórios a DFS não acha ciclo nenhum."""
        rng = random.Random(1)
        for _ in range(50):
            self.assertIsNone(encontrar_ciclo(dag_aleatorio(rng, 15)))

    def test_acha_o_ciclo(self):
        """Com uma aresta de volta, a DFS devolve um ciclo de verdade (cada passo é uma aresta)."""
        rng = random.Random(2)
        for _ in range(50):
            g = dag_aleatorio(rng, 12, 0.3)
            caminho = [0]
            while g.sucessores(caminho[-1]):
                caminho.append(rng.choice(g.sucessores(caminho[-1])))
            if len(caminho) < 2:
                continue
            g.adicionar_aresta(caminho[-1], caminho[0])  # fecha o ciclo
            ciclo = encontrar_ciclo(g)
            self.assertIsNotNone(ciclo)
            self.assertEqual(ciclo[0], ciclo[-1])
            for u, v in zip(ciclo, ciclo[1:]):
                self.assertIn(v, g.sucessores(u))

    def test_laco(self):
        """Uma disciplina que exige ela mesma também é ciclo."""
        g = Grafo()
        g.adicionar_aresta("A", "A")
        self.assertEqual(encontrar_ciclo(g), ["A", "A"])


class TestTopologica(unittest.TestCase):
    def test_respeita_arestas(self):
        """Na ordem de Kahn, todo vértice aparece antes dos seus sucessores."""
        rng = random.Random(3)
        for _ in range(50):
            g = dag_aleatorio(rng, 20)
            ordem = ordenacao_topologica(g, chave=lambda v: -v)
            self.assertEqual(sorted(ordem), list(range(20)))
            pos = {v: i for i, v in enumerate(ordem)}
            for u, v, _ in g.arestas():
                self.assertLess(pos[u], pos[v])

    def test_ciclo_levanta_erro(self):
        """Se sobra vértice com grau de entrada, é ciclo: não tem ordem topológica."""
        g = Grafo()
        g.adicionar_aresta(1, 2)
        g.adicionar_aresta(2, 1)
        with self.assertRaises(ValueError):
            ordenacao_topologica(g)


class TestCaminhoMaisLongo(unittest.TestCase):
    def test_contra_forca_bruta(self):
        """A altura de cada vértice bate com o maior caminho achado testando todos."""
        rng = random.Random(4)
        for _ in range(30):
            g = dag_aleatorio(rng, 10, 0.35)
            profundidade, altura = caminhos_mais_longos(g)
            for v in g.vertices():
                self.assertEqual(altura[v], max(len(c) for c in todos_os_caminhos(g, v)))
            for v in g.vertices():
                # profundidade = maior caminho que termina em v
                esperado = max(len(c) for u in g.vertices()
                               for c in todos_os_caminhos(g, u) if c[-1] == v)
                self.assertEqual(profundidade[v], esperado)

    def test_caminho_critico(self):
        """O caminho crítico é um caminho válido, tem o tamanho máximo e só passa por folga 0."""
        rng = random.Random(5)
        for _ in range(30):
            g = dag_aleatorio(rng, 12, 0.3)
            caminho, folga = caminho_critico(g)
            maior = max(len(c) for v in g.vertices() for c in todos_os_caminhos(g, v))
            self.assertEqual(len(caminho), maior)
            for u, v in zip(caminho, caminho[1:]):
                self.assertIn(v, g.sucessores(u))
            self.assertTrue(all(folga[v] == 0 for v in caminho))
            self.assertTrue(all(f >= 0 for f in folga.values()))


if __name__ == "__main__":
    unittest.main()
