"""SIGAA Pokémon - servidor Flask.

Sobe com `py app.py` e abre em http://127.0.0.1:5000
"""

import os
import random
import threading
import time
from datetime import datetime, timedelta

from flask import Flask, abort, jsonify, render_template, request

import benchmark_arvores
import curriculo
import dados
import horarios
from busca import Base
from dados import cpf_valido, eh_formando, semestre_cursando, so_digitos
from fila import ErroFila, FilaTurma
from fluxo import LIMITE_MAX, LIMITE_MIN, LIMITE_PADRAO, ErroFluxo, Fluxo
from grafos import encontrar_ciclo
from historico import Historicos, periodo, periodo_texto
from matricula import CRITERIOS, montar_candidatos, processar_turma
from ordenacao import ALGORITMOS, Metricas, merge_sort, ordenar

QTD_PADRAO = 100_000
LIMITE_BENCHMARK = 100_000
LIMITE_QUADRATICO = 10_000  # insertion sort acima disso demora demais em Python
LIMITE_CORRIDA = 40  # acima disso não cabe na tela nem dá pra acompanhar a animação

app = Flask(__name__)
trava = threading.Lock()
FLUXO = Fluxo()                  # grafo de pré-requisitos de Engenharia de Software
HISTORICOS = Historicos(FLUXO)   # histórico simulado de cada aluno do curso


class Estado:
    base = None
    turmas = []
    pedidos = []
    eventos = []   # pedidos, trancamentos e desistências depois do processamento
    filas = {}     # código da turma -> FilaTurma
    carregado_em = 0.0


def carregar():
    inicio = time.perf_counter()
    novos_fixos = False
    if os.path.exists(dados.ARQ_ALUNOS):
        alunos = dados.carregar_alunos()
        novos_fixos = dados.garantir_fixos(alunos)
        if novos_fixos:
            dados.salvar_alunos(alunos)
    else:
        print(f"Gerando base com {QTD_PADRAO} alunos...")
        alunos = dados.gerar_alunos(QTD_PADRAO)
        dados.salvar_alunos(alunos)

    if os.path.exists(dados.ARQ_TURMAS):
        turmas = dados.carregar_turmas()
    else:
        turmas = dados.gerar_turmas()
        dados.salvar_turmas(turmas)

    if os.path.exists(dados.ARQ_PEDIDOS) and not novos_fixos:
        pedidos = dados.carregar_pedidos()
        eventos = dados.carregar_eventos()
    else:
        pedidos = dados.gerar_pedidos(alunos, turmas, pode_pedir=pode_pedir,
                                      grade=grade_do_semestre)
        dados.salvar_pedidos(pedidos)
        eventos = []
        dados.salvar_eventos(eventos)

    Estado.base = Base(alunos)
    Estado.turmas = turmas
    Estado.pedidos = pedidos
    Estado.eventos = eventos
    montar_filas()
    Estado.carregado_em = time.perf_counter() - inicio
    print(f"Base pronta: {len(alunos)} alunos, {len(turmas)} turmas, "
          f"{len(pedidos)} pedidos ({Estado.carregado_em:.1f}s)")


def montar_filas():
    """Fase 1 em todas as turmas (processa o período de matrícula) e depois
    refaz, em ordem, tudo o que aconteceu desde então."""
    por_turma = {t["codigo"]: [] for t in Estado.turmas}
    for p in Estado.pedidos:
        por_turma[p["turma"]].append(p)
    Estado.filas = {t["codigo"]: FilaTurma(t, montar_candidatos(por_turma[t["codigo"]], Estado.base))
                    for t in Estado.turmas}
    for evento in Estado.eventos:
        try:
            aplicar_evento(evento)
        except (ErroFila, KeyError):
            pass  # evento que não faz mais sentido (ex.: aluno removido da base)


def pode_pedir(aluno, codigo):
    """Aluno de Engenharia de Software só pede o que o fluxo libera. Os de
    outros cursos pegam a disciplina como módulo livre (sem conferir)."""
    if not HISTORICOS.do_curso(aluno) or codigo not in FLUXO.info:
        return True
    return FLUXO.pode_cursar(codigo, HISTORICOS.aprovadas(aluno))


