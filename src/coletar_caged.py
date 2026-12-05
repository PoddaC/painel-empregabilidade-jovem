"""
coletar_caged.py - saldo de empregos formais (Novo Caged / MTE), das planilhas oficiais.

Roda SEPARADO do app, como as outras coletas:
    python -m src.coletar_caged                       # le as planilhas em data/raw/caged/
    python -m src.coletar_caged --pasta "C:\\caminho\\da\\pasta"

Fonte:   Ministerio do Trabalho e Emprego - Novo Caged, "3-tabelas_<mes> de <ano>.xlsx",
         publicado todo mes em
         https://www.gov.br/trabalho-e-emprego/pt-br/acesso-a-informacao/acoes-e-programas/programas-projetos-acoes-obras-e-atividades/estatisticas-trabalho/novo-caged
Licenca: dados publicos do MTE (citar a fonte).

Por que planilha e nao API: o Novo Caged nao tem API. O painel oficial e um
Power BI (os numeros nem existem no HTML) e os microdados saem por FTP. A
planilha mensal e a forma oficial mais simples: baixa-se UMA por mes (pasta do
Google Drive linkada na pagina acima) e este script faz o resto.

O que sai de cada planilha:
    Tabela 4    saldo do MES por UF x grupamento de atividade (sem ajustes)
    Tabela 6.1  serie mensal por grupamento, desde jan/2020 (com ajustes)
    Tabela 7.1  serie mensal por Brasil, Grande Regiao e UF, desde jan/2020 (com ajustes)
As series 6.1 e 7.1 trazem o historico inteiro, entao so a planilha MAIS RECENTE
e usada para elas. A Tabela 4 so tem um mes, entao ela e lida de TODAS.

Limite: as tabelas nao trazem idade. O saldo e de todas as idades; o recorte
"jovem" do painel continua vindo do IBGE.

Saidas:
    data/processed/caged_serie_uf.csv      (Tabela 7.1)
    data/processed/caged_serie_setor.csv   (Tabela 6.1)
    data/processed/caged_uf_setor.csv      (Tabela 4 de cada mes)
"""

import argparse
import csv
import re
import sys
import unicodedata
from datetime import datetime
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent
RAW_CAGED = BASE / "data" / "raw" / "caged"
PROCESSED = BASE / "data" / "processed"
CSV_SERIE_UF = PROCESSED / "caged_serie_uf.csv"
CSV_SERIE_SETOR = PROCESSED / "caged_serie_setor.csv"
CSV_UF_SETOR = PROCESSED / "caged_uf_setor.csv"

MESES = {"janeiro": 1, "fevereiro": 2, "marco": 3, "abril": 4, "maio": 5, "junho": 6,
         "julho": 7, "agosto": 8, "setembro": 9, "outubro": 10, "novembro": 11, "dezembro": 12}

REGIOES = {"norte", "nordeste", "sudeste", "sul", "centro-oeste"}

# Os 5 grupamentos do MTE (e o total), com o nome curto que o MTE usa nos graficos.
SETORES = ["Total", "Agropecuária", "Indústria", "Construção", "Comércio", "Serviços"]

