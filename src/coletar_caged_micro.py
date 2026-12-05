"""
coletar_caged_micro.py - quem e contratado, em que setor: microdados do Novo Caged (MTE).

Roda SEPARADO do app, na sua maquina (o FTP do MTE nao abre no navegador, mas o
Python abre):
    python -m src.coletar_caged_micro                 # ultimos 12 meses
    python -m src.coletar_caged_micro --meses 6
    python -m src.coletar_caged_micro --sem-baixar    # so os .7z que ja estao no disco

Fonte:   Ministerio do Trabalho e Emprego - microdados nao identificados do Novo Caged,
         ftp://ftp.mtps.gov.br/pdet/microdados/NOVO CAGED/<ano>/<AAAAMM>/CAGEDMOV<AAAAMM>.7z
         Layout e Leia-me na mesma pasta do FTP.
Licenca: dados publicos do MTE (citar a fonte).

Por que microdados: as planilhas mensais (src/coletar_caged.py) dizem ONDE e em
que SETOR abrem vagas, mas nao trazem idade. Nos microdados cada linha e uma
contratacao ou um desligamento, com idade, setor (secao CNAE), UF, escolaridade,
ocupacao (CBO), tipo de deficiencia, salario e se e aprendiz. E o que responde
"em que setor o jovem entra".

O que NAO da: "primeiro emprego". O layout tem o codigo (tipomovimentacao 10),
mas desde o eSocial quase toda admissao vem como 97 ("tipo ignorado") - em
out/2026, nenhuma veio como 10. Por isso o campo nao e usado.

Como roda: um mes por vez - baixa o .7z (~50 MB, guardado em
data/raw/caged/microdados/, fora do git), descompacta numa pasta temporaria (~450 MB),
conta, e apaga o texto. So os totais vao para data/processed/.

Usa so o arquivo CAGEDMOV (declaracoes no prazo), como a Tabela 4 das planilhas:
dados SEM ajustes. O saldo de cada mes e conferido contra a planilha, se ela ja foi
coletada. O campo tamestabjan (tamanho do estabelecimento) NAO e usado: o MTE
avisou em ago/2026 que ele tem inconsistencias.

Saidas (data/processed/):
    caged_micro_uf_secao.csv    por mes, UF e secao: contratacoes, desligamentos, saldo,
                                jovens (14-17 e 18-24), aprendizes,
                                pessoas com deficiencia, idade e salario (como somas)
    caged_micro_ocupacoes.csv   na janela inteira: os cargos (CBO) que mais contrataram
                                jovens de 18 a 24, por UF e secao
    caged_micro_perfil.csv      na janela inteira: contratacoes de jovens por UF, secao,
                                escolaridade e tipo de deficiencia
Idade media e salario medio = soma / quantidade (as somas deixam juntar meses e UFs
sem erro). "Brasil" e uma linha a parte, que inclui a UF nao identificada.
"""

import argparse
import csv
import re
import sys
import tempfile
import time
import unicodedata
from datetime import datetime
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent
MICRO = BASE / "data" / "raw" / "caged" / "microdados"
PROCESSED = BASE / "data" / "processed"
CSV_UF_SECAO = PROCESSED / "caged_micro_uf_secao.csv"
CSV_OCUPACOES = PROCESSED / "caged_micro_ocupacoes.csv"
CSV_PERFIL = PROCESSED / "caged_micro_perfil.csv"
CSV_PLANILHAS = PROCESSED / "caged_uf_setor.csv"  # de src/coletar_caged.py, para conferir

FTP_HOST = "ftp.mtps.gov.br"
FTP_PASTA = "pdet/microdados/NOVO CAGED"

UFS = {11: "Rondônia", 12: "Acre", 13: "Amazonas", 14: "Roraima", 15: "Pará", 16: "Amapá",
       17: "Tocantins", 21: "Maranhão", 22: "Piauí", 23: "Ceará", 24: "Rio Grande do Norte",
       25: "Paraíba", 26: "Pernambuco", 27: "Alagoas", 28: "Sergipe", 29: "Bahia",
       31: "Minas Gerais", 32: "Espírito Santo", 33: "Rio de Janeiro", 35: "São Paulo",
       41: "Paraná", 42: "Santa Catarina", 43: "Rio Grande do Sul", 50: "Mato Grosso do Sul",
       51: "Mato Grosso", 52: "Goiás", 53: "Distrito Federal"}

