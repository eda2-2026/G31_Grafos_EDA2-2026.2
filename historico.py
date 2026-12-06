"""Histórico escolar simulado dos alunos de Engenharia de Software.

Guardar o histórico de 100 mil alunos no CSV seria pesado (dezenas de linhas
por aluno). Como ele só depende da matrícula, do IRA e do fluxo, é gerado na
hora em que alguém pede, sempre igual (semente = matrícula), e fica em cache.

Cada semestre que já passou é simulado com o próprio grafo: o aluno se
matricula no que o plano do fluxo sugere (prioridade "fluxo") e passa em cada
disciplina com uma chance que cresce com o IRA. Quem reprova tenta de novo
depois, e o que depende da disciplina reprovada fica travado até lá.
"""

import random

import dados

APROVADO = ("SS", "MS", "MM")
REPROVADO = ("MI", "II", "SR")


def chance_aprovar(ira):
    return min(0.97, 0.55 + 0.09 * ira)


def periodo(ano, semestre, deslocamento):
    """(2026, 2) + 1 = (2027, 1)."""
    indice = ano * 2 + (semestre - 1) + deslocamento
    return indice // 2, indice % 2 + 1


def periodo_texto(p):
    return f"{p[0]}/{p[1]}"


def ingresso(matricula):
    return 2000 + int(matricula[:2]), int(matricula[2])


class Historicos:
    def __init__(self, fluxo):
        self.fluxo = fluxo
        self._cache = {}
        self._fixos = {f["matricula"]: f for f in dados.ALUNOS_FIXOS}

    def do_curso(self, aluno):
        return aluno["curso"] == dados.CURSO_FLUXO

    def de(self, aluno):
        """{aprovadas, registros, creditos} ou None se o aluno não é do curso."""
        if not self.do_curso(aluno):
            return None
        m = aluno["matricula"]
        if m not in self._cache:
            self._cache[m] = self._simular(aluno)
        return self._cache[m]

    def aprovadas(self, aluno):
        h = self.de(aluno)
        return h["aprovadas"] if h else set()

    def _simular(self, aluno):
        m = aluno["matricula"]
        rng = random.Random(int(m))
        fixo = self._fixos.get(m, {})
        adiadas = set(fixo.get("adiadas", ()))   # o aluno foi deixando para depois
        chance = chance_aprovar(aluno["ira"])
        aprovadas = set()
        registros = []
        inicio = ingresso(m)
        for k in range(dados.semestre_cursando(m) - 1):
            limite = rng.choice([20, 22, 24, 24, 26, 28])
            plano = self.fluxo.planejar(aprovadas, limite, "fluxo", excluir=adiadas)
            if not plano["semestres"]:
                break  # já cursou tudo
            p = periodo_texto(periodo(*inicio, k))
            for codigo in plano["semestres"][0]:
                passou = rng.random() < chance
                if passou:
                    aprovadas.add(codigo)
                nota = rng.gauss(aluno["ira"], 0.7)
                if passou:
                    mencao = "SS" if nota >= 4.3 else "MS" if nota >= 3.3 else "MM"
                else:
                    mencao = "MI" if nota >= 2.5 else "II" if nota >= 1 else "SR"
                registros.append({"periodo": p, "codigo": codigo, "mencao": mencao,
                                  "aprovado": passou})
        if fixo.get("optativas") and registros:
            for codigo in fixo["optativas"]:
                aprovadas.add(codigo)
                registros.append({"periodo": registros[-1]["periodo"], "codigo": codigo,
                                  "mencao": "SS", "aprovado": True})
        return {"aprovadas": aprovadas, "registros": registros,
                "creditos": self.fluxo.creditos(aprovadas)}
