import itertools
import random
import unittest
from collections import Counter

import dados
import horarios
from grafos import Grafo, clique_maximo, dsatur, eh_valida, qtd_cores, welsh_powell
from horarios import GradeHorarios, blocos, chocam, descrever

ALGORITMOS = {"welsh_powell": welsh_powell, "dsatur": dsatur}


def grafo_aleatorio(rng, n, chance):
    g = Grafo(dirigido=False)
    for i in range(n):
        g.adicionar_vertice(i)
    for i, j in itertools.combinations(range(n), 2):
        if rng.random() < chance:
            g.adicionar_aresta(i, j)
    return g


def completo(n):
    g = Grafo(dirigido=False)
    for i, j in itertools.combinations(range(n), 2):
        g.adicionar_aresta(i, j)
    return g


def ciclo(n):
    g = Grafo(dirigido=False)
    for i in range(n):
        g.adicionar_aresta(i, (i + 1) % n)
    return g


def coroa(n):
    """Bipartido (2 cores bastam): 'ia' liga em 'jb' para todo i != j. Os nomes
    intercalam a ordem (1a, 1b, 2a, 2b...), o pior caso de um guloso."""
    g = Grafo(dirigido=False)
    for i, j in itertools.permutations(range(1, n + 1), 2):
        g.adicionar_aresta(f"{i}a", f"{j}b")
    return g


def cromatico_forca_bruta(g):
    """Testa k = 1, 2, ... cores em todas as atribuições possíveis."""
    vertices = g.vertices()
    if not vertices:
        return 0
    for k in range(1, len(vertices) + 1):
        for cores in itertools.product(range(k), repeat=len(vertices)):
            cor = dict(zip(vertices, cores))
            if eh_valida(g, cor):
                return k
    return len(vertices)


def clique_forca_bruta(g):
    vertices = g.vertices()
    for k in range(len(vertices), 0, -1):
        for grupo in itertools.combinations(vertices, k):
            if all(v in g.sucessores(u) for u, v in itertools.combinations(grupo, 2)):
                return k
    return 0


class TestColoracao(unittest.TestCase):
    def test_grafos_conhecidos(self):
        """Completo precisa de n cores, ciclo par de 2, ciclo ímpar de 3, sem aresta de 1."""
        for nome, f in ALGORITMOS.items():
            with self.subTest(algoritmo=nome):
                self.assertEqual(qtd_cores(f(completo(6))), 6)
                self.assertEqual(qtd_cores(f(ciclo(8))), 2)
                self.assertEqual(qtd_cores(f(ciclo(7))), 3)
                g = Grafo(dirigido=False)
                for v in "ABCD":
                    g.adicionar_vertice(v)
                self.assertEqual(f(g), {v: 0 for v in "ABCD"})
                self.assertEqual(f(Grafo(dirigido=False)), {})

    def test_sempre_valida_e_no_maximo_grau_mais_um(self):
        """Em grafos aleatórios, nenhuma aresta fica com as duas pontas da mesma
        cor e nunca passa de (maior grau + 1) cores."""
        rng = random.Random(7)
        for _ in range(200):
            g = grafo_aleatorio(rng, rng.randint(1, 30), rng.random())
            maior_grau = max(g.grau_saida(v) for v in g.vertices())
            for nome, f in ALGORITMOS.items():
                cor = f(g)
                self.assertTrue(eh_valida(g, cor), nome)
                self.assertLessEqual(qtd_cores(cor), maior_grau + 1, nome)
                self.assertEqual(sorted(set(cor.values())), list(range(qtd_cores(cor))))

    def test_nunca_menos_que_o_otimo(self):
        """Contra a força bruta: as heurísticas usam pelo menos o número
        cromático, e o clique máximo nunca passa dele."""
        rng = random.Random(3)
        for _ in range(60):
            g = grafo_aleatorio(rng, rng.randint(1, 6), rng.random())
            otimo = cromatico_forca_bruta(g)
            self.assertLessEqual(len(clique_maximo(g)), otimo)
            for f in ALGORITMOS.values():
                self.assertGreaterEqual(qtd_cores(f(g)), otimo)

    def test_dsatur_acerta_bipartido_e_welsh_powell_nao(self):
        """No grafo coroa (bipartido), o DSatur acha as 2 cores. O Welsh-Powell,
        com todos os graus iguais, segue a ordem dos nomes e usa n."""
        g = coroa(6)
        self.assertEqual(qtd_cores(dsatur(g)), 2)
        self.assertEqual(qtd_cores(welsh_powell(g)), 6)

    def test_clique_maximo(self):
        """O clique devolvido é mesmo um clique e tem o tamanho da força bruta."""
        rng = random.Random(11)
        for _ in range(150):
            g = grafo_aleatorio(rng, rng.randint(1, 11), rng.random())
            clique = clique_maximo(g)
            for u, v in itertools.combinations(clique, 2):
                self.assertIn(v, g.sucessores(u))
            self.assertEqual(len(clique), clique_forca_bruta(g))

    def test_metricas(self):
        """As duas contam o trabalho: o DSatur pinta cada vértice uma vez só."""
        g = grafo_aleatorio(random.Random(5), 20, 0.4)
        dsatur(g)
        self.assertEqual(g.metricas.vertices, 20)
        self.assertEqual(g.metricas.arestas, 2 * g.qtd_arestas())
        g.metricas.zerar()
        welsh_powell(g)
        self.assertGreaterEqual(g.metricas.vertices, 20)


