"""
Retenção de clientes num varejo online do Reino Unido (UCI Online Retail II).

Pergunta de negócio: quantos clientes voltam a comprar depois da primeira
compra, quanto vale reter, e em quais clientes e produtos a empresa deve focar?

O que faz:
1. Baixa a base da UCI para dados/ (se ainda não estiver lá), lê as duas abas
   da planilha e grava tudo num banco SQLite (dados/varejo.sqlite, recriado a
   cada execução).
2. Roda sql/00_limpeza.sql (marca o motivo de exclusão de cada linha e cria as
   tabelas vendas, clientes e compras) e depois as consultas 01 a 09,
   salvando cada resultado em resultados/.
3. Gera os gráficos em graficos/ e a imagem linkedin-imagem.png.
4. Escreve resultados/numeros.json, resultados/conclusoes.md e painel.html
   (a partir de painel_modelo.html).

Como rodar:  python -I analise.py
Valores em libras esterlinas (£), como na base original.
"""
import html
import json
import math
import sqlite3
import sys
import urllib.request
import zipfile
from pathlib import Path
from string import Template

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.colors import LinearSegmentedColormap
import numpy as np
import pandas as pd

sys.stdout.reconfigure(encoding="utf-8")

PASTA = Path(__file__).resolve().parent
DADOS = PASTA / "dados"
SQL = PASTA / "sql"
GRAFICOS = PASTA / "graficos"
RESULTADOS = PASTA / "resultados"
BANCO = DADOS / "varejo.sqlite"
ZIP = DADOS / "online_retail_ii.zip"
CSV = DADOS / "online_retail_ii.csv"  # cópia da planilha em CSV, lida bem mais rápido
URL = "https://archive.ics.uci.edu/static/public/502/online+retail+ii.zip"

GRUPOS = ["Todos", "Reino Unido", "Outros países"]
MESES = "jan fev mar abr mai jun jul ago set out nov dez".split()

# cores próprias deste estudo: papel creme, tinta café, petróleo e damasco
TINTA = "#2A1E17"
GRAFITE = "#5E4E42"
PETROLEO = "#0F6460"
CINZA = "#8C7E72"
MARCA = "#EE9A5D"
PAPEL = "#F4EEE4"

plt.rcParams.update({
    "font.size": 11,
    "axes.spines.top": False,
    "axes.spines.right": False,
    "axes.edgecolor": "#C9BCAB",
    "axes.titlesize": 13,
    "axes.titleweight": "bold",
    "axes.titlelocation": "left",
    "axes.titlepad": 12,
    "text.color": TINTA,
    "axes.labelcolor": GRAFITE,
    "xtick.color": GRAFITE,
    "ytick.color": GRAFITE,
})


# ---------- formatação no padrão brasileiro ----------

def br(valor, casas=1):
    texto = f"{valor:,.{casas}f}"
    return texto.replace(",", "_").replace(".", ",").replace("_", ".")


def inteiro(valor):
    return br(int(round(valor)), 0)


def libras(valor, casas=0):
    return "£\u00a0" + br(valor, casas)  # espaço que não quebra a linha


def libras_curto(valor):
    if abs(valor) >= 1e6:
        return "£\u00a0" + br(valor / 1e6, 1) + "\u00a0mi"
    if abs(valor) >= 1e3:
        return "£\u00a0" + br(valor / 1e3, 0) + "\u00a0mil"
    return "£\u00a0" + br(valor, 0)


def rotulo_mes(mes):
    ano, numero = mes.split("-")
    return f"{MESES[int(numero) - 1]}/{ano[2:]}"


# ---------- 1. dados ----------

def baixar():
    DADOS.mkdir(exist_ok=True)
    if CSV.exists():
        return
    if not ZIP.exists():
        print(f"Baixando {URL} ...")
        urllib.request.urlretrieve(URL, ZIP)
    print("Lendo a planilha (duas abas, leva uns 3 minutos) ...")
    with zipfile.ZipFile(ZIP) as z:
        with z.open("online_retail_II.xlsx") as f:
            abas = pd.read_excel(f, sheet_name=None,
                                 dtype={"Invoice": str, "StockCode": str, "Description": str})
    for nome, aba in abas.items():
        print(f"  aba {nome}: {inteiro(len(aba))} linhas")
    pd.concat(abas.values(), ignore_index=True).to_csv(CSV, index=False, encoding="utf-8")


