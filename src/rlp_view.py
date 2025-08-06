import queue
import time
from dataclasses import asdict

import pandas as pd
import plotly.express as px
import streamlit as st

from socket_client import negocio_queue, start_cedro_client

# Inicializa o cliente na primeira execução
if "client_started" not in st.session_state:
    start_cedro_client()
    st.session_state.client_started = True

if "dados" not in st.session_state:
    st.session_state["dados"] = []

# Interface do Streamlit
st.title("Monitor de Negócios - Cedro")

# Placeholder para dados em tempo real
placeholder = st.empty()

INTERVALOS_RLP = [5, 10, 20, 40, 90, 300]
st.sidebar.title("Parâmetros")
intervalo_rlp = st.sidebar.selectbox(
    "Intervalo RLP",
    INTERVALOS_RLP,
    format_func=lambda x: f"{x}s" if x < 60 else f"{x // 60} min",
)


# Loop para atualizar dados
while True:
    try:
        # Pega o próximo item da fila (não bloqueia)
        while True:
            item = negocio_queue.get_nowait()
            st.session_state["dados"].append(item)
    except queue.Empty:
        pass

    if st.session_state["dados"]:
        # Converte para DataFrame
        rlp = pd.DataFrame([asdict(n) for n in st.session_state["dados"]])

        # rlp["soma_quantidade"] = rlp["quantidade"].sum()
        # fig = px.line(
        #     rlp,
        #     x="ativo",
        #     y="soma_quantidade",
        #     # title=f"Dados de {st.session_state['data_selecionada']}",
        #     height=600,
        # )
        s = rlp["horario_negocio"].str.zfill(9)
        hoje = pd.to_datetime(rlp["timestamp_recebimento"]).dt.date.astype(str)
        rlp["hora_bolsa_dt"] = pd.to_datetime(
            hoje
            + " "
            + s.str.slice(0, 2)
            + ":"
            + s.str.slice(2, 4)
            + ":"
            + s.str.slice(4, 6)
            + "."
            + s.str.slice(6, 9),
            format="%Y-%m-%d %H:%M:%S.%f",
        )

        with placeholder.container():
            st.subheader("Últimos Negócios")
            #st.plotly_chart(fig, use_container_width=True)
            regra = f"{intervalo_rlp}s"
            series_rlp = rlp.set_index("hora_bolsa_dt")["quantidade"].resample(regra).sum()
            st.bar_chart(series_rlp)

    # Aguarda um pouco antes da próxima verificação
    time.sleep(0.1)