# Mesmos nomes curtos de src/coletar_caged.py, pela letra da secao CNAE.
SECOES = {"A": "Agropecuária", "B": "Mineração e petróleo", "C": "Indústria de transformação",
          "D": "Eletricidade e gás", "E": "Água, esgoto e resíduos", "F": "Construção",
          "G": "Comércio", "H": "Logística e transporte", "I": "Restaurantes e hotéis",
          "J": "Tecnologia e comunicação", "K": "Bancos e seguros", "L": "Imobiliário",
          "M": "Serviços técnicos e profissionais", "N": "Apoio administrativo e terceirização",
          "O": "Administração pública", "P": "Educação", "Q": "Saúde e assistência social",
          "R": "Cultura, esporte e lazer", "S": "Outros serviços", "T": "Serviços domésticos",
          "U": "Organismos internacionais"}

# Grau de instrucao (codigos do layout) -> 4 faixas que uma ONG usa.
ESCOLARIDADE = {1: "Fundamental incompleto", 2: "Fundamental incompleto", 3: "Fundamental incompleto",
                4: "Fundamental incompleto", 5: "Fundamental completo", 6: "Fundamental completo",
                7: "Médio completo", 8: "Superior incompleto ou mais", 9: "Superior incompleto ou mais",
                10: "Superior incompleto ou mais", 11: "Superior incompleto ou mais",
                80: "Superior incompleto ou mais"}

DEFICIENCIA = {0: "Sem deficiência", 1: "Física", 2: "Auditiva", 3: "Visual",
               4: "Intelectual", 5: "Múltipla", 6: "Reabilitado"}

# Salario fora disso e erro de digitacao ou contrato atipico; fica fora da MEDIA
# (a contratacao continua contada).
SALARIO_MIN, SALARIO_MAX = 200.0, 50_000.0

TOP_OCUPACOES = 10
NAO_IDENTIFICADA = "Não identificada"

COLUNAS = ["competenciamov", "uf", "secao", "saldomovimentacao", "idade", "graudeinstrucao",
           "tipodedeficiencia", "indicadoraprendiz", "salario",
           "cbo2002ocupacao"]

CAMPOS_UF_SECAO = ["competencia", "uf", "secao", "secao_letra", "contratacoes", "desligamentos",
                   "saldo", "contratacoes_14_17", "contratacoes_18_24", "saldo_18_24",
                   "aprendizes", "contratacoes_pcd", "soma_idade", "n_idade",
                   "soma_salario_18_24", "n_salario_18_24", "serie", "coletado_em"]
CAMPOS_OCUPACOES = ["janela", "uf", "secao", "cbo", "ocupacao", "contratacoes_18_24",
                    "soma_salario", "n_salario", "coletado_em"]
CAMPOS_PERFIL = ["janela", "uf", "secao", "faixa_idade", "escolaridade", "deficiencia",
                 "contratacoes", "soma_salario", "n_salario", "coletado_em"]


def _n(x, sinal=False):
    """12345 -> '12.345'; com sinal -> '+12.345'."""
    return f"{x:+,}".replace(",", ".") if sinal else f"{x:,}".replace(",", ".")


def _norm(s):
    s = unicodedata.normalize("NFKD", str(s)).encode("ascii", "ignore").decode()
    return re.sub(r"\s+", "", s).lower()


# -------------------------------------------------------------------
# 1. Meses e nomes (puras)
# -------------------------------------------------------------------
def meses_anteriores(ultimo, n):
    """('202610', 3) -> ['202608', '202609', '202610']."""
    ano, mes = int(ultimo[:4]), int(ultimo[4:])
    saida = []
    for _ in range(n):
        saida.append(f"{ano}{mes:02d}")
        ano, mes = (ano - 1, 12) if mes == 1 else (ano, mes - 1)
    return sorted(saida)


def competencia(aaaamm):
    """'202610' -> '2026-10' (o formato dos outros CSVs do projeto)."""
    return f"{str(aaaamm)[:4]}-{str(aaaamm)[4:6]}"