class TestHorarios(unittest.TestCase):
    def test_formato_do_sigaa(self):
        self.assertEqual(blocos("24M12"), {(2, "M", 1), (2, "M", 2), (4, "M", 1), (4, "M", 2)})
        self.assertTrue(chocam("6M1234", "6M12"))
        self.assertTrue(chocam("246N12", "24N2"))
        self.assertFalse(chocam("24M12", "35M12"))   # dias diferentes
        self.assertFalse(chocam("24T23", "24T45"))   # aulas diferentes
        self.assertFalse(chocam("6M12", "6T12"))     # turnos diferentes
        self.assertEqual(descrever("246N12"), "Seg, Qua e Sex · noite · aulas 1–2")
        with self.assertRaises(ValueError):
            blocos("segunda de manhã")

    def test_lista_de_horarios_nao_choca(self):
        """Cores diferentes viram horários que nunca chocam, inclusive os que
        as turmas já usam hoje."""
        self.assertEqual(horarios.HORARIOS[:len(dados.HORARIOS)], dados.HORARIOS)
        self.assertEqual(len(set(horarios.HORARIOS)), len(horarios.HORARIOS))
        for h1, h2 in itertools.combinations(horarios.HORARIOS, 2):
            self.assertFalse(chocam(h1, h2), f"{h1} e {h2}")
        self.assertGreaterEqual(len(horarios.HORARIOS), len(dados.DISCIPLINAS))


def turmas_teste(horario):
    return [{"codigo": c, "horario": h} for c, h in horario.items()]


