import random
import unittest
from collections import Counter

import curriculo
from fluxo import ErroFluxo, Fluxo
from historico import Historicos


def conferir_plano(teste, fluxo, aprovadas, plano, limite):
    """Todo plano tem que respeitar pré-requisitos, créditos mínimos e limite."""
    feitas = set(aprovadas)
    for i, sem in enumerate(plano["semestres"]):
        teste.assertLessEqual(fluxo.creditos(sem), limite)
        creditos_antes = fluxo.creditos(feitas)
        for c in sem:
            teste.assertNotIn(c, feitas)
            for p in fluxo.pre_requisitos(c):
                # o pré-requisito tem que ter sido feito em semestre ANTERIOR
                teste.assertIn(p, feitas, f"{c} no semestre {i + 1} sem {p}")
            teste.assertGreaterEqual(creditos_antes, fluxo.minimos.get(c, 0))
        feitas |= set(sem)
    return feitas


class TestCurriculo(unittest.TestCase):
    def test_totais_do_fluxograma(self):
        """Os créditos batem com o fluxograma: 235 no total e o total de cada semestre."""
        f = Fluxo()
        self.assertEqual(f.total_creditos, curriculo.TOTAL_CREDITOS)
        por_semestre = Counter()
        for d in f.info.values():
            por_semestre[d["semestre"]] += d["creditos"]
        self.assertEqual([por_semestre[s] for s in range(1, 11)],
                         [24, 24, 26, 24, 24, 24, 24, 26, 22, 17])

    def test_seta_sempre_para_frente(self):
        """No fluxograma, toda seta vai para um semestre mais à frente."""
        f = Fluxo()
        for u, v, _ in f.grafo.arestas():
            self.assertLess(f.info[u]["semestre"], f.info[v]["semestre"])

    def test_recusa_ciclo(self):
        """Se Cálculo 1 passasse a exigir Cálculo 2, o fluxo não monta: é ciclo."""
        disciplinas = [(c, n, cr, s, t, pre + ["MAT0026"] if c == "MAT0025" else pre)
                       for c, n, cr, s, t, pre in curriculo.DISCIPLINAS]
        with self.assertRaises(ErroFluxo) as erro:
            Fluxo(disciplinas)
        self.assertIn("MAT0025", str(erro.exception))

    def test_recusa_pre_requisito_inexistente(self):
        """Pré-requisito que não está no fluxo é erro de cadastro."""
        with self.assertRaises(ErroFluxo):
            Fluxo([("A", "A", 4, 1, "comum", ["X"])])


class TestConsultas(unittest.TestCase):
    def setUp(self):
        self.f = Fluxo()

    def test_liberadas_no_comeco(self):
        """Sem nada aprovado, só o que não tem pré-requisito (nem mínimo de créditos) está liberado."""
        liberadas = set(self.f.liberadas(set()))
        self.assertIn("MAT0025", liberadas)
        self.assertNotIn("MAT0026", liberadas)
        self.assertNotIn("FGA0288", liberadas)  # estágio pede créditos
        for c in liberadas:
            self.assertEqual(self.f.grafo.grau_entrada(c), 0)

    def test_faltando(self):
        """Diz exatamente o que falta para a disciplina."""
        falta = self.f.faltando("FGA0142", {"FGA0073"})
        self.assertEqual(falta["disciplinas"], ["FGA0071"])
        self.assertEqual(self.f.faltando("FGA0287", set())["creditos"], 160)

    def test_dependentes(self):
        """Reprovar em APC trava OO na hora (distância 1) e Produto de Software a 5 passos (o menor caminho)."""
        dep = self.f.dependentes("CIC0004")
        self.assertEqual(dep["FGA0158"], 1)
        self.assertEqual(dep["FGA0316"], 5)  # APC→OO→MDS→Testes→TPPE→Produto
        self.assertNotIn("MAT0026", dep)

    def test_requisitos(self):
        """Para Paradigmas, vem antes ED2, ED1 e APC."""
        self.assertEqual(set(self.f.requisitos("FGA0210")), {"FGA0030", "FGA0146", "CIC0004"})


