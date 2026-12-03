from pathlib import Path

import pandas as pd
import plotly.express as px
import streamlit as st


st.set_page_config(page_title="Crédito consignado | Grupo 3", page_icon="📊", layout="wide")

DATA_PATH = Path(__file__).parent / "inadimplencia_consignado.csv"

# Cores fixas em todo o painel:
# - situação do contrato: cinza (em dia) x vermelho (inadimplente), legível também para daltônicos
# - órgão pagador: uma cor por órgão, usada só no gráfico que separa por órgão
# - gráficos de uma série só: azul
PALETTE = {"Em dia": "#a3adb8", "Inadimplente": "#c8553d"}
PAYER_PALETTE = {"inss": "#315f86", "federal": "#de9d38", "estadual": "#1f8a70", "municipal": "#7b5ea7"}
SERIES_COLOR = "#477da5"
LINE_COLOR = "#315f86"


def br_num(valor, casas=0):
    """Número no formato brasileiro: 1.234,56."""
    return f"{valor:,.{casas}f}".replace(",", "X").replace(".", ",").replace("X", ".")


def br_pct(valor, casas=2):
    """Proporção (0-1) como porcentagem no formato brasileiro: 4,08%."""
    return br_num(valor * 100, casas) + "%"


def estilo(fig):
    """Ajustes comuns: separadores brasileiros (vírgula decimal, ponto de milhar) e margens."""
    fig.update_layout(separators=",.", margin=dict(l=5, r=10, t=55, b=10))
    return fig


@st.cache_data
def load_data():
    df = pd.read_csv(DATA_PATH, parse_dates=["data_contratacao"])
    df["status"] = df["inadimplente"].map({0: "Em dia", 1: "Inadimplente"})
    df["ano_mes"] = df["data_contratacao"].dt.to_period("M").dt.to_timestamp()
    return df


df = load_data()

st.markdown(
    """
    <style>
    .block-container {padding-top: 2rem; padding-bottom: 3rem; max-width: 1440px;}
    [data-testid="stMetric"] {background: #f5f7fa; color: #182331; border: 1px solid #e5e9ef; padding: 16px 18px; border-radius: 12px;}
    [data-testid="stMetricLabel"], [data-testid="stMetricValue"], [data-testid="stMetricDelta"] {color: #182331 !important;}
    h1, h2, h3 {letter-spacing: -0.02em;}
    </style>
    """,
    unsafe_allow_html=True,
)

st.title("Inadimplência em crédito consignado")
st.caption("Grupo 3 · Contratos de janeiro de 2023 a junho de 2025 · Cada linha representa um contrato")

with st.sidebar:
    st.header("Filtros")
    orgaos = sorted(df["orgao_pagador"].dropna().unique().tolist())
    orgao_selecionado = st.multiselect("Órgão pagador", orgaos, default=orgaos)
    canais = sorted(df["canal_contratacao"].dropna().unique().tolist())
    canal_selecionado = st.multiselect("Canal de contratação", canais, default=canais)
    min_date = df["data_contratacao"].min().date()
    max_date = df["data_contratacao"].max().date()
    periodo = st.date_input("Período de contratação", value=(min_date, max_date), min_value=min_date, max_value=max_date, format="DD/MM/YYYY")
    score_range = st.slider("Faixa de score", 0, 1000, (0, 1000), step=10)
    st.caption("A taxa é a proporção de contratos com inadimplência igual a 1 no recorte.")

if len(periodo) == 2:
    start_date, end_date = periodo
else:
    start_date = end_date = periodo[0]

filtered = df[
    df["orgao_pagador"].isin(orgao_selecionado)
    & df["canal_contratacao"].isin(canal_selecionado)
    & df["data_contratacao"].dt.date.between(start_date, end_date)
    & df["score_credito"].between(score_range[0], score_range[1])
].copy()

if filtered.empty:
    st.warning("Nenhum contrato corresponde aos filtros selecionados.")
    st.stop()

total = len(filtered)
taxa = filtered["inadimplente"].mean()
valor_medio = filtered["valor_emprestado"].mean()
score_medio = filtered["score_credito"].mean()