def carregar_banco():
    df = pd.read_csv(CSV, dtype={"Invoice": str, "StockCode": str, "Description": str,
                                 "Country": str})
    df = df.rename(columns={"Invoice": "fatura", "StockCode": "codigo", "Description": "descricao",
                            "Quantity": "quantidade", "InvoiceDate": "data", "Price": "preco",
                            "Customer ID": "cliente", "Country": "pais"})
    df["cliente"] = df["cliente"].astype("Int64")
    df["data"] = pd.to_datetime(df["data"]).dt.strftime("%Y-%m-%d %H:%M:%S")
    df["descricao"] = df["descricao"].str.strip()
    df.insert(0, "linha", range(1, len(df) + 1))

    print("Conferência da base bruta")
    print(f"  {inteiro(len(df))} linhas, de {df['data'].min()} a {df['data'].max()}")
    print(f"  {inteiro(df['cliente'].isna().sum())} sem Customer ID; "
          f"{inteiro(df['fatura'].str.startswith('C').sum())} em faturas canceladas (C); "
          f"{inteiro((df['quantidade'] <= 0).sum())} com quantidade <= 0; "
          f"{inteiro((df['preco'] <= 0).sum())} com preço <= 0; "
          f"{inteiro(df.duplicated(subset=df.columns[1:]).sum())} linhas repetidas")
    letras = df.loc[~df["fatura"].str.match(r"^C?\d+$"), "fatura"].unique()
    print(f"  faturas com outra letra: {', '.join(letras)}")

    BANCO.unlink(missing_ok=True)
    con = sqlite3.connect(BANCO)
    df.to_sql("bruto", con, index=False)
    con.executescript((SQL / "00_limpeza.sql").read_text(encoding="utf-8"))
    con.commit()
    return con


def rodar_consultas(con):
    RESULTADOS.mkdir(exist_ok=True)
    r = {}
    for arquivo in sorted(SQL.glob("*.sql")):
        if arquivo.stem.startswith("00_"):
            continue
        df = pd.read_sql_query(arquivo.read_text(encoding="utf-8"), con)
        df.to_csv(RESULTADOS / f"{arquivo.stem}.csv", index=False, encoding="utf-8-sig")
        r[arquivo.stem] = df
        if arquivo.stem not in ("08_curva_abc", "03_coorte_mensal"):
            print(f"\n{arquivo.name}\n{df.to_string(index=False)}")
    return r


# ---------- 2. estatística: teste de duas proporções ----------

def teste_duas_proporcoes(x1, n1, x2, n2):
    """Teste z para a diferença entre duas proporções (bicaudal) e intervalo
    de confiança de 95% para a diferença p1 - p2, em pontos percentuais."""
    p1, p2 = float(x1 / n1), float(x2 / n2)
    junto = (x1 + x2) / (n1 + n2)
    erro_h0 = np.sqrt(junto * (1 - junto) * (1 / n1 + 1 / n2))
    z = (p1 - p2) / erro_h0
    p_valor = math.erfc(abs(z) / math.sqrt(2))  # bicaudal, pela normal padrão
    erro = np.sqrt(p1 * (1 - p1) / n1 + p2 * (1 - p2) / n2)
    dif = p1 - p2
    return {"p1": 100 * p1, "p2": 100 * p2, "n1": int(n1), "n2": int(n2), "x1": int(x1), "x2": int(x2),
            "dif": float(100 * dif), "ic_baixo": float(100 * (dif - 1.96 * erro)),
            "ic_alto": float(100 * (dif + 1.96 * erro)), "z": float(z), "p_valor": p_valor}


def intervalo_wilson(x, n):
    """Intervalo de confiança de 95% (Wilson) para uma proporção, em %."""
    p, z = x / n, 1.96
    centro = (p + z * z / (2 * n)) / (1 + z * z / n)
    meia = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / (1 + z * z / n)
    return 100 * (centro - meia), 100 * (centro + meia)


def testes(r):
    rec = r["05_recompra_90d"]
    t = rec[(rec["grupo"] == "Todos") & (rec["coorte"] != "todas")].copy()
    # temporada: 1ª compra no 4º trimestre (out a dez, compras de fim de ano). Grupo
    # definido depois de olhar o gráfico por coorte: o resultado é uma pista a testar, não prova.
    t["temporada"] = t["coorte"].str[5:].isin(["10", "11", "12"])
    a = t[t["temporada"]]
    b = t[~t["temporada"]]
    temporada = teste_duas_proporcoes(a["voltaram_90d"].sum(), a["clientes_novos"].sum(),
                                      b["voltaram_90d"].sum(), b["clientes_novos"].sum())
    tot = rec[rec["coorte"] == "todas"].set_index("grupo")
    uk, outros = tot.loc["Reino Unido"], tot.loc["Outros países"]
    regiao = teste_duas_proporcoes(outros["voltaram_90d"], outros["clientes_novos"],
                                   uk["voltaram_90d"], uk["clientes_novos"])
    return temporada, regiao


def p_texto(p):
    return "menor que 0,001" if p < 0.001 else br(p, 3)


# ---------- 3. gráficos ----------