class TestGradeHorarios(unittest.TestCase):
    def setUp(self):
        # A e B dividem 2 alunos, B e C dividem 1, D não divide ninguém
        self.turmas = turmas_teste({"A": "24M12", "B": "24M12", "C": "35M34", "D": "35M34"})
        self.alunos = {"A": {"1", "2", "3"}, "B": {"1", "2", "4"}, "C": {"4", "5"}, "D": {"6"}}

    def test_grafo_de_conflitos(self):
        g = GradeHorarios(self.turmas, self.alunos).grafo
        self.assertEqual(len(g), 4)
        self.assertEqual(g.peso("A", "B"), 2)
        self.assertEqual(g.peso("B", "C"), 1)
        self.assertEqual(g.qtd_arestas(), 2)
        self.assertEqual(g.grau_saida("D"), 0)

    def test_choques_da_grade_atual(self):
        grade = GradeHorarios(self.turmas, self.alunos)
        atual = grade.horarios_atuais()
        self.assertEqual(grade.choques(atual), [("A", "B", 2)])
        self.assertEqual(grade.choques_por_aluno(atual), {"1": 1, "2": 1})
        self.assertEqual(grade.alunos_com_choque_por_horario(atual), {"24M12": 2})

    def test_aluno_contado_uma_vez_por_horario(self):
        """Aluno com 3 turmas no mesmo horário tem 3 pares em choque, mas é 1 aluno."""
        turmas = turmas_teste({"A": "24M12", "B": "24M12", "C": "24M12"})
        grade = GradeHorarios(turmas, {"A": {"1"}, "B": {"1"}, "C": {"1"}})
        atual = grade.horarios_atuais()
        self.assertEqual(grade.choques_por_aluno(atual), {"1": 3})
        self.assertEqual(grade.alunos_com_choque_por_horario(atual), {"24M12": 1})

    def test_coloracao_sem_choque(self):
        """A grade nova não tem choque, usa 2 horários e só horários da lista."""
        grade = GradeHorarios(self.turmas, self.alunos)
        atual = grade.horarios_atuais()
        for algoritmo in horarios.ALGORITMOS:
            r = grade.colorir(algoritmo)
            self.assertTrue(r["valida"])
            self.assertEqual(r["choques"], 0)
            self.assertEqual(grade.choques_por_aluno(r["horario"]), {})
            self.assertEqual(r["cores"], 2)
            self.assertTrue(set(r["horario"].values()) <= set(horarios.HORARIOS))
            # cada cor fica com o horário que mais turmas dela já tinham
            for c in set(r["cor"].values()):
                turmas = [v for v in r["cor"] if r["cor"][v] == c]
                novo = r["horario"][turmas[0]]
                self.assertIn(novo, {atual[v] for v in turmas})

    def test_grade_ja_boa_nao_muda(self):
        turmas = turmas_teste({"A": "24M12", "B": "35M34", "C": "24M12"})
        grade = GradeHorarios(turmas, {"A": {"1"}, "B": {"1", "2"}, "C": {"2"}})
        self.assertEqual(grade.colorir("welsh_powell")["mudam"], 0)

    def test_limite_inferior(self):
        grade = GradeHorarios(self.turmas, self.alunos)
        self.assertEqual(grade.limite_inferior()["tamanho"], 2)

    def test_grade_do_aluno(self):
        grade = GradeHorarios(self.turmas, self.alunos)
        nova = grade.colorir("dsatur")["horario"]
        linhas = grade.do_aluno("1", {"atual": grade.horarios_atuais(), "nova": nova})
        self.assertEqual([l["codigo"] for l in linhas], ["A", "B"])
        self.assertEqual(linhas[0]["grades"]["atual"]["chocam_com"], ["B"])
        self.assertEqual(linhas[0]["grades"]["nova"]["chocam_com"], [])
        self.assertEqual(grade.do_aluno("ninguém", {"atual": grade.horarios_atuais()}), [])


class TestPedidosPorGrade(unittest.TestCase):
    def test_alunos_pedem_varias_turmas(self):
        """Com `grade`, parte dos alunos pede várias turmas de uma vez (é isso que
        cria aluno em comum) e toda turma continua com mais pedidos que vagas."""
        random.seed(1)
        alunos = dados.gerar_alunos(3000)
        turmas = dados.gerar_turmas()
        semestre5 = {"FGA0030", "FGA0003", "FGA0137"}
        grade = lambda a: semestre5 if a["curso"] == "Engenharia de Software" else []
        pedidos = dados.gerar_pedidos(alunos, turmas, grade=grade)

        pares = [(p["matricula"], p["turma"]) for p in pedidos]
        self.assertEqual(len(pares), len(set(pares)), "aluno pediu a mesma turma duas vezes")
        por_aluno = Counter(m for m, _ in pares)
        varias = [m for m, n in por_aluno.items() if n >= 3]
        self.assertGreater(len(varias), 50)
        por_turma = Counter(t for _, t in pares)
        for t in turmas:
            self.assertGreater(por_turma[t["codigo"]], t["vagas"])
        self.assertEqual(sorted(p["id"] for p in pedidos), list(range(1, len(pedidos) + 1)))


if __name__ == "__main__":
    unittest.main()
