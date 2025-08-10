from dataclasses import asdict
from typing import Any

import pandas as pd

from config.models import Negocio


class DataProcessingService:
    """Serviço responsável pelo processamento e análise de dados."""

    @staticmethod
    def processar_dados(dados_negocios: list[Negocio]) -> pd.DataFrame:
        if not dados_negocios:
            return pd.DataFrame()

        # Converte para DataFrame
        df = pd.DataFrame([asdict(n) for n in dados_negocios])

        # Processa timestamps
        s = df["horario_negocio"].astype(str).str.zfill(9)
        hoje = pd.to_datetime(df["timestamp_recebimento"]).dt.date.astype(str)

        df["hora_bolsa_dt"] = pd.to_datetime(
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

        return df

    @staticmethod
    def calcular_metricas_rlp(df: pd.DataFrame, intervalo_segundos: int) -> dict[str, Any]:
        if df.empty:
            return {
                "series_rlp": pd.Series(dtype=float),
                "total_negocios": 0,
                "media_por_intervalo": 0.0,
                "ultimo_preco": 0.0,
                "primeiro_preco": 0.0,
                "preco_maximo": 0.0,
                "preco_minimo": 0.0,
            }

        regra = f"{intervalo_segundos}s"
        series_rlp = df.set_index("hora_bolsa_dt")["quantidade"].resample(regra).sum()

        return {
            "series_rlp": series_rlp,
            "total_negocios": int(df["quantidade"].sum()),
            "media_por_intervalo": float(series_rlp.mean()) if not series_rlp.empty else 0.0,
            "ultimo_preco": float(df["preco"].iloc[-1]) if not df.empty else 0.0,
            "primeiro_preco": float(df["preco"].iloc[0]) if not df.empty else 0.0,
            "preco_maximo": float(df["preco"].max()),
            "preco_minimo": float(df["preco"].min()),
        }


    @staticmethod
    def agrupar_por_ativo(dados_negocios: list[Negocio]) -> dict[str, list[Negocio]]:
        resultado = {}
        for negocio in dados_negocios:
            if negocio.ativo not in resultado:
                resultado[negocio.ativo] = []
            resultado[negocio.ativo].append(negocio)

        return resultado

    @staticmethod
    def calcular_estatisticas_gerais(dados_por_ativo: dict[str, list[Negocio]]) -> dict[str, Any]:
        total_negocios = sum(len(dados) for dados in dados_por_ativo.values())
        ativos_com_dados = [ativo for ativo, dados in dados_por_ativo.items() if dados]

        return {
            "total_negocios": total_negocios,
            "total_ativos": len(dados_por_ativo),
            "ativos_com_dados": len(ativos_com_dados),
            "ativos_ativos": ativos_com_dados,
        }