def salvar(fig, nome):
    fig.savefig(GRAFICOS / nome, dpi=150, bbox_inches="tight", facecolor="white")
    plt.close(fig)


MAPA = LinearSegmentedColormap.from_list("petroleo", ["#EAF4F1", "#8CC4BB", PETROLEO, "#063432"])


def grafico_coorte(coorte):
    df = coorte[(coorte["grupo"] == "Todos") & (coorte["meses_depois"] > 0)]
    tabela = df.pivot(index="coorte", columns="meses_depois", values="pct_clientes")
    tamanhos = coorte[(coorte["grupo"] == "Todos") & (coorte["meses_depois"] == 0)].set_index("coorte")["clientes"]
    fig, ax = plt.subplots(figsize=(14, 9))
    valores = tabela.values
    ax.imshow(valores, cmap=MAPA, vmin=0, vmax=50, aspect="auto")
    for i in range(valores.shape[0]):
        for j in range(valores.shape[1]):
            v = valores[i, j]
            if not np.isnan(v):
                ax.text(j, i, f"{v:.0f}", ha="center", va="center", fontsize=7.5,
                        color="white" if v >= 25 else TINTA)
    ax.set_xticks(range(len(tabela.columns)))
    ax.set_xticklabels(tabela.columns)
    ax.set_yticks(range(len(tabela.index)))
    ax.set_yticklabels([f"{rotulo_mes(c)}  ({inteiro(tamanhos[c])})" for c in tabela.index], fontsize=9)
    ax.set_xlabel("Meses depois da primeira compra")
    ax.set_ylabel("Coorte (mês da 1ª compra) e clientes novos")
    for lado in ax.spines.values():
        lado.set_visible(False)
    ax.tick_params(length=0)
    ax.set_title("De cada 100 clientes de cada coorte, quantos compraram de novo em cada mês\n"
                 "Todos os países. Dez/09 junta clientes antigos; dez/11 vai só até o dia 9.")
    salvar(fig, "coorte_retencao.png")


def grafico_recompra(rec, media):
    df = rec[(rec["grupo"] == "Todos") & (rec["coorte"] != "todas")]
    fig, ax = plt.subplots(figsize=(11, 4.4))
    x = range(len(df))
    temporada = df["coorte"].str[5:].isin(["10", "11", "12"])
    ax.bar(x, df["pct_voltaram_90d"], color=[MARCA if t else PETROLEO for t in temporada], width=0.72)
    for i, v in zip(x, df["pct_voltaram_90d"]):
        ax.text(i, v + 0.8, f"{v:.0f}", ha="center", fontsize=8.5)
    ax.axhline(media, color=TINTA, linewidth=1, linestyle=(0, (3, 3)))
    ax.text(len(df) - 0.4, media + 1, f"geral {br(media)}%", ha="right", fontsize=9)
    ax.set_xticks(list(x))
    ax.set_xticklabels([rotulo_mes(c).replace("/", "\n") for c in df["coorte"]], fontsize=8.5)
    ax.set_ylabel("% que voltou em até 90 dias")
    ax.set_ylim(0, df["pct_voltaram_90d"].max() * 1.2)
    ax.grid(axis="y", color="#ECE4D8")
    ax.set_axisbelow(True)
    ax.set_title("Clientes novos que voltaram a comprar em até 90 dias, por mês de entrada\n"
                 "Laranja: primeira compra de outubro a dezembro de 2010 (fim de ano)")
    salvar(fig, "recompra_90d.png")


def grafico_mensal(mensal):
    df = mensal[mensal["grupo"] == "Todos"]
    fig, ax = plt.subplots(figsize=(11, 4.4))
    x = np.arange(len(df))
    ax.bar(x, df["receita_recorrentes"] / 1e3, color=PETROLEO, width=0.72, label="clientes que já tinham comprado")
    ax.bar(x, df["receita_novos"] / 1e3, bottom=df["receita_recorrentes"] / 1e3, color=CINZA,
           width=0.72, label="clientes novos no mês")
    ax.set_xticks(x)
    ax.set_xticklabels([rotulo_mes(m).replace("/", "\n") for m in df["mes"]], fontsize=8.5)
    ax.set_ylabel("Receita (£ mil)")
    ax.grid(axis="y", color="#ECE4D8")
    ax.set_axisbelow(True)
    ax.legend(frameon=False, loc="upper left")
    ax.set_title("Receita por mês, em libras: clientes recorrentes x novos\n"
                 "Dez/09 é o início da base (todos contam como novos); dez/11 vai até o dia 9")
    salvar(fig, "receita_mensal.png")