def grade_do_semestre(aluno):
    """O que um aluno do curso pede de uma vez no período: o 1º semestre do
    plano dele, na ordem do fluxograma (é o que a maioria dos alunos faz)."""
    h = HISTORICOS.de(aluno)
    if h is None:
        return []
    plano = FLUXO.planejar(h["aprovadas"], prioridade="fluxo")
    return plano["semestres"][0] if plano["semestres"] else []


def conferir_pre_requisitos(matricula, codigo):
    aluno = Estado.base.por_matricula(matricula)[0]
    if aluno is None or pode_pedir(aluno, codigo):
        return
    aprovadas = HISTORICOS.aprovadas(aluno)
    if codigo in aprovadas:
        raise ErroFila(f"{aluno['nome']} já foi aprovado em {FLUXO.nome(codigo)}.")
    falta = FLUXO.faltando(codigo, aprovadas)
    partes = [f"{FLUXO.nome(c)} ({c})" for c in falta["disciplinas"]]
    if falta["creditos"]:
        partes.append(f"mais {falta['creditos']} créditos aprovados")
    raise ErroFila("Falta pré-requisito: " + ", ".join(partes) + ".")


def aplicar_evento(evento):
    fila = Estado.filas[evento["turma"]]
    if evento["tipo"] == "pedido":
        conferir_pre_requisitos(evento["matricula"], evento["turma"])
        # id bem alto pra nunca empatar com um pedido do período
        pedido = {"id": 10**9 + evento["id"], "matricula": evento["matricula"],
                  "timestamp": evento["timestamp"]}
        candidatos = montar_candidatos([pedido], Estado.base)
        if not candidatos:
            raise ErroFila("Matrícula não encontrada.")
        return fila.pedir(candidatos[0])
    if evento["tipo"] == "trancar":
        return fila.trancar(evento["matricula"])
    return fila.desistir(evento["matricula"])


def agora_depois_de_tudo():
    """Hora de agora, mas sempre depois do último pedido/evento registrado."""
    agora = datetime.now().replace(microsecond=0)
    datas = [p["timestamp"] for p in Estado.pedidos] + [e["timestamp"] for e in Estado.eventos]
    if datas:
        agora = max(agora, datetime.fromisoformat(max(datas)) + timedelta(seconds=1))
    return agora


def recomecar_filas():
    """Período novo: apaga o que aconteceu depois do processamento anterior."""
    Estado.eventos = []
    dados.salvar_eventos(Estado.eventos)
    montar_filas()


def turma_por_codigo(codigo):
    for t in Estado.turmas:
        if t["codigo"] == codigo:
            return t
    abort(404, "Turma não encontrada")


def pedidos_da_turma(codigo):
    return [p for p in Estado.pedidos if p["turma"] == codigo]


def aluno_json(aluno):
    return {
        **aluno,
        "semestre": semestre_cursando(aluno["matricula"]),
        "formando": eh_formando(aluno["matricula"]),
    }


def solicitacoes_do_aluno(matricula):
    """Situação atual do aluno em cada turma: matriculado, na fila (posição
    vem da árvore em O(log n)) ou trancado."""
    saida = []
    for turma in Estado.turmas:
        situacao = Estado.filas[turma["codigo"]].situacao(matricula)
        if situacao:
            saida.append({"turma": turma, **situacao})
    return saida


# ---- páginas ----

@app.route("/")
def pagina_busca():
    return render_template("busca.html", ativo="busca")


@app.route("/turmas")
def pagina_turmas():
    return render_template("turmas.html", ativo="turmas")


@app.route("/turmas/<codigo>")
def pagina_turma(codigo):
    turma = turma_por_codigo(codigo)
    return render_template("turma.html", ativo="turmas", turma=turma,
                           algoritmos=ALGORITMOS, criterios=CRITERIOS)


