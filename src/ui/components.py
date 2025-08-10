import streamlit as st

from config.models import Negocio
from config.settings import INTERVALOS_RLP, UI_CONFIG
from services.data_processing import DataProcessingService


class RLPComponents:
    """Componentes reutilizáveis para a interface RLP."""

    def __init__(self):
        self.data_processor = DataProcessingService()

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

        # Exibe gráfico
        if not metricas["series_rlp"].empty:
            st.bar_chart(metricas["series_rlp"], height=UI_CONFIG["chart_height_small"])

        # Exibe métricas em colunas
        col1, col2, col3 = st.columns(3)

        with col1:
            st.metric("Total Negócios", f"{metricas['total_negocios']:,.0f}")

        with col2:
            st.metric("Média/Intervalo", f"{metricas['media_por_intervalo']:,.2f}")

        with col3:
            st.metric("Último Preço", f"R$ {metricas['ultimo_preco']:,.2f}")

    def exibir_metricas_por_ativo(self, dados_por_ativo: dict[str, list[Negocio]], intervalo: int):
        for ativo, dados in dados_por_ativo.items():
            if dados:
                self.exibir_metricas_ativo(ativo, dados, intervalo)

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

    def exibir_todos_ativos(self, dados_por_ativo: dict[str, list[Negocio]], intervalo: int):
        # Calcula estatísticas gerais
        stats = self.data_processor.calcular_estatisticas_gerais(dados_por_ativo)

        st.subheader("📊 Monitor RLP - Todos os Ativos")
        st.caption(f"Total de negócios RLP: {stats['total_negocios']:,}")

        if stats["total_negocios"] > 0:
            self.exibir_metricas_por_ativo(dados_por_ativo, intervalo)
        else:
            st.info("🔄 Aguardando dados RLP...")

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

        return ativo_selecionado, fonte_dados, intervalo_rlp
