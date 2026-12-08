"""Geração e persistência da base (alunos, turmas e pedidos de matrícula).

A parte de alunos/CPF veio do trabalho 1 (G31_Busca); aqui o aluno ganhou IRA
e um Pokémon, e entraram as turmas e os pedidos de matrícula.
"""

import csv
import os
import random
from datetime import datetime, timedelta

import curriculo
from ordenacao import merge_sort

PASTA = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data")
ARQ_ALUNOS = os.path.join(PASTA, "alunos.csv")
ARQ_TURMAS = os.path.join(PASTA, "turmas.csv")
ARQ_PEDIDOS = os.path.join(PASTA, "pedidos.csv")
ARQ_EVENTOS = os.path.join(PASTA, "eventos.csv")  # o que aconteceu depois do processamento

CAMPOS_ALUNO = ["matricula", "nome", "cpf", "idade", "curso", "telefone", "ira", "pokemon_id", "shiny"]
CAMPOS_TURMA = ["codigo", "disciplina", "professor", "horario", "vagas"]
CAMPOS_PEDIDO = ["id", "matricula", "turma", "timestamp"]
CAMPOS_EVENTO = ["id", "tipo", "turma", "matricula", "timestamp"]  # tipo: pedido/trancar/desistir

# período letivo atual - é a partir dele que se calcula em que semestre o aluno está
ANO_ATUAL, SEMESTRE_ATUAL = 2026, 2
CURSO_FLUXO = curriculo.CURSO  # curso que tem o fluxo (grafo de pré-requisitos)
SEMESTRE_FORMANDO = 9  # a partir do 9º semestre o aluno conta como formando
TOTAL_POKEMON = 1025
CHANCE_SHINY = 1 / 50  # nos jogos é bem mais raro, mas aqui é pra aparecer de vez em quando

# alunos que sempre existem na base (sem CPF: ele é sorteado como o dos outros)
ALUNOS_FIXOS = [
    {
        "matricula": "222006113",
        "nome": "João Marcos Moraes de Andrade",
        "idade": 22,
        "curso": "Engenharia de Software",
        "telefone": "(61) 90000-0000",
        "ira": 4.2,
        "pokemon_id": 133,  # Eevee
        "shiny": 1,
        "turmas": ["FGA0030", "FGA0124"],  # sempre pede essas no período de matrícula
        "adiadas": ["FGA0030", "FGA0124"],  # foi deixando para depois (histórico simulado)
        "optativas": ["OPT03", "OPT04"],    # optativas a mais que já fez
    },
]

NOMES = ["Ana", "Bruno", "Carla", "Diego", "Elisa", "Fábio", "Gabriela", "Hugo",
         "Isabela", "João", "Karina", "Lucas", "Mariana", "Nicolas", "Olivia",
         "Pedro", "Rafael", "Sofia", "Thiago", "Victor", "Ash", "Misty", "Brock"]
SOBRENOMES = ["Silva", "Costa", "Souza", "Alves", "Lima", "Dias", "Martins",
              "Rocha", "Pereira", "Nunes", "Gomes", "Barros", "Teixeira", "Ketchum"]
CURSOS = ["Ciência da Computação", "Engenharia de Software", "Engenharia Elétrica",
          "Direito", "Medicina", "Administração", "Psicologia", "Física",
          "Matemática", "Design", "Economia"]

# turmas abertas neste período (os nomes e créditos vêm do fluxo do curso)
DISCIPLINAS = [
    ("FGA0030", "Prof. Carvalho"),
    ("FGA0003", "Prof. Elm"),
    ("FGA0124", "Prof. Birch"),
    ("FGA0137", "Prof. Rowan"),
    ("FGA0173", "Profa. Juniper"),
    ("FGA0313", "Prof. Sycamore"),
    ("FGA0208", "Prof. Kukui"),
    ("FGA0242", "Profa. Magnolia"),
    ("MAT0025", "Profa. Ivy"),
    ("FGA0157", "Prof. Willow"),
    ("IFD0171", "Profa. Sada"),
    ("FGA0158", "Prof. Turo"),
    ("FGA0314", "Prof. Carvalho"),
    ("FGA0315", "Prof. Elm"),
    ("FGA0211", "Profa. Juniper"),
    ("FGA0170", "Prof. Kukui"),
]
HORARIOS = ["24M12", "35M34", "24T23", "35T45", "246N12", "35M12", "24T45", "6M1234"]


# ---- matrícula e semestre ----

def gerar_matricula(ano, semestre, sequencial):
    aa = str(ano)[-2:].zfill(2)
    seq = str(sequencial).zfill(5)
    return f"{aa}{semestre}0{seq}"


def semestre_cursando(matricula):
    """A matrícula começa com ano (2 dígitos) + semestre de ingresso, então dá
    pra saber em que semestre o aluno está sem guardar isso em lugar nenhum."""
    ano = 2000 + int(matricula[:2])
    sem = int(matricula[2])
    return (ANO_ATUAL - ano) * 2 + (SEMESTRE_ATUAL - sem) + 1