@app.route("/ranking")
def pagina_ranking():
    return render_template("ranking.html", ativo="ranking", cursos=dados.CURSOS,
                           algoritmos=ALGORITMOS)


@app.route("/benchmark")
def pagina_benchmark():
    return render_template("benchmark.html", ativo="benchmark", algoritmos=ALGORITMOS,
                           limite_quadratico=LIMITE_QUADRATICO)


@app.route("/arvores")
def pagina_arvores():
    return render_template("arvores.html", ativo="arvores",
                           limite_bst=benchmark_arvores.LIMITE_BST_DEGENERADA)


@app.route("/fluxo")
def pagina_fluxo():
    return render_template("fluxo.html", ativo="fluxo", limite_padrao=LIMITE_PADRAO,
                           limite_min=LIMITE_MIN, limite_max=LIMITE_MAX,
                           exemplo=dados.ALUNOS_FIXOS[0]["matricula"])


@app.route("/horarios")
def pagina_horarios():
    return render_template("horarios.html", ativo="horarios",
                           exemplo=dados.ALUNOS_FIXOS[0]["matricula"])


@app.route("/corrida")
def pagina_corrida():
    return render_template("corrida.html", ativo="corrida", algoritmos=ALGORITMOS,
                           limite=LIMITE_CORRIDA)


# ---- API ----

@app.get("/api/info")
def api_info():
    return jsonify({
        **Estado.base.info(),
        "turmas": len(Estado.turmas),
        "pedidos": len(Estado.pedidos),
        "carregado_em": round(Estado.carregado_em, 2),
    })


@app.get("/api/alunos/exemplos")
def api_exemplos():
    fixos = [Estado.base.por_matricula(f["matricula"])[0] for f in dados.ALUNOS_FIXOS]
    alunos = [a for a in fixos if a] + random.sample(Estado.base.alunos(), 7)
    return jsonify([aluno_json(a) for a in alunos])


@app.get("/api/alunos/buscar")
def api_buscar_aluno():
    termo = request.args.get("q", "").strip()
    digitos = so_digitos(termo)
    if len(digitos) == 11:
        if not cpf_valido(digitos):
            return jsonify({"erro": "CPF inválido - confira os dígitos verificadores."}), 400
        aluno, comp_hash, comp_bin, comp_seq = Estado.base.por_cpf(digitos)
        tipo = "cpf"
    else:
        aluno, comp_bin, comp_seq = Estado.base.por_matricula(digitos)
        comp_hash = None
        tipo = "matricula"

    custo = {"hash": comp_hash, "binaria": comp_bin, "sequencial": comp_seq}
    if aluno is None:
        return jsonify({"erro": "Aluno não encontrado.", "tipo": tipo, "comparacoes": custo}), 404
    return jsonify({
        "tipo": tipo,
        "aluno": aluno_json(aluno),
        "comparacoes": custo,
        "solicitacoes": solicitacoes_do_aluno(aluno["matricula"]),
        "fluxo": resumo_fluxo(aluno),
    })


@app.get("/api/turmas")
def api_turmas():
    contagem = {}
    for p in Estado.pedidos:
        contagem[p["turma"]] = contagem.get(p["turma"], 0) + 1
    return jsonify([{**t, "pedidos": contagem.get(t["codigo"], 0)} for t in Estado.turmas])


@app.get("/api/turmas/<codigo>/processar")
def api_processar(codigo):
    algoritmo = request.args.get("algoritmo", "merge")
    if algoritmo not in ALGORITMOS:
        return jsonify({"erro": "Algoritmo desconhecido."}), 400
    turma = turma_por_codigo(codigo)
    candidatos = montar_candidatos(pedidos_da_turma(codigo), Estado.base)
    inicio = time.perf_counter()
    r = processar_turma(turma, candidatos, algoritmo)
    r["tempo_ms"] = round((time.perf_counter() - inicio) * 1000, 2)
    return jsonify(r)


