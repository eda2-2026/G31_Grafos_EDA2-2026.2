"""Choque de horários como coloração de grafo.

Grafo de conflitos (não dirigido, com peso):
  - cada turma é um vértice;
  - duas turmas são ligadas quando têm aluno matriculado em comum, e o peso
    da aresta é quantos alunos elas dividem.
Se duas turmas ligadas estão em horários que se sobrepõem, esses alunos têm
choque. Colorir o grafo resolve: cada cor vira um horário da lista HORARIOS
(que não se sobrepõem entre si), e turmas ligadas nunca ficam com a mesma cor.

Horário no formato do SIGAA: dias + turno + aulas. "24M12" = segunda (2) e
quarta (4), de manhã, 1ª e 2ª aulas. Dois horários chocam quando têm algum
(dia, turno, aula) em comum.
"""

import re
import time
from collections import Counter
from functools import lru_cache
from itertools import combinations

import dados
from grafos import Grafo, clique_maximo, dsatur, eh_valida, qtd_cores, welsh_powell

# primeiro os 8 horários que as turmas já usam; se a coloração precisar de
# mais cores, entram os outros. Nenhum se sobrepõe a outro da lista (os
# testes conferem), então cores diferentes nunca chocam.
HORARIOS = dados.HORARIOS + ["24M34", "35T23", "35N12", "24N34", "35N34", "6T23", "6T45",
                             "24M5", "35M5", "7M1234", "7T1234"]

ALGORITMOS = {
    "welsh_powell": {"nome": "Welsh-Powell", "funcao": welsh_powell,
                     "complexidade": "O(V² + V·E)"},
    "dsatur": {"nome": "DSatur", "funcao": dsatur, "complexidade": "O((V + E) log V)"},
}

DIAS = {"2": "Seg", "3": "Ter", "4": "Qua", "5": "Qui", "6": "Sex", "7": "Sáb"}
TURNOS = {"M": "manhã", "T": "tarde", "N": "noite"}
_FORMATO = re.compile(r"^([2-7]+)([MTN])([1-7]+)$")


@lru_cache(maxsize=None)
def blocos(horario):
    """'24M12' -> {(2, 'M', 1), (2, 'M', 2), (4, 'M', 1), (4, 'M', 2)}."""
    achou = _FORMATO.match(horario)
    if not achou:
        raise ValueError(f"Horário inválido: {horario}")
    dias, turno, aulas = achou.groups()
    return frozenset((int(d), turno, int(a)) for d in dias for a in aulas)


def chocam(h1, h2):
    return not blocos(h1).isdisjoint(blocos(h2))


def descrever(horario):
    """'24M12' -> 'Seg e Qua · manhã · aulas 1–2'."""
    achou = _FORMATO.match(horario)
    if not achou:
        return horario
    dias, turno, aulas = achou.groups()
    nomes = [DIAS[d] for d in dias]
    dias_txt = nomes[0] if len(nomes) == 1 else ", ".join(nomes[:-1]) + " e " + nomes[-1]
    aulas_txt = f"aula {aulas}" if len(aulas) == 1 else f"aulas {aulas[0]}–{aulas[-1]}"
    return f"{dias_txt} · {TURNOS[turno]} · {aulas_txt}"