def eh_formando(matricula):
    return semestre_cursando(matricula) >= SEMESTRE_FORMANDO


# ---- CPF: a chave secundária da base (igual ao trabalho 1) ----

def so_digitos(texto):
    return "".join(c for c in texto if c.isdigit())


def formatar_cpf(digitos):
    return f"{digitos[:3]}.{digitos[3:6]}.{digitos[6:9]}-{digitos[9:]}"


def digito_verificador(digitos, peso_inicial):
    soma = sum(int(d) * peso for d, peso in zip(digitos, range(peso_inicial, 1, -1)))
    resto = (soma * 10) % 11
    return 0 if resto == 10 else resto


def cpf_valido(cpf):
    digitos = so_digitos(cpf)
    if len(digitos) != 11 or digitos == digitos[0] * 11:
        return False
    d1 = digito_verificador(digitos[:9], 10)
    d2 = digito_verificador(digitos[:9] + str(d1), 11)
    return digitos[9:] == f"{d1}{d2}"


def gerar_cpf(usados):
    while True:
        nove = str(random.randint(0, 999_999_999)).zfill(9)
        d1 = digito_verificador(nove, 10)
        d2 = digito_verificador(nove + str(d1), 11)
        digitos = f"{nove}{d1}{d2}"
        if digitos not in usados:
            usados.add(digitos)
            return formatar_cpf(digitos)


def gerar_ira():
    # a maioria fica no meio, pouca gente perto de 0 ou de 5; sorteia de novo
    # se sair da faixa (cortar em 5 deixaria muita gente empatada com 5,0000)
    while True:
        ira = random.gauss(3.2, 0.9)
        if 0.0 <= ira <= 5.0:
            return round(ira, 4)


# ---- alunos ----

def gerar_alunos(qtd, ano_inicio=2021):
    periodos = [(ano, sem) for ano in range(ano_inicio, ANO_ATUAL + 1) for sem in (1, 2)
                if (ano, sem) <= (ANO_ATUAL, SEMESTRE_ATUAL)]
    contador = {}
    cpfs_usados = set()
    fixas = {a["matricula"] for a in ALUNOS_FIXOS}
    base = [_aluno_fixo(a, cpfs_usados) for a in ALUNOS_FIXOS]
    while len(base) < qtd:
        ano, semestre = random.choice(periodos)
        contador[(ano, semestre)] = contador.get((ano, semestre), 0) + 1
        matricula = gerar_matricula(ano, semestre, contador[(ano, semestre)])
        if matricula in fixas:
            continue  # essa matrícula já é de um aluno fixo
        base.append({
            "matricula": matricula,
            "nome": f"{random.choice(NOMES)} {random.choice(SOBRENOMES)}",
            "cpf": gerar_cpf(cpfs_usados),
            "idade": random.randint(17, 35),
            "curso": random.choice(CURSOS),
            "telefone": f"(61) 9{random.randint(1000, 9999)}-{random.randint(1000, 9999)}",
            "ira": gerar_ira(),
            "pokemon_id": random.randint(1, TOTAL_POKEMON),
            "shiny": int(random.random() < CHANCE_SHINY),
        })
    random.shuffle(base)
    return base


def _aluno_fixo(fixo, cpfs_usados):
    aluno = {c: fixo[c] for c in CAMPOS_ALUNO if c in fixo}
    aluno["cpf"] = gerar_cpf(cpfs_usados)
    return aluno


def garantir_fixos(base):
    """Bases salvas antes dos alunos fixos existirem: coloca eles no lugar de
    quem estiver com a mesma matrícula. Devolve True se a base mudou."""
    faltando = [f for f in ALUNOS_FIXOS
                if not any(r["matricula"] == f["matricula"] and r["nome"] == f["nome"] for r in base)]
    if not faltando:
        return False
    fixas = {f["matricula"] for f in faltando}
    base[:] = [r for r in base if r["matricula"] not in fixas]
    usados = {so_digitos(r["cpf"]) for r in base}
    base.extend(_aluno_fixo(f, usados) for f in faltando)
    return True


def _salvar(caminho, campos, linhas):
    os.makedirs(PASTA, exist_ok=True)
    with open(caminho, "w", newline="", encoding="utf-8") as arq:
        escritor = csv.DictWriter(arq, fieldnames=campos)
        escritor.writeheader()
        escritor.writerows(linhas)


def _carregar(caminho):
    with open(caminho, "r", newline="", encoding="utf-8") as arq:
        return list(csv.DictReader(arq))


def salvar_alunos(base):
    _salvar(ARQ_ALUNOS, CAMPOS_ALUNO, base)


def carregar_alunos():
    base = _carregar(ARQ_ALUNOS)
    for r in base:
        r["idade"] = int(r["idade"])
        r["ira"] = float(r["ira"])
        r["pokemon_id"] = int(r["pokemon_id"])
        r["shiny"] = int(r.get("shiny") or 0)  # CSVs antigos não têm a coluna
    return base


