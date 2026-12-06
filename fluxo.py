"""Fluxo do curso como grafo dirigido de pré-requisitos.

Aresta A -> B = "A é pré-requisito de B". Com isso, cada pergunta do aluno
vira um algoritmo de grafo:

  "o que eu posso cursar?"           -> grau de entrada (todos os predecessores aprovados)
  "o que trava se eu reprovar em X?" -> BFS a partir de X
  "o que eu preciso antes de X?"     -> BFS para trás (pelos predecessores)
  "monta meu plano até formar"       -> Kahn, um semestre por vez, com limite de créditos
  "no mínimo, quando eu formo?"      -> caminho mais longo do DAG (caminho crítico)
  "o fluxo cadastrado está certo?"   -> DFS de 3 cores procurando ciclo
"""

import curriculo
from grafos import Grafo, bfs, caminho_critico, caminhos_mais_longos, encontrar_ciclo

LIMITE_PADRAO = 28
LIMITE_MIN, LIMITE_MAX = 16, 32  # o estágio sozinho tem 14 créditos

# ordem em que as disponíveis entram no semestre
PRIORIDADES = {
    # quem segura a fila mais longa vai primeiro (atrasar ela atrasa a formatura)
    "critico": lambda fluxo, altura, v: (-altura[v], fluxo.info[v]["semestre"], v),
    # segue o semestre sugerido no fluxograma (é o que a maioria dos alunos faz)
    "fluxo": lambda fluxo, altura, v: (fluxo.info[v]["semestre"], -altura[v], v),
}


class ErroFluxo(Exception):
    pass