def grafico_rfm(rfm):
    df = rfm[rfm["grupo"] == "Todos"].sort_values("pct_receita")
    fig, ax = plt.subplots(figsize=(10, 4.8))
    y = np.arange(len(df))
    ax.barh(y + 0.19, df["pct_receita"], height=0.36, color=PETROLEO, label="% da receita")
    ax.barh(y - 0.19, df["pct_clientes"], height=0.36, color=CINZA, label="% dos clientes")
    for i, (c, rr) in enumerate(zip(df["pct_clientes"], df["pct_receita"])):
        ax.text(rr + 0.6, i + 0.19, f"{br(rr)}%", va="center", fontsize=9)
        ax.text(c + 0.6, i - 0.19, f"{br(c)}%", va="center", fontsize=9, color=GRAFITE)
    ax.set_yticks(y)
    ax.set_yticklabels(df["segmento"])
    ax.set_xlim(0, df["pct_receita"].max() * 1.15)
    ax.xaxis.set_visible(False)
    ax.spines["bottom"].set_visible(False)
    ax.tick_params(axis="y", length=0)
    ax.legend(frameon=False, loc="lower right")
    ax.set_title("Segmentos RFM: parte dos clientes e parte da receita (todos os países)")
    salvar(fig, "rfm_segmentos.png")


def grafico_abc(abc, n_a, pct_a):
    df = abc[abc["grupo"] == "Todos"]
    fig, ax = plt.subplots(figsize=(9, 4.8))
    ax.plot(df["pct_produtos"], df["pct_acumulado"], color=PETROLEO, linewidth=2)
    corte = df[df["classe"] == "A"]["pct_produtos"].max()
    ax.axhline(80, color=TINTA, linewidth=1, linestyle=(0, (3, 3)))
    ax.axvline(corte, color=TINTA, linewidth=1, linestyle=(0, (3, 3)))
    ax.text(corte + 1.5, 40, f"{inteiro(n_a)} produtos ({br(pct_a)}%)\nfazem 80% da receita", fontsize=10)
    ax.set_xlabel("% dos produtos, do que mais vende ao que menos vende")
    ax.set_ylabel("% acumulado da receita")
    ax.set_xlim(0, 100)
    ax.set_ylim(0, 102)
    ax.grid(color="#ECE4D8")
    ax.set_axisbelow(True)
    ax.set_title("Curva ABC dos produtos (todos os países)")
    salvar(fig, "curva_abc.png")


def imagem_linkedin(t, rec):
    """Imagem 1080 x 1350 para o post: número grande, a faixa dos 100 e o gráfico que prova."""
    fig = plt.figure(figsize=(7.2, 9), dpi=150, facecolor=PAPEL)
    fig.text(0.07, 0.93, "Varejo online do Reino Unido · 2009 a 2011", fontsize=12, color=GRAFITE, weight="bold")
    fig.text(0.07, 0.79, f"{t['pct_90d']}%", fontsize=78, color=TINTA, weight="bold")
    fig.text(0.07, 0.685, "dos clientes novos voltam a comprar\nem até 90 dias", fontsize=19, color=TINTA,
             weight="bold", linespacing=1.15)
    fig.text(0.07, 0.615, f"Quem volta deixa em média {t['receita_media_voltou']}; quem compra uma vez,\n"
             f"{t['receita_media_uma_vez']}. Clientes que voltaram: {t['pct_receita_voltou']}% da receita.",
             fontsize=11, color=GRAFITE, linespacing=1.35)
    # faixa de 100 clientes
    ax0 = fig.add_axes([0.07, 0.555, 0.86, 0.035])
    partes = [(float(t["pct_90d_num"]), MARCA), (float(t["pct_depois_num"]), TINTA), (float(t["pct_nunca_num"]), "#CFC3B2")]
    inicio = 0
    for largura, cor in partes:
        ax0.barh(0, largura, left=inicio, color=cor, height=1, edgecolor=PAPEL, linewidth=2)
        inicio += largura
    ax0.set_xlim(0, 100)
    ax0.axis("off")
    fig.text(0.07, 0.525, f"De cada 100: {t['pct_90d']} voltaram em 90 dias · {t['pct_depois']} voltaram depois · "
             f"{t['pct_nunca']} não voltaram", fontsize=9.5, color=GRAFITE)
    ax = fig.add_axes([0.09, 0.13, 0.86, 0.32], facecolor=PAPEL)
    df = rec[(rec["grupo"] == "Todos") & (rec["coorte"] != "todas")]
    temporada = df["coorte"].str[5:].isin(["10", "11", "12"])
    ax.bar(range(len(df)), df["pct_voltaram_90d"], color=[MARCA if x else PETROLEO for x in temporada], width=0.75)
    ax.axhline(float(t["pct_90d_num"]), color=TINTA, linewidth=1, linestyle=(0, (3, 3)))
    rotulos = [rotulo_mes(c) if i % 4 == 0 else "" for i, c in enumerate(df["coorte"])]
    ax.set_xticks(range(len(df)))
    ax.set_xticklabels(rotulos, fontsize=9)
    ax.set_ylabel("% que voltou em 90 dias", fontsize=10)
    ax.tick_params(axis="y", labelsize=9)
    for lado in ("top", "right"):
        ax.spines[lado].set_visible(False)
    ax.set_title("Por mês da primeira compra (laranja: outubro a dezembro de 2010)", fontsize=11, loc="left")
    fig.text(0.07, 0.04, "Luan Carvalho · github.com/CarvalhoO3/retencao-clientes-varejo",
             fontsize=11, color=TINTA, weight="bold")
    fig.savefig(PASTA / "linkedin-imagem.png", dpi=150, facecolor=fig.get_facecolor())
    plt.close(fig)