# As 21 secoes da CNAE 2.0, do nome oficial (como vem na planilha) para um nome
# curto que diga a quem decide QUE TRABALHO e esse. "Servicos" sozinho nao diz:
# em 12 meses ele lidera em todos os estados; o que muda entre eles e a secao.
SECOES_OFICIAIS = {
    "Agricultura, pecuária, produção florestal, pesca e aquicultura": "Agropecuária",
    "Indústrias Extrativas": "Mineração e petróleo",
    "Indústrias de Transformação": "Indústria de transformação",
    "Eletricidade e Gás": "Eletricidade e gás",
    "Água, Esgoto, Atividades de Gestão de Resíduos e Descontaminação": "Água, esgoto e resíduos",
    "Construção": "Construção",
    "Comércio; reparação de veículos automotores e motocicletas": "Comércio",
    "Transporte, armazenagem e correio": "Logística e transporte",
    "Alojamento e alimentação": "Restaurantes e hotéis",
    "Informação e Comunicação": "Tecnologia e comunicação",
    "Atividades Financeiras, de Seguros e Serviços Relacionados": "Bancos e seguros",
    "Atividades Imobiliárias": "Imobiliário",
    "Atividades Profissionais, Científicas e Técnicas": "Serviços técnicos e profissionais",
    "Atividades Administrativas e Serviços Complementares": "Apoio administrativo e terceirização",
    "Administração Pública, Defesa e Seguridade Social": "Administração pública",
    "Educação": "Educação",
    "Saúde Humana e Serviços Sociais": "Saúde e assistência social",
    "Serviços domésticos": "Serviços domésticos",
    "Artes, Cultura, Esporte e Recreação": "Cultura, esporte e lazer",
    "Outras Atividades de Serviços": "Outros serviços",
    "Organismos Internacionais e Outras Instituições Extraterritoriais": "Organismos internacionais",
}

CAMPOS_SERIE_UF = ["competencia", "nivel", "localidade", "estoque", "admissoes",
                   "desligamentos", "saldo", "serie", "arquivo", "coletado_em"]
CAMPOS_SERIE_SETOR = ["competencia", "setor", "estoque", "admissoes",
                      "desligamentos", "saldo", "serie", "arquivo", "coletado_em"]
CAMPOS_UF_SETOR = ["competencia", "uf", "grupamento", "secao", "secao_oficial", "saldo",
                   "serie", "arquivo", "coletado_em"]


def _norm(s):
    """Sem acento, minusculo, sem espaco nas pontas e sem asteriscos de nota."""
    s = unicodedata.normalize("NFKD", str(s)).encode("ascii", "ignore").decode()
    return s.replace("*", "").strip().lower()


# -------------------------------------------------------------------
# 1. Funcoes puras: recebem linhas (tuplas), devolvem dicts. Testaveis.
# -------------------------------------------------------------------
def setor_curto(nome):
    """'Comércio; reparação de...' -> 'Comércio'. Secao CNAE ou outra linha -> None."""
    n = _norm(nome)
    if n == "total":
        return "Total"
    if n.startswith("agricultura"):
        return "Agropecuária"
    if n == "industria geral":
        return "Indústria"
    if n == "construcao":
        return "Construção"
    if n.startswith("comercio"):
        return "Comércio"
    if n == "servicos":
        return "Serviços"
    return None


_SECOES = {_norm(oficial): curto for oficial, curto in SECOES_OFICIAIS.items()}


def secao_curta(nome):
    """Nome oficial da secao CNAE -> nome curto. Grupamento, subgrupo ou outra linha -> None.
    (Agropecuaria, Construcao e Comercio sao grupamento E secao ao mesmo tempo.)"""
    return _SECOES.get(_norm(nome))


def competencia(rotulo):
    """'Outubro/2026' -> '2026-10'. Qualquer outro rotulo (ex.: 'Acumulado do Ano') -> None."""
    m = re.fullmatch(r"([a-z]+)/(\d{4})", _norm(rotulo))
    if not m or m.group(1) not in MESES:
        return None
    return f"{m.group(2)}-{MESES[m.group(1)]:02d}"


def competencia_do_titulo(titulo):
    """'TABELA 4 - SALDO ... EM OUTUBRO DE 2026 - SEM AJUSTES' -> '2026-10'."""
    m = re.search(r"\bem ([a-z]+) de (\d{4})", _norm(titulo))
    if not m or m.group(1) not in MESES:
        return None
    return f"{m.group(2)}-{MESES[m.group(1)]:02d}"


def inteiro(valor):
    """O MTE usa '-' para zero. Numero -> int; '-' -> 0; o resto -> None."""
    if isinstance(valor, (int, float)):
        return int(round(valor))
    if isinstance(valor, str) and valor.strip() == "-":
        return 0
    return None