class Fluxo:
    def __init__(self, disciplinas=None, creditos_minimos=None):
        disciplinas = curriculo.DISCIPLINAS if disciplinas is None else disciplinas
        self.minimos = curriculo.CREDITOS_MINIMOS if creditos_minimos is None else creditos_minimos
        self.info = {}
        self.grafo = Grafo()
        for codigo, nome, creditos, semestre, tipo, pre in disciplinas:
            self.info[codigo] = {"codigo": codigo, "nome": nome, "creditos": creditos,
                                 "semestre": semestre, "tipo": tipo}
            self.grafo.adicionar_vertice(codigo)
        for codigo, _, _, _, _, pre in disciplinas:
            for p in pre:
                if p not in self.info:
                    raise ErroFluxo(f"{codigo} exige {p}, que não está no fluxo.")
                self.grafo.adicionar_aresta(p, codigo)

        ciclo = encontrar_ciclo(self.grafo)
        if ciclo:
            raise ErroFluxo("Pré-requisitos em ciclo: " + " → ".join(ciclo))
        _, self.altura = caminhos_mais_longos(self.grafo)
        self.total_creditos = sum(d["creditos"] for d in self.info.values())

    # ---- consultas simples ----

    def nome(self, codigo):
        return self.info[codigo]["nome"]

    def creditos(self, codigos):
        return sum(self.info[c]["creditos"] for c in codigos if c in self.info)

    def pre_requisitos(self, codigo):
        return self.grafo.predecessores(codigo)

    def faltando(self, codigo, aprovadas):
        """O que falta para poder cursar `codigo`: pré-requisitos não
        aprovados e, se for o caso, créditos."""
        falta = [p for p in self.grafo.predecessores(codigo) if p not in aprovadas]
        minimo = self.minimos.get(codigo, 0)
        creditos = self.creditos(aprovadas)
        return {"disciplinas": falta, "creditos": max(0, minimo - creditos)}

    def pode_cursar(self, codigo, aprovadas):
        if codigo in aprovadas:
            return False
        f = self.faltando(codigo, aprovadas)
        return not f["disciplinas"] and not f["creditos"]

    def liberadas(self, aprovadas):
        """Grau de entrada "efetivo" zero: todos os predecessores aprovados."""
        return [c for c in self.info if self.pode_cursar(c, aprovadas)]

    # ---- buscas no grafo ----

    def dependentes(self, codigo):
        """BFS a partir de `codigo`: tudo que depende dela, direta ou
        indiretamente. {disciplina: distância} sem a própria."""
        dist = bfs(self.grafo, codigo)
        dist.pop(codigo)
        return dist

    def requisitos(self, codigo):
        """BFS para trás: tudo que vem antes de `codigo`."""
        dist = bfs(self.grafo, codigo, self.grafo.predecessores)
        dist.pop(codigo)
        return dist

    # ---- plano até a formatura ----

    def planejar(self, aprovadas, limite=LIMITE_PADRAO, prioridade="critico",
                 reprovar=(), excluir=()):
        """Kahn, um semestre por vez.

        Só o que falta entra no grafo. Começa com as disciplinas de grau de
        entrada 0 (todos os pré-requisitos aprovados). A cada semestre escolhe,
        entre as disponíveis, o que cabe no `limite` de créditos:
          - prioridade "critico": mochila (programação dinâmica), que põe
            primeiro quem segura cadeias longas e depois enche o semestre;
          - prioridade "fluxo": gulosa, na ordem do semestre do fluxograma.
        Ao fim do semestre, as escolhidas diminuem o grau de entrada dos
        sucessores, que ficam disponíveis no semestre SEGUINTE.

        reprovar: disciplinas que o aluno vai reprovar no 1º semestre do plano
                  (simulação "e se eu reprovar em X agora?").
        excluir:  disciplinas que nunca entram (o que depende delas trava).
        """
        if not LIMITE_MIN <= limite <= LIMITE_MAX:
            raise ErroFluxo(f"O limite tem que ficar entre {LIMITE_MIN} e {LIMITE_MAX} créditos.")
        aprovadas = set(aprovadas)
        excluir = set(excluir)
        restantes = [c for c in self.info if c not in aprovadas]
        sub = self.grafo.subgrafo(restantes)
        sub.metricas = self.grafo.metricas
        _, altura = caminhos_mais_longos(sub)
        caminho, folga = caminho_critico(sub)
        chave = PRIORIDADES[prioridade]

        grau = {v: sub.grau_entrada(v) for v in restantes}
        prontos = {v for v in restantes if grau[v] == 0 and v not in excluir}
        feitos = self.creditos(aprovadas)
        # no 1º semestre, as que o aluno vai reprovar ocupam créditos mas não contam
        reprovadas = [v for v in prontos if v in reprovar]
        semestres = []
        while prontos:
            ocupado = self.creditos(reprovadas) if not semestres else 0
            candidatas = [v for v in sorted(prontos, key=lambda v: chave(self, altura, v))
                          if feitos >= self.minimos.get(v, 0)
                          and not (v in reprovadas and not semestres)]
            self.grafo.metricas.vertices += len(candidatas)
            if prioridade == "critico":
                escolhidas = self._mochila(candidatas, limite - ocupado, altura)
            else:
                escolhidas = self._gulosa(candidatas, limite - ocupado)
            soma = ocupado + self.creditos(escolhidas)
            if not escolhidas and (semestres or not reprovadas):
                break  # sobrou só o que não dá para cursar (créditos ou excluídas)
            semestres.append(escolhidas)
            feitos += soma - ocupado
            for v in escolhidas:
                prontos.discard(v)
                for s in sub.sucessores(v):
                    self.grafo.metricas.arestas += 1
                    grau[s] -= 1
                    if grau[s] == 0 and s not in excluir:
                        prontos.add(s)

        falta = self.creditos(restantes)
        planejadas = {v for sem in semestres for v in sem}
        travadas = [v for v in restantes if v not in planejadas]
        return {
            "semestres": semestres,
            "reprovadas": reprovadas,
            "travadas": travadas,
            "caminho_critico": caminho,
            "folga": folga,
            "minimo_semestres": len(caminho),
            # nem o grafo nem o limite deixam terminar antes disso
            "minimo_por_creditos": -(-falta // limite),
        }

    def _gulosa(self, candidatas, capacidade):
        """Pega na ordem da prioridade o que ainda couber."""
        escolhidas, soma = [], 0
        for v in candidatas:
            c = self.info[v]["creditos"]
            if soma + c <= capacidade:
                escolhidas.append(v)
                soma += c
        return escolhidas

    def _mochila(self, candidatas, capacidade, altura):
        """Mochila 0/1 por programação dinâmica, O(n × capacidade).

        Valor de cada disciplina = (altura - 1) × 1000 + créditos: primeiro
        entram as que seguram outras na frente (atrasar elas atrasa o fim),
        depois o semestre é completado com o máximo de créditos. A gulosa às
        vezes deixa sobrar espaço que nenhuma outra preenche (ex.: pega uma
        de 6 e depois sobram 2 créditos)."""
        if capacidade <= 0:
            return []
        # melhor[c] = (valor, escolhidas) usando no máximo c créditos
        melhor = [(0, ())] * (capacidade + 1)
        for v in candidatas:
            peso = self.info[v]["creditos"]
            valor = (altura[v] - 1) * 1000 + peso
            for c in range(capacidade, peso - 1, -1):
                novo = melhor[c - peso][0] + valor
                if novo > melhor[c][0]:  # empate fica com a de maior prioridade
                    melhor[c] = (novo, melhor[c - peso][1] + (v,))
        return list(melhor[capacidade][1])