# ---------- 4. números e conclusões ----------

def numeros_do_grupo(r, grupo):
    g = r["02_visao_geral"].set_index("grupo").loc[grupo]
    rec = r["05_recompra_90d"]
    rt = rec[(rec["grupo"] == grupo) & (rec["coorte"] == "todas")].iloc[0]
    val = r["06_valor_recompra"]
    val = val[val["grupo"] == grupo].set_index("tipo")
    volta, uma = val.loc["Voltou"], val.loc["Comprou uma vez"]
    rfm = r["07_rfm_segmentos"]
    rfm = rfm[rfm["grupo"] == grupo].set_index("segmento")
    abc = r["08_curva_abc"]
    abc = abc[abc["grupo"] == grupo]
    a = abc[abc["classe"] == "A"]
    coorte = r["03_coorte_mensal"]
    c = coorte[(coorte["grupo"] == grupo) & (coorte["coorte"] > "2009-12")]
    mes1 = c[c["meses_depois"] == 1]
    mensal = r["09_mensal"]
    m = mensal[(mensal["grupo"] == grupo) & (mensal["mes"] >= "2011-01") & (mensal["mes"] <= "2011-11")]
    pct_rec_2011 = 100 * m["receita_recorrentes"].sum() / m["receita"].sum()
    ic_baixo, ic_alto = intervalo_wilson(int(rt["voltaram_90d"]), int(rt["clientes_novos"]))
    return {
        "clientes": inteiro(g["clientes"]),
        "pedidos": inteiro(g["pedidos"]),
        "produtos": inteiro(g["produtos"]),
        "receita": libras_curto(g["receita"]),
        "ticket": libras(g["ticket_medio"]),
        "novos_90d": inteiro(rt["clientes_novos"]),
        "voltaram_90d": inteiro(rt["voltaram_90d"]),
        "pct_90d": br(rt["pct_voltaram_90d"]),
        "pct_90d_ic_baixo": br(ic_baixo),
        "pct_90d_ic_alto": br(ic_alto),
        "pct_depois": br(rt["pct_voltaram_depois"]),
        "pct_nunca": br(rt["pct_nunca_voltaram"]),
        "pct_90d_num": str(float(rt["pct_voltaram_90d"])),
        "pct_depois_num": str(float(rt["pct_voltaram_depois"])),
        "pct_nunca_num": str(float(rt["pct_nunca_voltaram"])),
        "dias_ate_voltar": br(rt["dias_medios_ate_voltar"], 0),
        "pct_mes1": br(mes1["pct_clientes"].mean()),
        "pct_clientes_voltou": br(volta["pct_clientes"]),
        "pct_receita_voltou": br(volta["pct_receita"]),
        "receita_media_voltou": libras(volta["receita_media"]),
        "receita_media_uma_vez": libras(uma["receita_media"]),
        "vezes": br(volta["receita_media"] / uma["receita_media"], 0),
        "pct_rec_2011": br(pct_rec_2011),
        "campeoes_pct_clientes": br(rfm.loc["Campeões", "pct_clientes"]),
        "campeoes_pct_receita": br(rfm.loc["Campeões", "pct_receita"]),
        "risco_clientes": inteiro(rfm.loc["Em risco", "clientes"]),
        "risco_receita": libras_curto(rfm.loc["Em risco", "receita"]),
        "risco_pct_receita": br(rfm.loc["Em risco", "pct_receita"]),
        "risco_recencia": br(rfm.loc["Em risco", "recencia_media_dias"], 0),
        "perdidos_pct_clientes": br(rfm.loc["Perdidos", "pct_clientes"]),
        "perdidos_pct_receita": br(rfm.loc["Perdidos", "pct_receita"]),
        "n_a": inteiro(len(a)),
        "total_produtos": inteiro(len(abc)),
        "pct_produtos_a": br(100 * len(a) / len(abc)),
        "pct_produtos_c": br(100 * (abc["classe"] == "C").sum() / len(abc)),
        "top1_produto": abc.iloc[0]["descricao"],
        "top1_pct": br(abc.iloc[0]["pct_receita"]),
    }


