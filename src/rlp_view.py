import time
from dataclasses import asdict

import pandas as pd
import streamlit as st

from api.socket_client import get_available_ativos, get_csv_negocios, get_negocios_from_queue, start_cedro_client

if "client_started" not in st.session_state:
    start_cedro_client()
    st.session_state.client_started = True

if "dados" not in st.session_state:
    st.session_state["dados"] = {ativo: [] for ativo in get_available_ativos()}

st.title("Monitor RLP")

placeholder = st.empty()

INTERVALOS_RLP = [5, 10, 20, 40, 90, 300]
st.sidebar.title("Parâmetros")

# Seleção de ativo
ativo_selecionado = st.sidebar.selectbox(
    "Ativo",
    ["Todos", *get_available_ativos()],
    index=0,
    help="Escolha um ativo específico ou 'Todos' para visualizar todos",
)

fonte_dados = st.sidebar.radio(
    "Fonte de Dados",
    ["Fila (Tempo Real)", "CSV (Histórico)"],
    index=0,
    help="Escolha entre dados da fila em tempo real ou dados salvos no CSV",
)

intervalo_rlp = st.sidebar.selectbox(
    "Intervalo RLP",
    INTERVALOS_RLP,
    format_func=lambda x: f"{x}s" if x < 60 else f"{x // 60} min",
)


def processar_dados(dados_negocios: list):
    """Processa os dados de negócios para criar o DataFrame com timestamps."""
    if not dados_negocios:
        return pd.DataFrame()

    # Converte para DataFrame
    rlp = pd.DataFrame([asdict(n) for n in dados_negocios])
    s = rlp["horario_negocio"].astype(str).str.zfill(9)
    hoje = pd.to_datetime(rlp["timestamp_recebimento"]).dt.date.astype(str)
    rlp["hora_bolsa_dt"] = pd.to_datetime(
        hoje + " " + s.str.slice(0, 2) + ":" + s.str.slice(2, 4) + ":" + s.str.slice(4, 6) + "." + s.str.slice(6, 9),
        format="%Y-%m-%d %H:%M:%S.%f",
    )
    return rlp


def exibir_metricas_por_ativo(dados_por_ativo: dict, intervalo: int):
    """Exibe métricas organizadas por ativo."""
    for ativo, dados in dados_por_ativo.items():
        if not dados:
            continue

        st.subheader(f"📊 {ativo}")

        rlp = processar_dados(dados)
        if not rlp.empty:
            regra = f"{intervalo}s"
            series_rlp = rlp.set_index("hora_bolsa_dt")["quantidade"].resample(regra).sum()

            if not series_rlp.empty:
                st.bar_chart(series_rlp, height=200)

                col1, col2, col3 = st.columns(3)
                with col1:
                    st.metric("Total Negócios", f"{rlp['quantidade'].sum():,.0f}")
                with col2:
                    st.metric("Média/Intervalo", f"{series_rlp.mean():,.2f}")
                with col3:
                    st.metric("Último Preço", f"R$ {rlp['preco'].iloc[-1]:,.2f}")
        else:
            st.info(f"Nenhum dado RLP disponível para {ativo}")


while True:
    if fonte_dados == "Fila (Tempo Real)":
        if ativo_selecionado == "Todos":
            novos_dados = get_negocios_from_queue()
            for ativo, negocios in novos_dados.items():
                st.session_state["dados"][ativo].extend(negocios)
        else:
            novos_dados = get_negocios_from_queue(ativo_selecionado)
            if ativo_selecionado in novos_dados:
                st.session_state["dados"][ativo_selecionado].extend(novos_dados[ativo_selecionado])

        dados_para_exibir = st.session_state["dados"]
    elif ativo_selecionado == "Todos":
        dados_csv = {}
        for ativo in get_available_ativos():
            dados_csv[ativo] = get_csv_negocios(ativo)
        dados_para_exibir = dados_csv
    else:
        dados_para_exibir = {ativo_selecionado: get_csv_negocios(ativo_selecionado)}

    with placeholder.container():
        if ativo_selecionado == "Todos":
            st.subheader("📊 Monitor RLP - Todos os Ativos")
            total_negocios = sum(len(dados) for dados in dados_para_exibir.values())
            st.caption(f"Total de negócios RLP: {total_negocios:,}")

            if total_negocios > 0:
                exibir_metricas_por_ativo(dados_para_exibir, intervalo_rlp)
            else:
                st.info("🔄 Aguardando dados RLP...")
        else:
            # Exibição para ativo específico
            dados_ativo = dados_para_exibir.get(ativo_selecionado, [])
            if dados_ativo:
                st.subheader(f"📊 Monitor RLP - {ativo_selecionado}")
                st.caption(f"Total de negócios RLP: {len(dados_ativo):,}")

                rlp = processar_dados(dados_ativo)
                if not rlp.empty:
                    regra = f"{intervalo_rlp}s"
                    series_rlp = rlp.set_index("hora_bolsa_dt")["quantidade"].resample(regra).sum()

                    if not series_rlp.empty:
                        st.bar_chart(series_rlp, height=300)

                        col1, col2, col3 = st.columns(3)
                        with col1:
                            st.metric("Total Negócios", f"{rlp['quantidade'].sum():,.0f}")
                        with col2:
                            st.metric("Média/Intervalo", f"{series_rlp.mean():,.2f}")
                        with col3:
                            st.metric("Último Preço", f"R$ {rlp['preco'].iloc[-1]:,.2f}")
                else:
                    st.info(f"Nenhum dado RLP disponível para {ativo_selecionado}")
            else:
                st.info(f"🔄 Aguardando dados RLP para {ativo_selecionado}...")

    time.sleep(0.5 if fonte_dados == "Fila (Tempo Real)" else 2.0)