def _campo(rotulo):
    n = _norm(rotulo)
    for chave in ("estoque", "admissoes", "desligamentos", "saldo"):
        if n.startswith(chave):
            return chave
    return None  # 'Variacao Relativa (%)' e o que mais vier


def ler_serie(linhas, ate=None):
    """
    Tabelas 6.1 e 7.1: uma linha por grupamento (ou localidade), e as colunas em
    blocos por mes (Estoque, Admissoes, Desligamentos, Saldos, Variacao).

    Devolve [{nome, competencia, estoque, admissoes, desligamentos, saldo}].
    Para na linha 'Fonte: ...' (o rodape de notas).
    """
    linhas = list(linhas)
    cab = next((i for i, l in enumerate(linhas)
                if len(l) > 1 and l[1] and _norm(l[1]).startswith(("grupamento", "regiao"))), None)
    if cab is None:
        raise ValueError("cabecalho ('Grupamento...' ou 'Região e UF') nao encontrado.")
    meses, campos = linhas[cab], linhas[cab + 1]

    colunas, mes_atual = {}, None
    for j, rotulo in enumerate(meses):
        if rotulo is not None:
            mes_atual = competencia(rotulo)
        campo = _campo(campos[j]) if j < len(campos) and campos[j] else None
        if mes_atual and campo:
            colunas[j] = (mes_atual, campo)
    if not colunas:
        raise ValueError("nenhuma coluna de mes ('Janeiro/2020'...) encontrada.")

    saida = []
    for l in linhas[cab + 2:]:
        nome = l[1] if len(l) > 1 else None
        if not nome:
            continue
        if _norm(nome).startswith("fonte"):
            break
        por_mes = {}
        for j, (mes, campo) in colunas.items():
            if ate and mes > ate:
                continue
            valor = inteiro(l[j]) if j < len(l) else None
            if valor is not None:
                por_mes.setdefault(mes, {})[campo] = valor
        for mes, valores in sorted(por_mes.items()):
            saida.append({"nome": str(nome).replace("*", "").strip(), "competencia": mes,
                          **{c: valores.get(c) for c in ("estoque", "admissoes", "desligamentos", "saldo")}})
    return saida


def ler_tabela4(linhas):
    """
    Tabela 4: saldo do mes por grupamento e secao CNAE (linhas) x UF (colunas).
    Devolve (competencia_do_titulo, [{uf, grupamento, secao, secao_oficial, saldo}],
    diferencas). Sai uma linha por SECAO; o grupamento e a soma das suas secoes.
    diferencas lista o que nao fecha: soma das UFs contra a coluna Total, soma
    das secoes contra a linha Total de cada UF, e secoes que nao vieram.

    O mes do TITULO nao e confiavel sozinho: a planilha de outubro/2025 do MTE
    traz os dados de outubro com o titulo "setembro de 2025". Por isso o main()
    usa o ultimo mes da Tabela 7 da mesma planilha e so confere com o titulo.
    """
    linhas = list(linhas)
    titulo = next((l[1] for l in linhas if len(l) > 1 and l[1] and "TABELA 4" in str(l[1]).upper()), "")
    comp = competencia_do_titulo(titulo)  # pode vir None; quem chama confere com a serie

    cab = next((i for i, l in enumerate(linhas)
                if any(c and _norm(c) == "rondonia" for c in l)), None)
    if cab is None:
        raise ValueError("a linha com os nomes das UFs nao foi encontrada.")
    ufs = {j: str(c).strip() for j, c in enumerate(linhas[cab]) if c and j >= 2}

    saida, diferencas = [], []
    grupamento = None
    total_por_uf, secoes_por_uf, achadas = {}, {}, set()
    for l in linhas[cab + 1:]:
        nome = l[1] if len(l) > 1 else None
        if not nome:
            continue
        if _norm(nome).startswith("fonte"):
            break
        setor, secao = setor_curto(nome), secao_curta(nome)
        sem_setor = _norm(nome).startswith("nao identificado")
        if setor and setor != "Total":
            grupamento = setor  # as secoes vem logo abaixo do seu grupamento
        if sem_setor:
            # entra na conferencia (faz parte do Total), mas nao vira linha do CSV
            for j, uf in ufs.items():
                valor = inteiro(l[j]) if j < len(l) else None
                if valor is not None and _norm(uf) != "total":
                    secoes_por_uf[uf] = secoes_por_uf.get(uf, 0) + valor
            continue
        if setor is None and secao is None:
            continue  # subgrupo ('Outros servicos'...)

        soma, total = 0, None
        for j, uf in ufs.items():
            valor = inteiro(l[j]) if j < len(l) else None
            if valor is None:
                continue
            if _norm(uf) == "total":
                total = valor
                continue
            soma += valor
            if setor == "Total":
                total_por_uf[uf] = valor
            if secao:
                secoes_por_uf[uf] = secoes_por_uf.get(uf, 0) + valor
                if _norm(uf) != "nao identificado":
                    saida.append({"uf": uf, "grupamento": grupamento, "secao": secao,
                                  "secao_oficial": str(nome).strip(), "saldo": valor})
        if secao:
            achadas.add(secao)
        if total is not None and soma != total:
            diferencas.append(f"{secao or setor}: UFs somam {soma}, Total diz {total}")

    # as secoes de cada UF, somadas, tem de dar a linha Total da UF
    for uf, total in total_por_uf.items():
        if secoes_por_uf.get(uf, 0) != total:
            diferencas.append(f"{uf}: secoes somam {secoes_por_uf.get(uf, 0)}, Total diz {total}")
    faltam = set(SECOES_OFICIAIS.values()) - achadas
    if faltam:
        diferencas.append(f"secoes nao encontradas: {sorted(faltam)}")
    return comp, saida, diferencas