# ---- turmas e pedidos de matrícula ----

def gerar_turmas():
    nomes = {d[0]: d[1] for d in curriculo.DISCIPLINAS}
    turmas = []
    for codigo, professor in DISCIPLINAS:
        turmas.append({
            "codigo": codigo,
            "disciplina": nomes[codigo],
            "professor": professor,
            "horario": random.choice(HORARIOS),
            "vagas": random.choice([25, 30, 40, 45, 50, 60]),
        })
    return turmas


def salvar_turmas(turmas):
    _salvar(ARQ_TURMAS, CAMPOS_TURMA, turmas)


def carregar_turmas():
    turmas = _carregar(ARQ_TURMAS)
    for t in turmas:
        t["vagas"] = int(t["vagas"])
    return turmas


def inicio_periodo_matricula():
    return datetime(ANO_ATUAL, 7 if SEMESTRE_ATUAL == 2 else 2, 20, 8, 0, 0)


FRACAO_GRADE = 0.5  # metade dos pedidos vem de alunos pedindo a grade inteira


def pedidos_por_grade(alunos, turmas, grade, meta):
    """Alunos que pedem várias turmas de uma vez: cada um pede o que `grade`
    devolve para ele (só o que tem turma aberta). Sorteia alunos até juntar
    `meta` pedidos. Devolve {código da turma: [alunos]}."""
    abertas = {t["codigo"] for t in turmas}
    fixas = {a["matricula"] for a in ALUNOS_FIXOS}
    por_turma = {c: [] for c in abertas}
    total = 0
    for aluno in random.sample(alunos, len(alunos)):
        if total >= meta:
            break
        if aluno["matricula"] in fixas:
            continue
        for codigo in set(grade(aluno)) & abertas:
            por_turma[codigo].append(aluno)
            total += 1
    return por_turma


def gerar_pedidos(alunos, turmas, proximo_id=1, fator=(1.4, 3.0), pode_pedir=None, grade=None):
    """Simula o período de matrícula: cada turma recebe mais pedidos do que
    vagas (entre 1,4x e 3x), de alunos sorteados, em horários espalhados por
    3 dias. Cada pedido tem um timestamp único - é o último critério de
    desempate, então não pode haver dois iguais.

    pode_pedir(aluno, codigo): se vier, quem não pode cursar a disciplina
    (falta pré-requisito ou já passou) não pede.

    grade(aluno): se vier, parte dos pedidos (FRACAO_GRADE) vem de alunos que
    pedem a grade do semestre inteira, como na matrícula de verdade. Sem isso
    cada turma sorteia seus alunos entre todos, e quase ninguém cai em duas
    turmas - aí não existe choque de horário para resolver."""
    inicio = inicio_periodo_matricula()
    pedidos = []
    usados = set()
    fixas = {a["matricula"] for a in ALUNOS_FIXOS}
    demanda = {t["codigo"]: int(t["vagas"] * random.uniform(*fator)) for t in turmas}
    da_grade = {}
    if grade is not None:
        da_grade = pedidos_por_grade(alunos, turmas, grade, sum(demanda.values()) * FRACAO_GRADE)
    for turma in turmas:
        escolhidos = list(da_grade.get(turma["codigo"], []))
        ja = {a["matricula"] for a in escolhidos}
        qtd = max(0, demanda[turma["codigo"]] - len(escolhidos))
        escolhidos += [a for a in random.sample(alunos, qtd)
                       if a["matricula"] not in fixas and a["matricula"] not in ja
                       and (pode_pedir is None or pode_pedir(a, turma["codigo"]))]
        escolhidos += [a for a in ALUNOS_FIXOS if turma["codigo"] in a["turmas"]]
        for aluno in escolhidos:
            segundos = random.randint(0, 3 * 24 * 3600)
            while segundos in usados:
                segundos += 1
            usados.add(segundos)
            pedidos.append({
                "matricula": aluno["matricula"],
                "turma": turma["codigo"],
                "timestamp": (inicio + timedelta(seconds=segundos)).isoformat(),
            })
    # os ids seguem a ordem de chegada, como num sistema de verdade
    pedidos = merge_sort(pedidos, chave=lambda p: p["timestamp"])
    for i, p in enumerate(pedidos):
        p["id"] = proximo_id + i
    return pedidos


def salvar_pedidos(pedidos):
    _salvar(ARQ_PEDIDOS, CAMPOS_PEDIDO, pedidos)


def carregar_pedidos():
    pedidos = _carregar(ARQ_PEDIDOS)
    for p in pedidos:
        p["id"] = int(p["id"])
    return pedidos


def salvar_eventos(eventos):
    _salvar(ARQ_EVENTOS, CAMPOS_EVENTO, eventos)


def carregar_eventos():
    if not os.path.exists(ARQ_EVENTOS):
        return []
    eventos = _carregar(ARQ_EVENTOS)
    for e in eventos:
        e["id"] = int(e["id"])
    return eventos