def ultimo_mes_publicado(listagem_anos, listar_meses):
    """Recebe os nomes da pasta do FTP e uma funcao ano -> meses. Devolve 'AAAAMM'."""
    anos = sorted(a for a in listagem_anos if a.isdigit() and len(a) == 4)
    if not anos:
        raise ValueError("nenhuma pasta de ano no FTP.")
    meses = sorted(m for m in listar_meses(anos[-1]) if m.isdigit() and len(m) == 6)
    if not meses:
        raise ValueError(f"a pasta {anos[-1]} esta vazia.")
    return meses[-1]


# -------------------------------------------------------------------
# 2. Contagem de um mes (pura: recebe um DataFrame, devolve DataFrames)
# -------------------------------------------------------------------
def preparar(df):
    """Nomes de coluna sem acento; colunas derivadas que as contagens usam."""
    df = df.rename(columns={c: _norm(c) for c in df.columns})
    faltam = [c for c in COLUNAS if c not in df.columns]
    if faltam:
        raise ValueError(f"colunas que o layout prometia e nao vieram: {faltam}")
    df = df[df["secao"].isin(SECOES)].copy()
    df["uf_nome"] = df["uf"].map(UFS).fillna(NAO_IDENTIFICADA)  # 99 entra no Brasil, nao vira UF
    df["secao_nome"] = df["secao"].map(SECOES)
    df["adm"] = (df["saldomovimentacao"] > 0).astype("int64")
    df["desl"] = (df["saldomovimentacao"] < 0).astype("int64")
    df["j1417"] = df["idade"].between(14, 17)
    df["j1824"] = df["idade"].between(18, 24)
    df["pcd"] = df["tipodedeficiencia"].between(1, 6)
    df["salario_ok"] = df["salario"].between(SALARIO_MIN, SALARIO_MAX)
    df["escolaridade"] = df["graudeinstrucao"].map(ESCOLARIDADE).fillna("Não identificada")
    df["deficiencia"] = df["tipodedeficiencia"].map(DEFICIENCIA).fillna("Não identificada")
    df["idade_ok"] = df["idade"].between(14, 100)
    return df


def com_brasil(out, chaves):
    """
    Recebe contagens por UF (coluna uf_nome) e acrescenta as linhas 'Brasil' =
    soma de todas as UFs, inclusive a nao identificada, que em seguida sai.
    Tudo aqui e contagem ou soma, entao somar UFs da o Brasil exato.
    """
    import pandas as pd
    resto = [c for c in chaves if c != "uf_nome"]
    br = out.groupby(resto, as_index=False).sum(numeric_only=True)
    br["uf_nome"] = "Brasil"
    junto = pd.concat([out, br], ignore_index=True)
    return junto[junto["uf_nome"] != NAO_IDENTIFICADA].reset_index(drop=True)


def contar_mes(df):
    """Uma linha por (UF, secao) com as contagens do mes. df ja passou por preparar()."""
    import pandas as pd
    d = df
    adm = d[d["adm"] == 1]
    jov = adm[adm["j1824"]]
    g = ["uf_nome", "secao"]
    partes = {
        "contratacoes": adm.groupby(g).size(),
        "desligamentos": d[d["desl"] == 1].groupby(g).size(),
        "saldo": d.groupby(g)["saldomovimentacao"].sum(),
        "contratacoes_14_17": adm[adm["j1417"]].groupby(g).size(),
        "contratacoes_18_24": jov.groupby(g).size(),
        "saldo_18_24": d[d["j1824"]].groupby(g)["saldomovimentacao"].sum(),
        "aprendizes": adm[adm["indicadoraprendiz"] == 1].groupby(g).size(),
        "contratacoes_pcd": adm[adm["pcd"]].groupby(g).size(),
        "soma_idade": adm[adm["idade_ok"]].groupby(g)["idade"].sum(),
        "n_idade": adm[adm["idade_ok"]].groupby(g).size(),
        "soma_salario_18_24": jov[jov["salario_ok"]].groupby(g)["salario"].sum(),
        "n_salario_18_24": jov[jov["salario_ok"]].groupby(g).size(),
    }
    out = pd.DataFrame(partes).fillna(0)
    for c in out.columns:
        if c != "soma_salario_18_24":
            out[c] = out[c].astype("int64")
    out = com_brasil(out.reset_index(), g)
    out["soma_salario_18_24"] = out["soma_salario_18_24"].round(2)
    out = out.rename(columns={"uf_nome": "uf", "secao": "secao_letra"})
    out["secao"] = out["secao_letra"].map(SECOES)
    return out