def calcular_numeros(r, temporada, regiao):
    por_grupo = {grupo: numeros_do_grupo(r, grupo) for grupo in GRUPOS}
    t = dict(por_grupo["Todos"])
    limpeza = r["01_limpeza_resumo"]
    mantida = limpeza.iloc[-1]
    sem_cliente = limpeza[limpeza["motivo"].str.startswith("6.")].iloc[0]
    duplicadas = limpeza[limpeza["motivo"].str.startswith("1.")].iloc[0]
    g = r["02_visao_geral"].set_index("grupo")
    t.update({
        "linhas_brutas": inteiro(limpeza["linhas"].sum()),
        "linhas_mantidas": inteiro(mantida["linhas"]),
        "pct_mantidas": br(mantida["pct_linhas"]),
        "linhas_sem_cliente": inteiro(sem_cliente["linhas"]),
        "pct_sem_cliente": br(sem_cliente["pct_linhas"]),
        "linhas_duplicadas": inteiro(duplicadas["linhas"]),
        "periodo": f"{rotulo_mes(g.loc['Todos', 'primeira_data'][:7])} a {rotulo_mes(g.loc['Todos', 'ultima_data'][:7])}",
        "data_inicio": pd.Timestamp(g.loc["Todos", "primeira_data"]).strftime("%d/%m/%Y"),
        "data_fim": pd.Timestamp(g.loc["Todos", "ultima_data"]).strftime("%d/%m/%Y"),
        "pct_receita_uk": br(100 * g.loc["Reino Unido", "receita"] / g.loc["Todos", "receita"]),
        "pct_clientes_uk": br(100 * g.loc["Reino Unido", "clientes"] / g.loc["Todos", "clientes"]),
        "temp_pct": br(temporada["p1"]),
        "temp_n": inteiro(temporada["n1"]),
        "fora_pct": br(temporada["p2"]),
        "fora_n": inteiro(temporada["n2"]),
        "temp_dif": br(abs(temporada["dif"])),
        "temp_ic_baixo": br(abs(temporada["ic_alto"])),
        "temp_ic_alto": br(abs(temporada["ic_baixo"])),
        "temp_p": p_texto(temporada["p_valor"]),
        "temp_z": br(temporada["z"], 2),
        "reg_outros_pct": br(regiao["p1"]),
        "reg_uk_pct": br(regiao["p2"]),
        "reg_dif": br(regiao["dif"]),
        "reg_ic_baixo": br(regiao["ic_baixo"]),
        "reg_ic_alto": br(regiao["ic_alto"]),
        "reg_p": p_texto(regiao["p_valor"]),
    })
    conclusoes = [
        f"Base: de {t['linhas_brutas']} linhas brutas, {t['linhas_mantidas']} ({t['pct_mantidas']}%) "
        f"são vendas de produto a cliente identificado. Sobram {t['clientes']} clientes, "
        f"{t['pedidos']} pedidos e {t['receita']} de receita de {t['data_inicio']} a {t['data_fim']}. "
        f"O Reino Unido tem {t['pct_clientes_uk']}% dos clientes e {t['pct_receita_uk']}% da receita. "
        f"{t['pct_sem_cliente']}% das linhas não têm Customer ID e ficaram fora.",
        f"Recompra: dos {t['novos_90d']} clientes que fizeram a primeira compra de jan/10 a ago/11, "
        f"{t['pct_90d']}% voltaram a comprar em até 90 dias (intervalo de confiança de 95% de "
        f"{t['pct_90d_ic_baixo']}% a {t['pct_90d_ic_alto']}%; em média {t['dias_ate_voltar']} dias depois), "
        f"{t['pct_depois']}% voltaram só depois disso e {t['pct_nunca']}% não voltaram até o fim da base. "
        f"Nas coortes de 2010 e 2011, em média {t['pct_mes1']}% compram de novo no mês seguinte ao da entrada.",
        f"Valor de reter: {t['pct_clientes_voltou']}% dos clientes compraram em mais de um dia e eles somam "
        f"{t['pct_receita_voltou']}% da receita. Em média, quem voltou deixou {t['receita_media_voltou']} no "
        f"período e quem comprou uma vez só, {t['receita_media_uma_vez']} (cerca de {t['vezes']} vezes menos). "
        f"De jan a nov/11, {t['pct_rec_2011']}% da receita de cada mês veio de clientes que já tinham comprado antes.",
        f"Temporada: quem fez a primeira compra de outubro a dezembro de 2010 voltou menos em 90 dias "
        f"({t['temp_pct']}%, {t['temp_n']} clientes) do que quem entrou nos outros meses ({t['fora_pct']}%, "
        f"{t['fora_n']} clientes). A diferença de {t['temp_dif']} pontos tem intervalo de confiança de 95% de "
        f"{t['temp_ic_baixo']} a {t['temp_ic_alto']} pontos e p-valor {t['temp_p']} (teste de duas proporções). "
        f"Escolhi o recorte de fim de ano depois de olhar o gráfico, e ele cobre um ano só: "
        f"é uma pista a confirmar em outro ano. "
        f"Entre Reino Unido ({t['reg_uk_pct']}%) e outros países ({t['reg_outros_pct']}%) a diferença não é "
        f"clara: p-valor {t['reg_p']}, com o intervalo passando pelo zero.",
        f"Clientes: no RFM, os Campeões são {t['campeoes_pct_clientes']}% dos clientes e "
        f"{t['campeoes_pct_receita']}% da receita. O grupo Em risco ({t['risco_clientes']} clientes que "
        f"compravam com frequência e estão sumidos há {t['risco_recencia']} dias em média) somou "
        f"{t['risco_receita']} ({t['risco_pct_receita']}% da receita). Os Perdidos são "
        f"{t['perdidos_pct_clientes']}% dos clientes e só {t['perdidos_pct_receita']}% da receita.",
        f"Produtos: {t['n_a']} de {t['total_produtos']} produtos ({t['pct_produtos_a']}%) fazem 80% da receita "
        f"(classe A). Os {t['pct_produtos_c']}% da classe C somam só 5%. O produto que mais vende, "
        f"{t['top1_produto']}, tem {t['top1_pct']}% da receita sozinho.",
    ]
    recomendacoes = [
        f"Cuidar dos primeiros 90 dias: {t['pct_90d']}% voltam nesse prazo e a volta acontece em média "
        f"{t['dias_ate_voltar']} dias depois da primeira compra. Um contato perto de 30 dias (reposição, "
        f"novidades dos produtos da classe A) é um bom ponto para testar se a recompra sobe.",
        f"Tratar o cliente de fim de ano à parte: quem entrou de outubro a dezembro de 2010 voltou menos em 90 dias "
        f"({t['temp_pct']}% contra {t['fora_pct']}%). Vale testar um contato extra no começo do ano seguinte.",
        f"Reativar o grupo Em risco antes de buscar cliente novo: são {t['risco_clientes']} clientes que já "
        f"somaram {t['risco_receita']}. Começar pelos de maior receita e medir quantos voltam com um grupo de "
        f"comparação que não recebe o contato.",
        f"Proteger os Campeões ({t['campeoes_pct_receita']}% da receita) e o estoque dos {t['n_a']} produtos "
        f"da classe A; revisar a classe C antes de comprar mais.",
    ]
    return t, por_grupo, conclusoes, recomendacoes