k1, k2, k3 = st.columns(3)
k1.metric("Contratos no recorte", br_num(total))
k2.metric("Taxa de inadimplência", br_pct(taxa))
k3.metric("Valor médio emprestado", "R$ " + br_num(valor_medio))
st.caption(f"Score médio no recorte: {score_medio:.0f} pontos · Os filtros afetam todos os gráficos e a tabela.")

st.divider()

# ---------------------------------------------------------------------------------------------
st.header("Pergunta 1 · Como a inadimplência varia ao longo do tempo?")
monthly = filtered.groupby("ano_mes", as_index=False).agg(contratos=("id_contrato", "count"), taxa=("inadimplente", "mean"))
fig = px.line(monthly, x="ano_mes", y="taxa", markers=True, title="1 · Taxa de inadimplência por mês de contratação",
              hover_data={"contratos": ":,", "taxa": ":.2%", "ano_mes": "|%m/%Y"},
              labels={"ano_mes": "Mês de contratação", "taxa": "Taxa de inadimplência", "contratos": "Contratos"})
fig.update_traces(line_color=LINE_COLOR, marker_color=LINE_COLOR, line_width=3)
fig.update_yaxes(tickformat=".1%", title="Contratos inadimplentes (%)")
fig.update_xaxes(tickformat="%m/%Y")
fig.update_layout(hovermode="x unified")
st.plotly_chart(estilo(fig), use_container_width=True)
st.info("Acompanhe a linha mensal e o volume de contratos no hover. No conjunto completo, a menor taxa mensal é 2,41% (abr/2024) "
        "e a maior é 5,79% (jun/2025); a média anual sobe de 3,85% (2023) para 3,91% (2024) e 4,72% (jan–jun/2025). "
        "Filtre só o órgão municipal para ver de onde vem a alta: 7,74% → 10,82% → 14,63%.")

st.divider()

# ---------------------------------------------------------------------------------------------
st.header("Pergunta 2 · Quais grupos apresentam taxas diferentes?")
left, right = st.columns(2)
with left:
    payer = filtered.groupby("orgao_pagador", as_index=False).agg(contratos=("id_contrato", "count"), taxa=("inadimplente", "mean"))
    payer = payer.sort_values("taxa", ascending=True)
    fig2 = px.bar(payer, x="taxa", y="orgao_pagador", orientation="h", title="2 · Taxa de inadimplência por órgão pagador",
                  hover_data={"contratos": ":,", "taxa": ":.2%"}, labels={"orgao_pagador": "Órgão pagador", "taxa": "Taxa de inadimplência", "contratos": "Contratos"},
                  color_discrete_sequence=[SERIES_COLOR])
    fig2.update_traces(texttemplate="%{x:.1%}", textposition="auto")
    fig2.update_xaxes(tickformat=".0%", title="Contratos inadimplentes (%)")
    fig2.update_layout(showlegend=False)
    st.plotly_chart(estilo(fig2), use_container_width=True)
    st.caption("No conjunto completo: municipal 10,58%; estadual 3,36%; INSS 3,04%; federal 0,65%.")

with right:
    by_channel = filtered.groupby(["canal_contratacao", "orgao_pagador"], as_index=False).agg(contratos=("id_contrato", "count"), taxa=("inadimplente", "mean"))
    fig3 = px.bar(by_channel, x="canal_contratacao", y="taxa", color="orgao_pagador", barmode="group", title="3 · Taxa por canal e órgão pagador",
                  hover_data={"contratos": ":,", "taxa": ":.2%"}, labels={"canal_contratacao": "Canal de contratação", "taxa": "Taxa de inadimplência", "orgao_pagador": "Órgão pagador", "contratos": "Contratos"},
                  color_discrete_map=PAYER_PALETTE, category_orders={"orgao_pagador": ["federal", "inss", "estadual", "municipal"]})
    fig3.update_yaxes(tickformat=".0%", title="Contratos inadimplentes (%)")
    fig3.update_layout(legend_title="Órgão")
    st.plotly_chart(estilo(fig3), use_container_width=True)
    st.caption("No conjunto completo, por canal: correspondente 5,23%; digital 4,12%; agência 3,09%.")