@app.get("/api/turmas/<codigo>/fila")
def api_fila(codigo):
    turma = turma_por_codigo(codigo)
    fila = Estado.filas[codigo]
    m = fila.espera.metricas
    return jsonify({
        "turma": turma,
        "vagas_livres": fila.vagas_livres(),
        "matriculados": fila.lista_matriculados(),
        "espera": fila.primeiros_da_espera(50),
        "total_espera": len(fila.espera),
        "altura": fila.espera.altura(),
        "metricas": m.como_dict(),
        "historico": fila.historico[::-1],
    })


@app.post("/api/turmas/<codigo>/fila/<acao>")
def api_fila_acao(codigo, acao):
    """acao: pedido (novo pedido), trancar ou desistir (sair da fila)."""
    turma = turma_por_codigo(codigo)
    if acao not in ("pedido", "trancar", "desistir"):
        abort(404)
    corpo = request.get_json(force=True)
    matricula = so_digitos(str(corpo.get("matricula", "")))
    with trava:
        evento = {
            "id": max((e["id"] for e in Estado.eventos), default=0) + 1,
            "tipo": acao,
            "turma": turma["codigo"],
            "matricula": matricula,
            "timestamp": agora_depois_de_tudo().isoformat(),
        }
        try:
            resultado = aplicar_evento(evento)
        except ErroFila as erro:
            return jsonify({"erro": str(erro)}), 400
        Estado.eventos.append(evento)
        dados.salvar_eventos(Estado.eventos)
    return jsonify(resultado)


@app.post("/api/pedidos/simular")
def api_simular_periodo():
    with trava:
        Estado.pedidos = dados.gerar_pedidos(Estado.base.alunos(), Estado.turmas,
                                             pode_pedir=pode_pedir, grade=grade_do_semestre)
        dados.salvar_pedidos(Estado.pedidos)
        recomecar_filas()
    return jsonify({"pedidos": len(Estado.pedidos)})


@app.post("/api/base/gerar")
def api_gerar_base():
    corpo = request.get_json(force=True)
    qtd = int(corpo.get("qtd", QTD_PADRAO))
    if not 100 <= qtd <= 1_000_000:
        return jsonify({"erro": "Escolha entre 100 e 1.000.000 alunos."}), 400
    with trava:
        inicio = time.perf_counter()
        alunos = dados.gerar_alunos(qtd)
        dados.salvar_alunos(alunos)
        Estado.base = Base(alunos)
        Estado.pedidos = dados.gerar_pedidos(alunos, Estado.turmas, pode_pedir=pode_pedir,
                                             grade=grade_do_semestre)
        dados.salvar_pedidos(Estado.pedidos)
        recomecar_filas()
        Estado.carregado_em = time.perf_counter() - inicio
    return api_info()


@app.get("/api/ranking")
def api_ranking():
    curso = request.args.get("curso", "")
    algoritmo = request.args.get("algoritmo", "heap")
    if algoritmo not in ALGORITMOS:
        return jsonify({"erro": "Algoritmo desconhecido."}), 400
    alunos = [a for a in Estado.base.alunos() if not curso or a["curso"] == curso]
    if algoritmo == "insertion" and len(alunos) > LIMITE_QUADRATICO:
        return jsonify({"erro": f"Insertion sort só até {LIMITE_QUADRATICO} alunos - "
                                f"esse filtro tem {len(alunos)}."}), 400
    m = Metricas()
    inicio = time.perf_counter()
    ordenados = ordenar(algoritmo, alunos, chave=lambda a: int(round(a["ira"] * 10000)),
                        reverso=True, metricas=m)
    tempo = time.perf_counter() - inicio
    return jsonify({
        "total": len(alunos),
        "tempo_ms": round(tempo * 1000, 2),
        "metricas": m.como_dict(),
        "top": [aluno_json(a) for a in ordenados[:50]],
    })


CHAVES_BENCHMARK = {
    "matricula": lambda a: int(a["matricula"]),
    "cpf": lambda a: int(so_digitos(a["cpf"])),
    "ira": lambda a: int(round(a["ira"] * 10000)),
}