def contar_ocupacoes(df):
    """(UF, secao, CBO) das contratacoes de 18 a 24 anos no mes - para somar na janela."""
    import pandas as pd
    d = df[(df["adm"] == 1) & df["j1824"]]
    g = ["uf_nome", "secao", "cbo2002ocupacao"]
    out = pd.DataFrame({
        "contratacoes_18_24": d.groupby(g).size(),
        "soma_salario": d[d["salario_ok"]].groupby(g)["salario"].sum(),
        "n_salario": d[d["salario_ok"]].groupby(g).size(),
    }).fillna(0)
    return com_brasil(out.reset_index(), g)


def contar_perfil(df):
    """(UF, secao, faixa de idade, escolaridade, deficiencia) das contratacoes de jovens."""
    import pandas as pd
    d = df[(df["adm"] == 1) & (df["j1417"] | df["j1824"])].copy()
    d["faixa_idade"] = d["j1417"].map({True: "14 a 17 anos", False: "18 a 24 anos"})
    g = ["uf_nome", "secao", "faixa_idade", "escolaridade", "deficiencia"]
    out = pd.DataFrame({
        "contratacoes": d.groupby(g).size(),
        "soma_salario": d[d["salario_ok"]].groupby(g)["salario"].sum(),
        "n_salario": d[d["salario_ok"]].groupby(g).size(),
    }).fillna(0)
    return com_brasil(out.reset_index(), g)


def somar(partes, chaves):
    """Junta as contagens de varios meses (mesmas chaves)."""
    import pandas as pd
    if not partes:
        return pd.DataFrame()
    return pd.concat(partes, ignore_index=True).groupby(chaves, as_index=False).sum(numeric_only=True)


def top_ocupacoes(ocup, nomes_cbo, n=TOP_OCUPACOES):
    """Os n cargos que mais contrataram jovens em cada (UF, secao)."""
    ocup = ocup.sort_values(["uf_nome", "secao", "contratacoes_18_24"], ascending=[True, True, False])
    ocup = ocup.groupby(["uf_nome", "secao"], as_index=False).head(n).copy()
    ocup["ocupacao"] = ocup["cbo2002ocupacao"].map(lambda c: nomes_cbo.get(int(c), f"CBO {int(c)}"))
    return ocup


# -------------------------------------------------------------------
# 3. Rede e disco
# -------------------------------------------------------------------
def conectar():
    from ftplib import FTP, all_errors
    try:
        f = FTP(FTP_HOST, timeout=60)
        f.login()
        f.encoding = "latin-1"
        f.cwd(FTP_PASTA)
        return f
    except all_errors as e:
        print(f"[aviso] FTP do MTE indisponivel ({e}). Uso so os arquivos ja baixados.")
        return None


def baixar(ftp, aaaamm):
    destino = MICRO / f"CAGEDMOV{aaaamm}.7z"
    if destino.exists():
        return destino
    if ftp is None:
        return None
    nome = f"{aaaamm[:4]}/{aaaamm}/CAGEDMOV{aaaamm}.7z"
    MICRO.mkdir(parents=True, exist_ok=True)
    parcial = destino.with_suffix(".parcial")
    print(f"      baixando {destino.name} ({(ftp.size(nome) or 0) / 1e6:.0f} MB)...", flush=True)
    with parcial.open("wb") as saida:
        ftp.retrbinary(f"RETR {nome}", saida.write, blocksize=1 << 20)
    parcial.replace(destino)  # so vira .7z quando terminou: download cortado nao engana
    return destino


def ler_7z(caminho):
    """Descompacta numa pasta temporaria, le as colunas que interessam e apaga o texto."""
    import pandas as pd
    try:
        import py7zr
    except ImportError:
        sys.exit("[erro] falta o py7zr. Instale: pip install -r requirements-coleta.txt")
    with tempfile.TemporaryDirectory() as tmp:
        with py7zr.SevenZipFile(caminho) as z:
            z.extractall(tmp)
        txt = next(Path(tmp).glob("*.txt"))
        cabecalho = txt.open(encoding="utf-8").readline().strip().split(";")
        usar = [c for c in cabecalho if _norm(c) in COLUNAS]
        return pd.read_csv(txt, sep=";", decimal=",", usecols=usar, dtype={c: "string" for c in usar
                           if _norm(c) == "secao"}, low_memory=False)