def ultima_competencia(linhas):
    """O mes de referencia de uma planilha: o ultimo mes da sua serie (Tabela 7)."""
    serie = ler_serie(linhas)
    return max(l["competencia"] for l in serie)


def nivel_da_localidade(nome):
    n = _norm(nome)
    if n == "brasil":
        return "Brasil"
    if n in REGIOES:
        return "Grande Região"
    if n.startswith("nao identificado"):
        return None
    return "UF"


# -------------------------------------------------------------------
# 2. Disco
# -------------------------------------------------------------------
def abrir(caminho):
    try:
        import openpyxl
    except ImportError:
        sys.exit("[erro] falta o openpyxl. Instale: pip install -r requirements-coleta.txt")
    return openpyxl.load_workbook(caminho, read_only=True, data_only=True)


def linhas_da_aba(wb, aba):
    if aba not in wb.sheetnames:
        raise ValueError(f"a aba '{aba}' nao existe (abas: {', '.join(wb.sheetnames)}).")
    return wb[aba].iter_rows(values_only=True)


def gravar(caminho, campos, linhas):
    PROCESSED.mkdir(parents=True, exist_ok=True)
    with caminho.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=campos)
        w.writeheader()
        w.writerows(linhas)


def main():
    p = argparse.ArgumentParser(description=__doc__.splitlines()[1])
    p.add_argument("--pasta", type=Path, default=RAW_CAGED,
                   help="pasta com as planilhas '3-tabelas_*.xlsx' (procura em subpastas)")
    args = p.parse_args()

    planilhas = sorted(args.pasta.rglob("*.xlsx"))
    planilhas = [x for x in planilhas if not x.name.startswith("~$")]  # arquivo temporario do Excel
    if not planilhas:
        sys.exit(f"[erro] nenhuma planilha .xlsx em {args.pasta}\n"
                 "       Baixe '3-tabelas_<mes> de <ano>.xlsx' na pagina do Novo Caged "
                 "(link no topo deste arquivo) e ponha nessa pasta.")
    carimbo = datetime.now().isoformat(timespec="seconds")

    # Tabela 4 de cada planilha -> saldo por UF x setor, mes a mes
    print(f"[1/3] Tabela 4 de {len(planilhas)} planilha(s)...")
    por_mes = {}
    for caminho in planilhas:
        wb = abrir(caminho)
        try:
            comp = ultima_competencia(linhas_da_aba(wb, "Tabela 7"))
            comp_titulo, linhas, diferencas = ler_tabela4(linhas_da_aba(wb, "Tabela 4"))
        except ValueError as e:
            sys.exit(f"[erro] {caminho.name}: {e}")
        finally:
            wb.close()
        if comp_titulo != comp:
            print(f"      [aviso] {caminho.name}: o titulo da Tabela 4 diz {comp_titulo}, "
                  f"a serie da planilha termina em {comp}. Usando {comp}.")
        for d in diferencas:
            print(f"      [aviso] {comp}: {d}")
        if comp in por_mes:
            print(f"      [aviso] {comp} aparece em duas planilhas; fica {caminho.name}.")
        por_mes[comp] = (caminho, linhas)
    uf_setor = [{"competencia": comp, **l, "serie": "sem ajustes",
                 "arquivo": caminho.name, "coletado_em": carimbo}
                for comp, (caminho, linhas) in sorted(por_mes.items()) for l in linhas]
    meses = sorted(por_mes)
    print(f"      {len(meses)} meses: {meses[0]} a {meses[-1]}")

    # Series 6.1 e 7.1: so da planilha mais recente (elas trazem o historico inteiro)
    recente_comp = meses[-1]
    recente = por_mes[recente_comp][0]
    print(f"[2/3] series com ajustes (6.1 e 7.1) de {recente.name}...")
    wb = abrir(recente)
    try:
        setor = ler_serie(linhas_da_aba(wb, "Tabela 6.1"), ate=recente_comp)
        uf = ler_serie(linhas_da_aba(wb, "Tabela 7.1"), ate=recente_comp)
    except ValueError as e:
        sys.exit(f"[erro] {recente.name}: {e}")
    finally:
        wb.close()

    serie_setor = []
    for l in setor:
        nome = setor_curto(l.pop("nome"))
        if nome:
            serie_setor.append({**l, "setor": nome, "serie": "com ajustes",
                                "arquivo": recente.name, "coletado_em": carimbo})
    serie_uf = []
    for l in uf:
        nome = l.pop("nome")
        nivel = nivel_da_localidade(nome)
        if nivel:
            serie_uf.append({**l, "nivel": nivel, "localidade": nome, "serie": "com ajustes",
                             "arquivo": recente.name, "coletado_em": carimbo})

    faltam = set(SETORES) - {l["setor"] for l in serie_setor}
    if faltam or len({l["localidade"] for l in serie_uf if l["nivel"] == "UF"}) != 27:
        sys.exit(f"[erro] a planilha mudou de formato (setores faltando: {sorted(faltam)}; "
                 "ou nao vieram 27 UFs). Nada foi gravado.")

    gravar(CSV_UF_SETOR, CAMPOS_UF_SETOR, uf_setor)
    gravar(CSV_SERIE_SETOR, CAMPOS_SERIE_SETOR, serie_setor)
    gravar(CSV_SERIE_UF, CAMPOS_SERIE_UF, serie_uf)
    print("[3/3] gravado:")
    print(f"      {CSV_UF_SETOR.relative_to(BASE)}      {len(uf_setor)} linhas")
    print(f"      {CSV_SERIE_SETOR.relative_to(BASE)}   {len(serie_setor)} linhas")
    print(f"      {CSV_SERIE_UF.relative_to(BASE)}      {len(serie_uf)} linhas")

    # Um resumo para conferir de olho contra o sumario executivo do MTE
    ultimo = [l for l in serie_setor if l["competencia"] == recente_comp]
    print(f"\nSaldo com ajustes em {recente_comp} (confira no sumario executivo do MTE):")
    for l in sorted(ultimo, key=lambda l: SETORES.index(l["setor"])):
        print(f"      {l['setor']:<13} {l['saldo']:>+10,}".replace(",", "."))


if __name__ == "__main__":
    main()
