import time
from dataclasses import asdict

import pandas as pd
import streamlit as st

from api.socket_client import get_csv_negocios, start_cedro_client, stop_cedro_client
from config.settings import ATIVOS_VIEW, UI_CONFIG
from data.manager import data_manager
from ui.components import RLPComponents


def _coletar_dados_tempo_real(ativo_selecionado: str) -> dict:
    if ativo_selecionado == "Todos":
        # Coleta novos dados de todos os ativos
        novos_dados = data_manager.get_negocios_from_queue()
        for ativo, negocios in novos_dados.items():
            st.session_state["dados"][ativo].extend(negocios)
        return st.session_state["dados"]

    # Coleta dados do ativo específico
    novos_dados = data_manager.get_negocios_from_queue(ativo_selecionado)
    if ativo_selecionado in novos_dados:
        st.session_state["dados"][ativo_selecionado].extend(novos_dados[ativo_selecionado])
    return st.session_state["dados"]


def _coletar_dados_csv(ativo_selecionado: str) -> dict:
    if ativo_selecionado == "Todos":
        # Coleta dados de todos os ativos do CSV
        dados_csv = {}
        for ativo in ATIVOS_VIEW:
            dados_csv[ativo] = get_csv_negocios(ativo)
        return dados_csv

    # Coleta dados do ativo específico do CSV
    return {ativo_selecionado: get_csv_negocios(ativo_selecionado)}


# Inicialização do cliente Cedro
if "client_started" not in st.session_state:
    start_cedro_client()
    st.session_state.client_started = True

# Inicialização dos dados em sessão
if "dados" not in st.session_state:
    st.session_state["dados"] = {ativo: [] for ativo in ATIVOS_VIEW}


st.set_page_config(layout="wide")

# Componentes de UI
ui_components = RLPComponents()
placeholder = st.empty()

# Controles da sidebar
ativo_selecionado, fonte_dados, intervalo_rlp, intervalo_cvd = ui_components.criar_sidebar_controles(ATIVOS_VIEW)

def consulta_dados():
    dados =_coletar_dados_tempo_real(ativo_selecionado)
    dict_filtrado = {k: v for k, v in dados.items() if k.startswith("CAP_")}
    df = pd.DataFrame()
    for linha in dict_filtrado.values():
        df = pd.concat([df, pd.DataFrame([asdict(n) for n in linha])], ignore_index=True)
    return df

with st.sidebar:
    if st.button("Gerar CSV"):
        with st.spinner("Processando..."):
            df = consulta_dados()
            csv_bytes = df.to_csv(index=False).encode("utf-8")

        st.success("Pronto! Clique para baixar.")
        st.download_button(label="Baixar CSV", data=csv_bytes, file_name="dados.csv", mime="text/csv")

# Loop principal de atualização
try:
    while True:
        # Coleta de dados baseada na fonte selecionada
        if fonte_dados == "Fila (Tempo Real)":
            dados_para_exibir = _coletar_dados_tempo_real(ativo_selecionado)
        else:
            dados_para_exibir = _coletar_dados_csv(ativo_selecionado)

        # Exibição dos dados
        with placeholder.container():
            if ativo_selecionado == "Todos":
                ui_components.exibir_todos_ativos(dados_para_exibir, intervalo_rlp, intervalo_cvd)

        # Intervalo de atualização baseado na fonte
        sleep_time = (
            UI_CONFIG["update_interval_realtime"]
            if fonte_dados == "Fila (Tempo Real)"
            else UI_CONFIG["update_interval_csv"]
        )
        time.sleep(sleep_time)
except KeyboardInterrupt:
    stop_cedro_client()