def nomes_cbo():
    """CBO -> nome, da aba 'cbo2002ocupacao' do layout oficial (se ele estiver baixado)."""
    layout = next(MICRO.glob("Layout*.xlsx"), None)
    if layout is None:
        return {}
    try:
        import openpyxl
    except ImportError:
        print("      [aviso] sem o openpyxl, os cargos saem so com o codigo CBO. "
              "Instale: pip install -r requirements-coleta.txt")
        return {}
    wb = openpyxl.load_workbook(layout, read_only=True)
    aba = next((n for n in wb.sheetnames if _norm(n).startswith("cbo")), None)
    nomes = {}
    if aba:
        for linha in wb[aba].iter_rows(min_row=2, values_only=True):
            if linha and str(linha[0]).isdigit():
                nomes[int(linha[0])] = str(linha[1]).strip()
    wb.close()
    return nomes


def saldo_das_planilhas():
    """{'2026-10': saldo do Brasil} somando a Tabela 4 (sem ajustes) ja coletada."""
    if not CSV_PLANILHAS.exists():
        return {}
    totais = {}
    with CSV_PLANILHAS.open(encoding="utf-8") as f:
        for l in csv.DictReader(f):
            totais[l["competencia"]] = totais.get(l["competencia"], 0) + int(l["saldo"])
    return totais


class _Tee:
    """Escreve na tela E no arquivo de registro ao mesmo tempo."""
    def __init__(self, *destinos):
        self.destinos = destinos

    def write(self, texto):
        for d in self.destinos:
            d.write(texto)
            d.flush()

    def flush(self):
        for d in self.destinos:
            d.flush()


def _duracao(segundos):
    """75 -> '1 min 15 s'."""
    m, s = divmod(int(round(segundos)), 60)
    return f"{m} min {s:02d} s" if m else f"{s} s"


def gravar(df, caminho, campos):
    PROCESSED.mkdir(parents=True, exist_ok=True)
    df[campos].to_csv(caminho, index=False, encoding="utf-8")