st.divider()

# ---------------------------------------------------------------------------------------------
st.header("Pergunta 3 · Como características de risco se associam à inadimplência?")
left, right = st.columns(2)
with left:
    score_plot = filtered.copy()
    score_plot["status"] = pd.Categorical(score_plot["status"], ["Em dia", "Inadimplente"], ordered=True)
    fig4 = px.box(score_plot, x="status", y="score_credito", color="status", points=False, title="4 · Score de crédito por situação do contrato",
                  color_discrete_map=PALETTE, category_orders={"status": ["Em dia", "Inadimplente"]},
                  labels={"status": "Situação", "score_credito": "Score de crédito (pontos)"})
    fig4.update_layout(showlegend=False)
    st.plotly_chart(estilo(fig4), use_container_width=True)
    st.caption("Distribuição do score de crédito segundo a situação do contrato.")

with right:
    sample = filtered.sample(min(3500, len(filtered)), random_state=27) if len(filtered) > 3500 else filtered
    # inadimplentes desenhados por último, para não ficarem escondidos sob os contratos em dia
    sample = sample.sort_values("inadimplente")
    fig5 = px.scatter(sample, x="comprometimento_renda", y="valor_emprestado", color="status", opacity=0.55, title="5 · Valor emprestado versus comprometimento da renda",
                      color_discrete_map=PALETTE, category_orders={"status": ["Em dia", "Inadimplente"]}, log_y=True,
                      hover_data={"uf": True, "orgao_pagador": True, "canal_contratacao": True, "score_credito": True, "num_emprestimos_ativos": True,
                                  "comprometimento_renda": ":.1%", "valor_emprestado": ":,.0f"},
                      labels={"comprometimento_renda": "Parcela / renda (%)", "valor_emprestado": "Valor emprestado (R$, escala log)", "status": "Situação",
                              "uf": "UF", "orgao_pagador": "Órgão", "canal_contratacao": "Canal", "score_credito": "Score", "num_emprestimos_ativos": "Empréstimos ativos"})
    fig5.update_traces(marker_size=5)
    fig5.update_xaxes(tickformat=".0%")
    marcas = [1_000, 3_000, 10_000, 30_000, 100_000, 300_000]
    fig5.update_yaxes(tickvals=marcas, ticktext=["R$ " + br_num(v / 1000) + " mil" for v in marcas])
    fig5.update_layout(legend_title="Situação")
    st.plotly_chart(estilo(fig5), use_container_width=True)
    st.caption("Cada ponto é um contrato (amostra de até 3.500 pontos). Eixo vertical em escala logarítmica; o limite legal da parcela é 35% da renda.")

left, right = st.columns(2)
with left:
    score_bins = pd.cut(filtered["score_credito"], [0, 400, 550, 700, 850, 1000], include_lowest=True,
                        labels=["0–400", "401–550", "551–700", "701–850", "851–1000"])
    score_rates = filtered.assign(faixa_score=score_bins).groupby("faixa_score", observed=False, as_index=False).agg(
        contratos=("id_contrato", "count"), taxa=("inadimplente", "mean"))
    fig6 = px.bar(score_rates, x="faixa_score", y="taxa", title="6 · Taxa de inadimplência por faixa de score",
                  hover_data={"contratos": ":,", "taxa": ":.2%"}, labels={"faixa_score": "Score de crédito (pontos)", "taxa": "Taxa de inadimplência", "contratos": "Contratos"},
                  color_discrete_sequence=[SERIES_COLOR])
    fig6.update_traces(texttemplate="%{y:.1%}", textposition="outside", cliponaxis=False)
    fig6.update_yaxes(tickformat=".0%", title="Contratos inadimplentes (%)")
    fig6.update_layout(showlegend=False)
    st.plotly_chart(estilo(fig6), use_container_width=True)
    st.caption("No conjunto completo: 10,07% até 400 pontos, contra 1,17% entre 851 e 1.000 pontos.")