class GradeHorarios:
    """O grafo de conflitos das turmas e as grades de horário em cima dele."""

    def __init__(self, turmas, alunos_por_turma):
        """turmas: dicts com "codigo" e "horario".
        alunos_por_turma: {código: matrículas dos alunos matriculados}."""
        self.turmas = {t["codigo"]: t for t in turmas}
        self.turmas_do_aluno = {}
        for t in turmas:
            for m in alunos_por_turma.get(t["codigo"], ()):
                self.turmas_do_aluno.setdefault(m, []).append(t["codigo"])

        # cada aluno liga as turmas dele duas a duas; o peso soma os alunos
        pesos = Counter()
        for codigos in self.turmas_do_aluno.values():
            for u, v in combinations(sorted(codigos), 2):
                pesos[(u, v)] += 1
        self.grafo = Grafo(dirigido=False)
        for codigo in self.turmas:
            self.grafo.adicionar_vertice(codigo)
        for (u, v), peso in sorted(pesos.items()):
            self.grafo.adicionar_aresta(u, v, peso)

    # ---- a grade de hoje ----

    def horarios_atuais(self):
        return {c: t["horario"] for c, t in self.turmas.items()}

    def choques(self, horario_de):
        """Turmas ligadas em horários que se sobrepõem: [(u, v, alunos em comum)]."""
        return [(u, v, p) for u, v, p in self.grafo.arestas()
                if chocam(horario_de[u], horario_de[v])]

    def choques_por_aluno(self, horario_de):
        """{matrícula: quantos pares de turmas dele chocam}, só de quem tem choque."""
        saida = {}
        for m, codigos in self.turmas_do_aluno.items():
            n = sum(1 for u, v in combinations(codigos, 2) if chocam(horario_de[u], horario_de[v]))
            if n:
                saida[m] = n
        return saida

    def alunos_com_choque_por_horario(self, horario_de):
        """{horário: quantos alunos diferentes têm choque numa turma desse horário}."""
        alunos = {}
        for m, codigos in self.turmas_do_aluno.items():
            for u, v in combinations(codigos, 2):
                if chocam(horario_de[u], horario_de[v]):
                    alunos.setdefault(horario_de[u], set()).add(m)
                    alunos.setdefault(horario_de[v], set()).add(m)
        return {h: len(s) for h, s in alunos.items()}

    # ---- a grade nova ----

    def colorir(self, algoritmo):
        """Roda a coloração e transforma cada cor num horário."""
        alg = ALGORITMOS[algoritmo]
        self.grafo.metricas.zerar()
        inicio = time.perf_counter()
        cor = alg["funcao"](self.grafo)
        tempo = time.perf_counter() - inicio
        custo = self.grafo.metricas.como_dict()
        horario_de = self.horarios_para_cores(cor)
        return {
            "algoritmo": algoritmo,
            "nome": alg["nome"],
            "complexidade": alg["complexidade"],
            "cores": qtd_cores(cor),
            "cor": cor,
            "horario": horario_de,
            "valida": eh_valida(self.grafo, cor),
            "choques": len(self.choques(horario_de)),
            "mudam": sum(1 for v in cor if horario_de[v] != self.turmas[v]["horario"]),
            "custo": custo,
            "tempo_ms": round(tempo * 1000, 3),
        }

    def horarios_para_cores(self, cor):
        """Dá um horário diferente da lista para cada cor.

        Qualquer escolha serve (os horários da lista não chocam entre si),
        então escolhemos a que mexe em menos turmas: cada cor tenta ficar com
        o horário que mais turmas dela já usam. Guloso: olha os pares
        (cor, horário) do que mais turmas mantém para o que menos mantém e
        fica com o par se a cor e o horário ainda estão livres. As cores que
        sobrarem pegam os horários livres na ordem da lista."""
        classes = {}
        for v, c in cor.items():
            classes.setdefault(c, []).append(v)
        if len(classes) > len(HORARIOS):
            raise ValueError(f"A coloração usou {len(classes)} cores, mas só existem "
                             f"{len(HORARIOS)} horários cadastrados.")
        pares = []
        for c, turmas in classes.items():
            for h, n in Counter(self.turmas[v]["horario"] for v in turmas).items():
                if h in HORARIOS:
                    pares.append((-n, c, HORARIOS.index(h)))
        horario_da_cor, usados = {}, set()
        for _, c, i in sorted(pares):
            if c not in horario_da_cor and i not in usados:
                horario_da_cor[c] = HORARIOS[i]
                usados.add(i)
        livres = (h for i, h in enumerate(HORARIOS) if i not in usados)
        for c in sorted(classes):
            if c not in horario_da_cor:
                horario_da_cor[c] = next(livres)
        return {v: horario_da_cor[c] for v, c in cor.items()}

    def limite_inferior(self):
        """O maior clique: turmas todas ligadas entre si. Cada uma precisa de
        um horário diferente, então nenhuma grade sem choque usa menos."""
        self.grafo.metricas.zerar()
        clique = clique_maximo(self.grafo)
        return {"turmas": clique, "tamanho": len(clique),
                "custo": self.grafo.metricas.como_dict()}

    # ---- a grade de um aluno ----

    def do_aluno(self, matricula, grades):
        """Turmas do aluno com o horário de cada grade e com quais das outras
        turmas dele cada uma choca. grades: {nome: {código: horário}}."""
        codigos = self.turmas_do_aluno.get(matricula, [])
        saida = []
        for c in codigos:
            linha = {"codigo": c, "grades": {}}
            for nome, horario_de in grades.items():
                linha["grades"][nome] = {
                    "horario": horario_de[c],
                    "chocam_com": [o for o in codigos
                                   if o != c and chocam(horario_de[c], horario_de[o])],
                }
            saida.append(linha)
        return saida