@app.get("/api/benchmark")
def api_benchmark():
    algoritmo = request.args.get("algoritmo", "merge")
    chave_nome = request.args.get("chave", "matricula")
    ordem = request.args.get("ordem", "aleatoria")
    n = int(request.args.get("n", 1000))
    if algoritmo not in ALGORITMOS or chave_nome not in CHAVES_BENCHMARK:
        return jsonify({"erro": "Parâmetro inválido."}), 400
    if algoritmo == "insertion" and n > LIMITE_QUADRATICO:
        return jsonify({"erro": f"Insertion sort é O(n²): limitado a {LIMITE_QUADRATICO}."}), 400

    alunos = Estado.base.alunos()
    n = max(1, min(n, LIMITE_BENCHMARK, len(alunos)))
    chave = CHAVES_BENCHMARK[chave_nome]
    amostra = random.sample(alunos, n)
    if ordem != "aleatoria":
        amostra = merge_sort(amostra, chave=chave, reverso=(ordem == "decrescente"))

    m = Metricas()
    inicio = time.perf_counter()
    resultado = ordenar(algoritmo, amostra, chave=chave, metricas=m)
    tempo = time.perf_counter() - inicio
    chaves = [chave(a) for a in resultado]
    correto = all(chaves[i] <= chaves[i + 1] for i in range(len(chaves) - 1))
    return jsonify({
        "algoritmo": algoritmo,
        "nome": ALGORITMOS[algoritmo]["nome"],
        "n": n,
        "chave": chave_nome,
        "ordem": ordem,
        "tempo_ms": round(tempo * 1000, 2),
        "correto": correto,
        **m.como_dict(),
    })


# chaves com MUITO empate (semestre, IRA com 1 casa) são as que mostram a
# diferença entre estável e instável; a matrícula não empata nunca
CHAVES_CORRIDA = {
    "semestre": (lambda a: semestre_cursando(a["matricula"]), lambda v: f"{v}º"),
    "ira": (lambda a: int(round(a["ira"] * 10)), lambda v: f"{v // 10},{v % 10}"),
    "matricula": (lambda a: int(a["matricula"]), lambda v: str(v)[-4:]),
}


def passo_json(passo, indice):
    """Troca o aluno gravado no passo pela posição dele na largada."""
    tipo, *resto = passo
    if tipo == "m":
        aluno, posicao, vetor = resto
        return [tipo, indice[id(aluno)], posicao, vetor]
    return [tipo] + [indice[id(aluno)] for aluno in resto]


@app.get("/api/corrida")
def api_corrida():
    """Ordena a mesma amostra com os 5 algoritmos gravando cada passo, pra
    tela animar todos ao mesmo tempo, um passo por vez."""
    chave_nome = request.args.get("chave", "semestre")
    ordem = request.args.get("ordem", "aleatoria")
    n = int(request.args.get("n", 16))
    if chave_nome not in CHAVES_CORRIDA:
        return jsonify({"erro": "Chave inválida."}), 400
    n = max(4, min(n, LIMITE_CORRIDA))
    chave, rotulo = CHAVES_CORRIDA[chave_nome]

    largada = random.sample(Estado.base.alunos(), n)
    if ordem != "aleatoria":
        largada = merge_sort(largada, chave=chave, reverso=(ordem == "decrescente"))
    indice = {id(a): i for i, a in enumerate(largada)}

    pistas = []
    for id_alg, alg in ALGORITMOS.items():
        m = Metricas()
        m.passos = []
        ordenar(id_alg, largada, chave=chave, metricas=m)
        pistas.append({
            "algoritmo": id_alg,
            "nome": alg["nome"],
            "estavel": alg["estavel"],
            "complexidade": alg["complexidade"],
            "memoria_extra": id_alg in ("merge", "radix"),
            "passos": [passo_json(p, indice) for p in m.passos],
            **m.como_dict(),
        })
    return jsonify({
        "chave": chave_nome,
        "alunos": [{
            "nome": a["nome"],
            "matricula": a["matricula"],
            "pokemon_id": a["pokemon_id"],
            "shiny": a["shiny"],
            "valor": chave(a),
            "rotulo": rotulo(chave(a)),
        } for a in largada],
        "pistas": pistas,
    })