class TestPlano(unittest.TestCase):
    def setUp(self):
        self.f = Fluxo()

    def test_plano_do_zero(self):
        """Do zero, o plano cobre tudo, respeita as regras e não passa do limite."""
        for limite in (16, 20, 24, 28, 32):
            for prioridade in ("critico", "fluxo"):
                plano = self.f.planejar(set(), limite, prioridade)
                feitas = conferir_plano(self, self.f, set(), plano, limite)
                self.assertEqual(feitas, set(self.f.info))
                self.assertEqual(plano["travadas"], [])

    def test_mochila_chega_no_limite_inferior(self):
        """Do zero, a mochila forma no mínimo possível: ninguém forma antes do teto dos créditos nem do caminho crítico."""
        for limite in (24, 26, 28, 32):
            plano = self.f.planejar(set(), limite)
            minimo = max(plano["minimo_por_creditos"], plano["minimo_semestres"])
            self.assertEqual(len(plano["semestres"]), minimo)

    def test_aluno_no_meio_do_curso(self):
        """Com aprovações sorteadas (sempre com os pré-requisitos), o plano continua válido."""
        rng = random.Random(7)
        for _ in range(40):
            aprovadas = set()
            for c in self.f.info:  # a ordem do curriculo já é topológica
                if all(p in aprovadas for p in self.f.pre_requisitos(c)) and rng.random() < 0.5:
                    aprovadas.add(c)
            limite = rng.choice([20, 24, 28, 32])
            plano = self.f.planejar(aprovadas, limite)
            feitas = conferir_plano(self, self.f, aprovadas, plano, limite)
            self.assertEqual(feitas, set(self.f.info))
            self.assertGreaterEqual(len(plano["semestres"]), plano["minimo_semestres"])
            self.assertGreaterEqual(len(plano["semestres"]), plano["minimo_por_creditos"])

    def test_reprovar_no_caminho_critico_atrasa(self):
        """Faltando só ED2 → Paradigmas, reprovar ED2 agora joga Paradigmas um semestre para frente."""
        aprovadas = set(self.f.info) - {"FGA0030", "FGA0210"}
        self.assertEqual(len(self.f.planejar(aprovadas)["semestres"]), 2)
        plano = self.f.planejar(aprovadas, reprovar={"FGA0030"})
        self.assertEqual(plano["semestres"], [[], ["FGA0030"], ["FGA0210"]])

    def test_excluir_trava_dependentes(self):
        """Disciplina excluída do plano trava tudo que depende dela."""
        plano = self.f.planejar(set(), excluir={"FGA0146"})
        self.assertEqual(set(plano["travadas"]),
                         {"FGA0146"} | set(self.f.dependentes("FGA0146")))

    def test_limite_invalido(self):
        """Limite menor que o estágio (14 créditos) não deixaria formar."""
        with self.assertRaises(ErroFluxo):
            self.f.planejar(set(), 10)


class TestHistorico(unittest.TestCase):
    def setUp(self):
        self.f = Fluxo()
        self.h = Historicos(self.f)

    def test_sempre_igual(self):
        """O histórico só depende da matrícula: gerado de novo, sai igual."""
        aluno = {"matricula": "231000042", "curso": curriculo.CURSO, "ira": 3.1}
        a = Historicos(self.f).de(aluno)
        b = Historicos(self.f).de(aluno)
        self.assertEqual(a["registros"], b["registros"])

    def test_historico_respeita_pre_requisitos(self):
        """Ninguém é aprovado numa disciplina sem ter passado antes nos pré-requisitos."""
        rng = random.Random(8)
        for i in range(60):
            aluno = {"matricula": f"{rng.choice(['21', '22', '23', '24', '25'])}"
                                  f"{rng.choice('12')}0{i:05d}",
                     "curso": curriculo.CURSO, "ira": rng.uniform(0, 5)}
            aprovadas_ate_agora = set()
            for periodo in sorted({r["periodo"] for r in self.h.de(aluno)["registros"]}):
                do_periodo = [r for r in self.h.de(aluno)["registros"] if r["periodo"] == periodo]
                for r in do_periodo:
                    if not r["codigo"].startswith("OPT"):
                        for p in self.f.pre_requisitos(r["codigo"]):
                            self.assertIn(p, aprovadas_ate_agora)
                aprovadas_ate_agora |= {r["codigo"] for r in do_periodo if r["aprovado"]}

    def test_outro_curso_nao_tem_fluxo(self):
        """Aluno de outro curso não tem histórico no fluxo de Engenharia de Software."""
        self.assertIsNone(self.h.de({"matricula": "231000001", "curso": "Direito", "ira": 4}))


if __name__ == "__main__":
    unittest.main()
