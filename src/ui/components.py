import os
import time
from dataclasses import asdict
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd
import plotly.express as px
import streamlit as st

from config.models import Grafico, Negocio
from config.settings import INTERVALOS_CVD, INTERVALOS_RLP, UI_CONFIG
from services.data_processing import DataProcessingService


class RLPComponents:
    """Componentes reutilizáveis para a interface RLP."""

    def __init__(self):
        self.data_processor = DataProcessingService()
        self.last_monitor_time = time.time()
        self.inicio = time.time()

    def exibir_metricas_ativo(self, ativo: str, dados: list[Negocio], intervalo: int):
        if not dados:
            st.info(f"Nenhum dado RLP disponível para {ativo}")
            return

        st.subheader(f"📊 {ativo}")

        # Processa dados
        df = self.data_processor.processar_dados(dados)
        if df.empty:
            st.info(f"Nenhum dado processável para {ativo}")
            return

        # Calcula métricas
        metricas = self.data_processor.calcular_metricas_rlp(df, intervalo)
        series_rlp = df.set_index("horario_negocio")["valor"].resample(intervalo).sum()

        # Exibe gráfico
        if not metricas["series_rlp"].empty:
            st.bar_chart(metricas["series_rlp"], height=UI_CONFIG["chart_height_small"])

    def exibir_metricas_por_ativo(self, dados_por_ativo: dict[str, list[Negocio]], intervalo: int):
        for ativo, dados in dados_por_ativo.items():
            if dados:
                self.exibir_metricas_ativo(ativo, dados, intervalo)

    def exibir_todos_ativos(self, dados_por_ativo: dict[str, list[Negocio]], intervalo_rlp: int, intervalo_cvd: int):
        # Calcula estatísticas gerais
        # stats = self.data_processor.calcular_estatisticas_gerais(dados_por_ativo)
        total_negocios = sum(len(dados) for dados in dados_por_ativo.values())
        current_time = time.time()
        tempo_decorrido = current_time - self.last_monitor_time
        tempo_decorrido_inicio = current_time - self.inicio

        st.caption(f"Total de negócios : {total_negocios:,}")
        st.caption(f"Tempo de atualização: {tempo_decorrido:.2f}s")
        st.caption(f"Tempo que esta sendo execultado: {tempo_decorrido_inicio / 60:.2f}m")
        self.last_monitor_time = current_time

        if total_negocios > 0:
            # self.exibir_metricas_por_ativo(dados_por_ativo, intervalo)
            self.grafico_rlp(dados_por_ativo, intervalo_rlp)
            if os.getenv("ONLY_RLP") != "true":
                self.multiplos_graficos(dados_por_ativo, intervalo_cvd)
        else:
            st.info("🔄 Aguardando dados RLP...")

    def multiplos_graficos(self, dados: dict[str, list[Grafico]], intervalo_cvd: int, normalizacao="z_score"):
        dict_filtrado = {k: v for k, v in dados.items() if k.startswith("CAP_")}
        df = pd.DataFrame()
        for linha in dict_filtrado.values():
            df = pd.concat([df, pd.DataFrame([asdict(n) for n in linha])], ignore_index=True)

        if not df.empty:
            df_total_diario = df.sort_values(["horario_negocio", "grafico_id"])

            df_total_diario = self._calcular_acumulado(df_total_diario)

            df_total_diario = self._aplicar_normalizacao_simples(df_total_diario, normalizacao)

            tempo_limite = datetime.now(tz=ZoneInfo("America/Sao_Paulo")) - timedelta(minutes=intervalo_cvd)
            df_total_diario = df_total_diario[df_total_diario["horario_negocio"] >= tempo_limite]

            titulos = {
                "min_max": "CVD Acumulado Normalizado (0-1) - Múltiplos Ativos",
                "rebasing": "CVD Acumulado Rebaseado (Base 100) - Múltiplos Ativos",
                "z_score": "CVD Acumulado Z-Score - Múltiplos Ativos",
                "percentual": "CVD Acumulado Variação % - Múltiplos Ativos",
            }

            fig = px.line(
                df_total_diario,
                x="horario_negocio",
                y="valor",
                color="grafico_id",
                title=titulos.get(normalizacao, "CVD Acumulado - Múltiplos Ativos"),
                line_shape="spline",
            )

            fig.update_layout(
                height=400,
                hovermode="x unified",
                legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1),
                xaxis_title="Horário",
                yaxis_title="Valor Acumulado Normalizado" if normalizacao == "min_max" else "Valor Acumulado",
                template="plotly_white",
            )

            # Remover range fixo para permitir que o acumulado seja visualizado corretamente
            if normalizacao == "rebasing":
                fig.update_yaxes(title="Base 100 Acumulado")
            elif normalizacao == "percentual":
                fig.update_yaxes(title="Variação % Acumulada")

            fig.update_traces(
                line={"width": 2},
                hovertemplate="<b>%{fullData.name}</b><br>Horário: %{x}<br>Valor Acumulado: %{y:.3f}<br><extra></extra>",
            )

            chart_key = f"multiplos_graficos_{int(time.time() * 1000)}"
            st.plotly_chart(fig, use_container_width=True, key=chart_key)

    def _calcular_acumulado(self, df: pd.DataFrame) -> pd.DataFrame:
        """Calcula valores acumulados para cada grafico_id separadamente."""
        resultado_frames = []

        for grafico_id in df["grafico_id"].unique():
            grupo = df[df["grafico_id"] == grafico_id].copy()
            grupo["valor"] = grupo["valor"].cumsum()
            resultado_frames.append(grupo)

        return pd.concat(resultado_frames, ignore_index=True)

    def _aplicar_normalizacao_simples(self, df: pd.DataFrame, tipo: str) -> pd.DataFrame:
        """Versão sem groupby.apply para máxima compatibilidade."""
        resultado_frames = []

        for grafico_id in df["grafico_id"].unique():
            grupo = df[df["grafico_id"] == grafico_id].copy()
            valores = grupo["valor"].values

            if tipo == "min_max":
                valor_min = valores.min()
                valor_max = valores.max()
                valores_norm = (
                    (valores - valor_min) / (valor_max - valor_min) * 100
                    if valor_max != valor_min
                    else np.zeros_like(valores)
                )

            elif tipo == "rebasing":
                primeiro_valor = valores[0]
                valores_norm = (valores / primeiro_valor) * 100 if primeiro_valor != 0 else np.ones_like(valores) * 100

            elif tipo == "z_score":
                media = valores.mean()
                desvio = valores.std()
                valores_norm = (valores - media) / desvio if desvio != 0 else np.zeros_like(valores)

            elif tipo == "percentual":
                primeiro_valor = valores[0]
                valores_norm = (
                    ((valores - primeiro_valor) / primeiro_valor) * 100
                    if primeiro_valor != 0
                    else np.zeros_like(valores)
                )
            else:
                valores_norm = valores

            grupo["valor"] = valores_norm
            resultado_frames.append(grupo)

        return pd.concat(resultado_frames, ignore_index=True)

    def grafico_rlp(self, dados: dict[str, list[Grafico]], intervalo, max_barras=50):
        dict_filtrado = {k: v for k, v in dados.items() if k.startswith("RLP_")}
        colunas = len(dict_filtrado)
        regra = f"{intervalo}s"
        col = st.columns(colunas)
        for i, (key, value) in enumerate(dict_filtrado.items()):
            with col[i]:
                st.write(f"Gráfico para {key}")
                df = self.data_processor.processar_dados(value)
                if not df.empty:
                    series_rlp = df.set_index("horario_negocio")["valor"].resample(regra).sum()
                    series_rlp_limitada = series_rlp.tail(max_barras)
                    st.bar_chart(series_rlp_limitada, height=UI_CONFIG["chart_height_small"])

    def exibir_ativo_unico(self, ativo: str, dados: list[Negocio], intervalo: int):
        if not dados:
            st.info(f"🔄 Aguardando dados RLP para {ativo}...")
            return

        st.subheader(f"📊 Monitor RLP - {ativo}")
        st.caption(f"Total de negócios RLP: {len(dados):,}")

        # Processa dados
        df = self.data_processor.processar_dados(dados)
        if df.empty:
            st.info(f"Nenhum dado processável para {ativo}")
            return

        # Calcula métricas
        metricas = self.data_processor.calcular_metricas_rlp(df, intervalo)

        # Exibe gráfico principal
        if not metricas["series_rlp"].empty:
            st.bar_chart(metricas["series_rlp"], height=UI_CONFIG["chart_height"])

        # Exibe métricas principais
        col1, col2, col3 = st.columns(3)

        with col1:
            st.metric("Total Negócios", f"{metricas['total_negocios']:,.0f}")

        with col2:
            st.metric("Média/Intervalo", f"{metricas['media_por_intervalo']:,.2f}")

        with col3:
            st.metric("Último Preço", f"R$ {metricas['ultimo_preco']:,.2f}")

        # Métricas adicionais em uma segunda linha
        col4, col5, col6 = st.columns(3)

        with col4:
            st.metric("Primeiro Preço", f"R$ {metricas['primeiro_preco']:,.2f}")

        with col5:
            st.metric("Preço Máximo", f"R$ {metricas['preco_maximo']:,.2f}")

        with col6:
            st.metric("Preço Mínimo", f"R$ {metricas['preco_minimo']:,.2f}")

    def criar_sidebar_controles(self, ativos_disponiveis: list[str]):
        st.sidebar.title("Parâmetros")

        # Seleção de ativo
        # ativo_selecionado = st.sidebar.selectbox(
        #     "Ativo",
        #     ["Todos", *ativos_disponiveis],
        #     index=0,
        #     help="Escolha um ativo específico ou 'Todos' para visualizar todos",
        # )
        ativo_selecionado = "Todos"

        # Fonte de dados
        # fonte_dados = st.sidebar.radio(
        #     "Fonte de Dados",
        #     ["Fila (Tempo Real)", "CSV (Histórico)"],
        #     index=0,
        #     help="Escolha entre dados da fila em tempo real ou dados salvos no CSV",
        # )
        fonte_dados = "Fila (Tempo Real)"

        # Intervalo RLP
        intervalo_rlp = st.sidebar.selectbox(
            "Intervalo RLP",
            INTERVALOS_RLP,
            format_func=lambda x: f"{x}s" if x < 60 else f"{x // 60} min",
        )

        intervalo_cvd = st.sidebar.selectbox(
            "Intervalo RLP",
            INTERVALOS_CVD,
            format_func=lambda x: f"{x} min" if x < 60 else f"{x // 60}h" if x % 60 == 0 else f"{x // 60}h {x % 60}min",
        )

        return ativo_selecionado, fonte_dados, intervalo_rlp, intervalo_cvd