@app.get("/api/arvores/benchmark")
def api_benchmark_arvores():
    n = max(100, min(int(request.args.get("n", 10000)), len(Estado.base.alunos())))
    ordem = request.args.get("ordem", "crescente")
    if ordem not in ("crescente", "aleatoria"):
        return jsonify({"erro": "Ordem inválida."}), 400
    matriculas = [int(a["matricula"]) for a in Estado.base.alunos()]
    inicio = time.perf_counter()
    r = benchmark_arvores.rodar(matriculas, n, ordem)
    r["tempo_total_ms"] = round((time.perf_counter() - inicio) * 1000)
    return jsonify(r)


# ---- fluxo do curso (grafo de pré-requisitos) ----

def disciplina_json(codigo):
    return {**FLUXO.info[codigo], "pre": FLUXO.pre_requisitos(codigo),
            "creditos_minimos": FLUXO.minimos.get(codigo, 0),
            "altura": FLUXO.altura[codigo]}


def plano_json(plano):
    """Semestres do plano com o período de cada um (começa no atual)."""
    return [{
        "periodo": periodo_texto(periodo(dados.ANO_ATUAL, dados.SEMESTRE_ATUAL, i)),
        "disciplinas": sem,
        "creditos": FLUXO.creditos(sem),
    } for i, sem in enumerate(plano["semestres"])]


def formatura(plano):
    if not plano["semestres"]:
        return None
    return periodo_texto(periodo(dados.ANO_ATUAL, dados.SEMESTRE_ATUAL,
                                 len(plano["semestres"]) - 1))


def resumo_fluxo(aluno):
    h = HISTORICOS.de(aluno)
    if h is None:
        return None
    plano = FLUXO.planejar(h["aprovadas"])
    return {
        "creditos": h["creditos"],
        "total": FLUXO.total_creditos,
        "liberadas": len(FLUXO.liberadas(h["aprovadas"])),
        "formatura": formatura(plano),
        "semestres_restantes": len(plano["semestres"]),
    }


def ler_limite():
    try:
        return int(request.args.get("limite", LIMITE_PADRAO))
    except ValueError:
        return LIMITE_PADRAO


@app.get("/api/fluxo")
def api_fluxo():
    """O grafo inteiro: disciplinas (vértices), pré-requisitos (arestas) e o
    caminho crítico do curso do zero."""
    caminho = caminho_do_zero(FLUXO)
    return jsonify({
        "curso": dados.CURSO_FLUXO,
        "total_creditos": FLUXO.total_creditos,
        "disciplinas": [disciplina_json(c) for c in FLUXO.info],
        "arestas": [[u, v] for u, v, _ in FLUXO.grafo.arestas()],
        "caminho_critico": caminho,
    })