# ---------- 5. painel ----------

def registros(df, colunas=None):
    df = df if colunas is None else df[colunas]
    return json.loads(df.to_json(orient="records", force_ascii=False))


def gerar_painel(t, por_grupo, conclusoes, recomendacoes, r):
    coorte = r["03_coorte_mensal"]
    abc = r["08_curva_abc"]
    dados = {"textos": por_grupo, "coorte": {}, "receitaCoorte": {}, "recompra": {}, "valor": {},
             "rfm": {}, "abc": {}, "mensal": {}}
    for grupo in GRUPOS:
        c = coorte[coorte["grupo"] == grupo]
        # formato compacto: [coorte, meses_depois, clientes, pct, receita]
        dados["coorte"][grupo] = [[x.coorte, int(x.meses_depois), int(x.clientes), float(x.pct_clientes),
                                   round(float(x.receita))] for x in c.itertuples()]
        dados["receitaCoorte"][grupo] = registros(r["04_receita_por_coorte"].query("grupo == @grupo").drop(columns="grupo"))
        rec = r["05_recompra_90d"].query("grupo == @grupo and coorte != 'todas'")
        dados["recompra"][grupo] = registros(rec.drop(columns="grupo"))
        dados["valor"][grupo] = registros(r["06_valor_recompra"].query("grupo == @grupo").drop(columns="grupo"))
        dados["rfm"][grupo] = registros(r["07_rfm_segmentos"].query("grupo == @grupo").drop(columns="grupo"))
        dados["mensal"][grupo] = registros(r["09_mensal"].query("grupo == @grupo").drop(columns="grupo"))
        a = abc[abc["grupo"] == grupo]
        # curva: um ponto a cada 0,5% dos produtos basta para o desenho
        passo = max(1, len(a) // 200)
        curva = a.iloc[list(range(0, len(a), passo)) + [len(a) - 1]]
        dados["abc"][grupo] = {
            "curva": [[float(x.pct_produtos), float(x.pct_acumulado)] for x in curva.itertuples()],
            "classes": registros(a.groupby("classe").agg(produtos=("codigo", "size"),
                                                       pct_receita=("pct_receita", "sum"))
                                 .round(1).reset_index()),
            "top": [[int(x.posicao), x.codigo, x.descricao, round(float(x.receita)), float(x.pct_receita),
                     float(x.pct_acumulado), x.classe, int(x.clientes), int(x.unidades)]
                    for x in a.head(150).itertuples()],
        }
    valores = {chave: html.escape(str(valor)) for chave, valor in t.items()}
    for n, c in enumerate(conclusoes, start=1):
        valores[f"achado{n}"] = html.escape(c)
    for n, c in enumerate(recomendacoes, start=1):
        valores[f"recomendacao{n}"] = html.escape(c)
    valores["dados_json"] = json.dumps(dados, ensure_ascii=False).replace("</", "<\\/")
    modelo = Template((PASTA / "painel_modelo.html").read_text(encoding="utf-8"))
    (PASTA / "painel.html").write_text(modelo.substitute(valores), encoding="utf-8")


def atualizar_readme(conclusoes):
    """Escreve as conclusões no README, entre as marcas CONCLUSOES."""
    readme = PASTA / "README.md"
    texto = readme.read_text(encoding="utf-8")
    inicio, fim = "<!-- CONCLUSOES:INICIO -->", "<!-- CONCLUSOES:FIM -->"
    antes, resto = texto.split(inicio)
    _, depois = resto.split(fim)
    bloco = "\n".join(f"{i}. {c}" for i, c in enumerate(conclusoes, start=1))
    readme.write_text(f"{antes}{inicio}\n{bloco}\n{fim}{depois}", encoding="utf-8")


def main():
    GRAFICOS.mkdir(exist_ok=True)
    baixar()
    # --sem-recarregar: reaproveita o banco da última execução (só para testar o painel)
    if "--sem-recarregar" in sys.argv and BANCO.exists():
        con = sqlite3.connect(BANCO)
    else:
        con = carregar_banco()
    r = rodar_consultas(con)
    con.close()

    temporada, regiao = testes(r)
    t, por_grupo, conclusoes, recomendacoes = calcular_numeros(r, temporada, regiao)

    grafico_coorte(r["03_coorte_mensal"])
    grafico_recompra(r["05_recompra_90d"], float(t["pct_90d_num"]))
    grafico_mensal(r["09_mensal"])
    grafico_rfm(r["07_rfm_segmentos"])
    abc_todos = r["08_curva_abc"].query("grupo == 'Todos'")
    grafico_abc(r["08_curva_abc"], (abc_todos["classe"] == "A").sum(),
                100 * (abc_todos["classe"] == "A").sum() / len(abc_todos))
    imagem_linkedin(t, r["05_recompra_90d"])

    (RESULTADOS / "numeros.json").write_text(
        json.dumps({"destaques": [
                        {"numero": f"{t['pct_90d']}%", "texto": "dos clientes novos voltam a comprar em até 90 dias",
                         "ic95": f"{t['pct_90d_ic_baixo']}% a {t['pct_90d_ic_alto']}%"},
                        {"numero": f"{t['pct_receita_voltou']}%", "texto": f"da receita vem dos {t['pct_clientes_voltou']}% de clientes que voltaram"},
                        {"numero": t["n_a"], "texto": f"de {t['total_produtos']} produtos fazem 80% da receita"}],
                    "texto": t, "por_regiao": por_grupo,
                    "testes": {"temporada_out_dez_x_outros_meses": temporada,
                               "outros_paises_x_reino_unido": regiao},
                    "conclusoes": conclusoes, "recomendacoes": recomendacoes},
                   ensure_ascii=False, indent=2),
        encoding="utf-8")
    (RESULTADOS / "conclusoes.md").write_text(
        "## Conclusões\n\n" + "\n".join(f"{i}. {c}" for i, c in enumerate(conclusoes, start=1))
        + "\n\n## O que eu testaria na loja\n\n" + "\n".join(f"{i}. {c}" for i, c in enumerate(recomendacoes, start=1))
        + "\n", encoding="utf-8")
    if (PASTA / "painel_modelo.html").exists():
        gerar_painel(t, por_grupo, conclusoes, recomendacoes, r)
    atualizar_readme(conclusoes)

    print("\nTestes")
    print(f"  temporada x outros meses: {temporada}")
    print(f"  outros países x Reino Unido: {regiao}")
    print("\nConclusões")
    for i, c in enumerate(conclusoes, start=1):
        print(f"  {i}. {c}")
    print("\nO que eu testaria na loja")
    for i, c in enumerate(recomendacoes, start=1):
        print(f"  {i}. {c}")
    print("\nPronto: graficos/, resultados/, linkedin-imagem.png e painel.html atualizados.")


if __name__ == "__main__":
    main()