def main():
    p = argparse.ArgumentParser(description=__doc__.splitlines()[1])
    p.add_argument("--meses", type=int, default=12, help="quantos meses, do mais recente para tras")
    p.add_argument("--sem-baixar", action="store_true", help="nao usa o FTP; so os .7z ja baixados")
    p.add_argument("--log", type=Path, help="copia tudo o que aparece na tela para este arquivo")
    args = p.parse_args()

    if args.log:
        registro = args.log.open("w", encoding="utf-8")
        sys.stdout = _Tee(sys.__stdout__, registro)
        sys.stderr = _Tee(sys.__stderr__, registro)
    inicio = time.monotonic()
    print(f"Inicio: {datetime.now():%d/%m/%Y %H:%M:%S}")

    ftp = None if args.sem_baixar else conectar()
    if ftp is not None:
        ultimo = ultimo_mes_publicado(ftp.nlst(), lambda ano: ftp.nlst(ano))
    else:
        locais = sorted(re.findall(r"CAGEDMOV(\d{6})", " ".join(x.name for x in MICRO.glob("*.7z"))))
        if not locais:
            sys.exit(f"[erro] sem FTP e sem nenhum CAGEDMOV*.7z em {MICRO.relative_to(BASE)}.")
        ultimo = locais[-1]
    meses = meses_anteriores(ultimo, args.meses)
    print(f"[1/3] janela: {competencia(meses[0])} a {competencia(meses[-1])} ({len(meses)} meses)")

    carimbo = datetime.now().isoformat(timespec="seconds")
    planilhas = saldo_das_planilhas()
    por_mes, ocup, perfil, usados = [], [], [], []
    # Primeiro TODOS os downloads, depois fecha o FTP, so entao processa. Processar
    # leva ~30 s por mes; com a conexao aberta e parada esse tempo todo, o servidor
    # do MTE a derruba (aconteceu em 04/12/2026, depois de 6 min de processamento).
    arquivos = {}
    for aaaamm in meses:
        arquivos[aaaamm] = baixar(ftp, aaaamm)
    if ftp is not None:
        try:
            ftp.quit()
        except Exception:
            pass  # o servidor ja pode ter fechado; os arquivos estao no disco
    faltam = [m for m, a in arquivos.items() if a is None]
    if faltam:
        print(f"      [aviso] sem arquivo para {', '.join(faltam)}; esses meses ficam de fora.")
    print(f"      downloads prontos [{_duracao(time.monotonic() - inicio)}]")

    for i, aaaamm in enumerate(meses, 1):
        arquivo = arquivos[aaaamm]
        if arquivo is None:
            continue
        t_mes = time.monotonic()
        print(f"      [{i}/{len(meses)}] {competencia(aaaamm)}", flush=True)
        print(f"      {aaaamm}: lendo...", end=" ", flush=True)
        df = preparar(ler_7z(arquivo))
        meses_no_arquivo = set(df["competenciamov"].astype(str))
        if meses_no_arquivo != {aaaamm}:
            print(f"\n      [aviso] o arquivo traz as competencias {sorted(meses_no_arquivo)}")
        m = contar_mes(df)
        m.insert(0, "competencia", competencia(aaaamm))
        por_mes.append(m)
        ocup.append(contar_ocupacoes(df))
        perfil.append(contar_perfil(df))
        usados.append(aaaamm)

        saldo = int(m.loc[m["uf"] == "Brasil", "saldo"].sum())
        # a planilha guarda so as 27 UFs; compara estados com estados
        saldo_ufs = int(m.loc[m["uf"] != "Brasil", "saldo"].sum())
        oficial = planilhas.get(competencia(aaaamm))
        conferencia = ("" if oficial is None else
                       "  (soma das UFs confere com a planilha)" if saldo_ufs == oficial else
                       f"  [aviso] UFs somam {_n(saldo_ufs, True)}, planilha diz {_n(oficial, True)}")
        print(f"{_n(len(df))} linhas · saldo Brasil {_n(saldo, True)}{conferencia}"
              f"  [{_duracao(time.monotonic() - t_mes)}; total {_duracao(time.monotonic() - inicio)}]")
    if not usados:
        sys.exit("[erro] nenhum mes lido. Nada foi gravado.")

    janela = f"{competencia(usados[0])} a {competencia(usados[-1])}"
    print(f"[2/3] somando a janela {janela}...")
    uf_secao = __import__("pandas").concat(por_mes, ignore_index=True)
    uf_secao["serie"] = "sem ajustes"
    uf_secao["coletado_em"] = carimbo

    oc = top_ocupacoes(somar(ocup, ["uf_nome", "secao", "cbo2002ocupacao"]), nomes_cbo())
    oc = oc.rename(columns={"uf_nome": "uf", "cbo2002ocupacao": "cbo"})
    oc["secao"] = oc["secao"].map(SECOES)
    oc["janela"], oc["coletado_em"] = janela, carimbo

    pf = somar(perfil, ["uf_nome", "secao", "faixa_idade", "escolaridade", "deficiencia"])
    pf = pf.rename(columns={"uf_nome": "uf"})
    pf["secao"] = pf["secao"].map(SECOES)
    pf["janela"], pf["coletado_em"] = janela, carimbo
    for d in (oc, pf):
        d["soma_salario"] = d["soma_salario"].round(2)
        for c in ("contratacoes_18_24", "contratacoes", "n_salario", "cbo"):
            if c in d:
                d[c] = d[c].astype("int64")

    gravar(uf_secao, CSV_UF_SECAO, CAMPOS_UF_SECAO)
    gravar(oc, CSV_OCUPACOES, CAMPOS_OCUPACOES)
    gravar(pf, CSV_PERFIL, CAMPOS_PERFIL)
    print("[3/3] gravado:")
    for c, d in ((CSV_UF_SECAO, uf_secao), (CSV_OCUPACOES, oc), (CSV_PERFIL, pf)):
        print(f"      {c.relative_to(BASE)}   {_n(len(d))} linhas")

    br = uf_secao[uf_secao["uf"] == "Brasil"]
    adm, jov = int(br["contratacoes"].sum()), int(br["contratacoes_18_24"].sum())
    idade = br["soma_idade"].sum() / br["n_idade"].sum()
    print(f"\nBrasil, {janela}: {_n(adm)} contratacoes; {100 * jov / adm:.1f}% de 18 a 24 anos; "
          f"idade media de admissao {idade:.1f} anos.")
    print(f"\nFim: {datetime.now():%H:%M:%S} · levou {_duracao(time.monotonic() - inicio)}")


if __name__ == "__main__":
    main()