@app.get("/api/fluxo/aluno/<matricula>")
def api_fluxo_aluno(matricula):
    """Situação do aluno no fluxo e o plano até a formatura.

    ?limite=28            créditos por semestre
    ?reprovar=FGA0030,... simula reprovar essas no período atual"""
    aluno = Estado.base.por_matricula(so_digitos(matricula))[0]
    if aluno is None:
        return jsonify({"erro": "Aluno não encontrado."}), 404
    h = HISTORICOS.de(aluno)
    if h is None:
        return jsonify({"erro": f"{aluno['nome']} é de {aluno['curso']}: "
                                f"só {dados.CURSO_FLUXO} tem fluxo cadastrado.",
                        "aluno": aluno_json(aluno)}), 400
    limite = ler_limite()
    reprovar = [c for c in request.args.get("reprovar", "").split(",") if c in FLUXO.info]
    aprovadas = h["aprovadas"]
    try:
        FLUXO.grafo.metricas.zerar()
        base = FLUXO.planejar(aprovadas, limite)
        custo = FLUXO.grafo.metricas.como_dict()
        simulado = FLUXO.planejar(aprovadas, limite, reprovar=reprovar) if reprovar else None
    except ErroFluxo as erro:
        return jsonify({"erro": str(erro)}), 400

    liberadas = set(FLUXO.liberadas(aprovadas))
    situacao = {}
    for c in FLUXO.info:
        if c in aprovadas:
            situacao[c] = "aprovada"
        elif c in liberadas:
            situacao[c] = "liberada"
        else:
            situacao[c] = "bloqueada"
    pedidos = {s["turma"]["codigo"]: {k: v for k, v in s.items() if k != "turma"}
               for s in solicitacoes_do_aluno(aluno["matricula"])}
    plano = simulado or base
    return jsonify({
        "aluno": aluno_json(aluno),
        "creditos": h["creditos"],
        "total_creditos": FLUXO.total_creditos,
        "historico": h["registros"],
        "situacao": situacao,
        "pedidos": pedidos,
        "limite": limite,
        "reprovar": reprovar,
        "plano": plano_json(plano),
        "travadas": plano["travadas"],
        "caminho_critico": plano["caminho_critico"],
        "folga": plano["folga"],
        "minimo_semestres": plano["minimo_semestres"],
        "formatura": formatura(plano),
        "formatura_sem_reprovar": formatura(base),
        "custo": custo,
    })


@app.get("/api/fluxo/disciplina/<codigo>")
def api_fluxo_disciplina(codigo):
    """BFS para frente (o que depende) e para trás (o que vem antes)."""
    if codigo not in FLUXO.info:
        abort(404, "Disciplina não está no fluxo")
    FLUXO.grafo.metricas.zerar()
    dependentes = FLUXO.dependentes(codigo)
    ida = FLUXO.grafo.metricas.como_dict()
    FLUXO.grafo.metricas.zerar()
    requisitos = FLUXO.requisitos(codigo)
    volta = FLUXO.grafo.metricas.como_dict()
    return jsonify({
        "disciplina": disciplina_json(codigo),
        "dependentes": dependentes,
        "requisitos": requisitos,
        "custo": {"dependentes": ida, "requisitos": volta},
    })


@app.get("/api/fluxo/testar-pre-requisito")
def api_testar_pre_requisito():
    """"E se a disciplina `para` passasse a exigir `de`?" Monta o fluxo de novo
    com essa aresta a mais e roda a DFS procurando ciclo."""
    de, para = request.args.get("de", ""), request.args.get("para", "")
    if de not in FLUXO.info or para not in FLUXO.info:
        return jsonify({"erro": "Escolha duas disciplinas do fluxo."}), 400
    disciplinas = [(c, n, cr, s, t, pre + [de] if c == para and de not in pre else pre)
                   for c, n, cr, s, t, pre in curriculo.DISCIPLINAS]
    try:
        novo = Fluxo(disciplinas)
    except ErroFluxo:
        g = FLUXO.grafo.subgrafo(FLUXO.info)
        g.adicionar_aresta(de, para)
        ciclo = encontrar_ciclo(g)
        return jsonify({"valido": False, "ciclo": ciclo,
                        "custo": g.metricas.como_dict()})
    return jsonify({"valido": True, "minimo_semestres": len(caminho_do_zero(novo)),
                    "minimo_atual": len(caminho_do_zero(FLUXO)),
                    "custo": novo.grafo.metricas.como_dict()})


def caminho_do_zero(fluxo):
    return fluxo.planejar(set())["caminho_critico"]


# ---- choque de horários (coloração do grafo de conflitos) ----

def montar_grade():
    """Grafo de conflitos com os matriculados de agora (muda a cada
    trancamento ou pedido, então é montado a cada consulta: 16 turmas)."""
    return horarios.GradeHorarios(Estado.turmas, {c: f.matriculados.keys()
                                                  for c, f in Estado.filas.items()})