with right:
    loans = filtered.assign(emprestimos=filtered["num_emprestimos_ativos"].clip(upper=4).map(lambda n: "4 ou mais" if n >= 4 else str(n)))
    loan_rates = loans.groupby("emprestimos", as_index=False).agg(contratos=("id_contrato", "count"), taxa=("inadimplente", "mean"))
    fig7 = px.bar(loan_rates, x="emprestimos", y="taxa", title="7 · Taxa de inadimplência por outros empréstimos ativos",
                  hover_data={"contratos": ":,", "taxa": ":.2%"}, labels={"emprestimos": "Outros empréstimos ativos (quantidade)", "taxa": "Taxa de inadimplência", "contratos": "Contratos"},
                  color_discrete_sequence=[SERIES_COLOR], category_orders={"emprestimos": ["0", "1", "2", "3", "4 ou mais"]})
    fig7.update_traces(texttemplate="%{y:.1%}", textposition="outside", cliponaxis=False)
    fig7.update_xaxes(type="category")  # sem isso o Plotly lê "0".."3" como números e descarta "4 ou mais"
    fig7.update_yaxes(tickformat=".0%", title="Contratos inadimplentes (%)")
    fig7.update_layout(showlegend=False)
    st.plotly_chart(estilo(fig7), use_container_width=True)
    st.caption("No conjunto completo: 2,66% sem outros empréstimos ativos, contra 10,23% com quatro ou mais.")

st.info("Associações descritivas: scores mais baixos e mais empréstimos ativos aparecem junto com taxas maiores. Isso não demonstra causalidade.")

st.divider()

# ---------------------------------------------------------------------------------------------
st.header("Resumo por órgão pagador")
summary = filtered.groupby("orgao_pagador", as_index=False).agg(
    contratos=("id_contrato", "count"),
    inadimplentes=("inadimplente", "sum"),
    taxa_inadimplencia=("inadimplente", "mean"),
    emprestimo_medio=("valor_emprestado", "mean"),
    score_medio=("score_credito", "mean"),
    parcela_media=("valor_parcela", "mean"),
).sort_values("taxa_inadimplencia", ascending=False)
summary["contratos"] = summary["contratos"].map(br_num)
summary["inadimplentes"] = summary["inadimplentes"].map(br_num)
summary["taxa_inadimplencia"] = summary["taxa_inadimplencia"].map(br_pct)
for col in ["emprestimo_medio", "parcela_media"]:
    summary[col] = summary[col].map(lambda x: "R$ " + br_num(x, 2))
summary["score_medio"] = summary["score_medio"].map(br_num)
summary = summary.rename(columns={"orgao_pagador": "Órgão pagador", "contratos": "Contratos", "inadimplentes": "Inadimplentes", "taxa_inadimplencia": "Taxa de inadimplência",
                                  "emprestimo_medio": "Empréstimo médio", "score_medio": "Score médio (pontos)", "parcela_media": "Parcela média (por mês)"})
st.dataframe(summary, use_container_width=True, hide_index=True)
st.caption("Tabela ordenada da maior para a menor taxa de inadimplência no recorte.")

with st.expander("Sobre os dados e os gráficos"):
    st.write("Amostra de contratos de crédito consignado de um banco, fornecida no material do Projeto 2. O indicador inadimplente vale 1 quando houve atraso "
             "superior a 90 dias nos 12 meses seguintes à contratação. A taxa é calculada por contagem de contratos, sem ponderação pelo valor emprestado.")
    st.write("Fonte: arquivo distribuído para o Projeto 2, `inadimplencia_consignado.csv` (50.000 contratos; 17 colunas; 01/01/2023 a 30/06/2025).")
    st.write("Colunas visualizadas: data_contratacao, orgao_pagador, canal_contratacao, score_credito, inadimplente, comprometimento_renda, "
             "valor_emprestado, num_emprestimos_ativos e valor_parcela.")
    st.write("Integrantes: Joao Victor Dumont Mauad · João Pedro Mansolelli · Rennan Destefani Siqueira Lopes")