@app.get("/api/horarios")
def api_horarios():
    """O grafo de conflitos, os choques da grade atual, a grade nova de cada
    algoritmo de coloração e o limite inferior (clique máximo)."""
    grade = montar_grade()
    atual = grade.horarios_atuais()
    choques = grade.choques(atual)
    por_aluno = grade.choques_por_aluno(atual)
    # alunos com mais choques primeiro, para servir de exemplo na tela
    exemplos = []
    for m in sorted(por_aluno, key=lambda m: (-por_aluno[m], m))[:6]:
        aluno = Estado.base.por_matricula(m)[0]
        if aluno:
            exemplos.append({**aluno_json(aluno), "choques": por_aluno[m]})
    usados = sorted(set(horarios.HORARIOS) | set(atual.values()),
                    key=lambda h: (h not in horarios.HORARIOS,
                                   horarios.HORARIOS.index(h) if h in horarios.HORARIOS else 0, h))
    return jsonify({
        "turmas": [{
            **t,
            "matriculados": len(Estado.filas[t["codigo"]].matriculados),
            "grau": grade.grafo.grau_saida(t["codigo"]),
            "semestre": FLUXO.info[t["codigo"]]["semestre"] if t["codigo"] in FLUXO.info else None,
        } for t in Estado.turmas],
        "arestas": [[u, v, p] for u, v, p in grade.grafo.arestas()],
        "alunos": len(grade.turmas_do_aluno),
        "alunos_em_varias": sum(1 for c in grade.turmas_do_aluno.values() if len(c) > 1),
        "atual": {
            "horario": atual,
            "horarios_usados": len(set(atual.values())),
            "choques": [[u, v, p] for u, v, p in sorted(choques, key=lambda a: -a[2])],
            "alunos_com_choque": len(por_aluno),
            "alunos_por_horario": grade.alunos_com_choque_por_horario(atual),
        },
        "coloracoes": {a: grade.colorir(a) for a in horarios.ALGORITMOS},
        "clique": grade.limite_inferior(),
        "horarios": [{"codigo": h, "descricao": horarios.descrever(h)} for h in usados],
        "exemplos": exemplos,
    })


@app.get("/api/horarios/aluno/<matricula>")
def api_horarios_aluno(matricula):
    """A grade de um aluno: o horário de cada turma dele hoje e nas grades
    novas, e com quais das outras turmas dele cada uma choca."""
    aluno = Estado.base.por_matricula(so_digitos(matricula))[0]
    if aluno is None:
        return jsonify({"erro": "Aluno não encontrado."}), 404
    grade = montar_grade()
    grades = {"atual": grade.horarios_atuais(),
              **{a: grade.colorir(a)["horario"] for a in horarios.ALGORITMOS}}
    turmas = grade.do_aluno(aluno["matricula"], grades)
    info = {t["codigo"]: t for t in Estado.turmas}
    for t in turmas:
        t["disciplina"] = info[t["codigo"]]["disciplina"]
        t["professor"] = info[t["codigo"]]["professor"]
    return jsonify({
        "aluno": aluno_json(aluno),
        "turmas": turmas,
        "solicitacoes": len(solicitacoes_do_aluno(aluno["matricula"])),
    })


@app.post("/api/horarios/aplicar")
def api_horarios_aplicar():
    """Troca o horário das turmas pelo da grade colorida e salva."""
    corpo = request.get_json(force=True)
    algoritmo = corpo.get("algoritmo")
    if algoritmo not in horarios.ALGORITMOS:
        return jsonify({"erro": "Algoritmo desconhecido."}), 400
    with trava:
        nova = montar_grade().colorir(algoritmo)
        for t in Estado.turmas:
            t["horario"] = nova["horario"][t["codigo"]]
        dados.salvar_turmas(Estado.turmas)
    return jsonify({"mudaram": nova["mudam"], "cores": nova["cores"]})


@app.post("/api/horarios/sortear")
def api_horarios_sortear():
    """Volta ao jeito antigo: cada turma com um horário sorteado."""
    with trava:
        for t in Estado.turmas:
            t["horario"] = random.choice(dados.HORARIOS)
        dados.salvar_turmas(Estado.turmas)
    return jsonify({"ok": True})


carregar()

if __name__ == "__main__":
    app.run(debug=False, threaded=True)
