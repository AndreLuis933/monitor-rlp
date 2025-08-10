import csv
from dataclasses import asdict
from pathlib import Path

import pandas as pd

from config.models import Negocio
from config.settings import ATIVOS_TODOS, CSV_CONFIG, get_csv_filenames


class CSVService:
    """Serviço responsável por operações com arquivos CSV."""

    def __init__(self):
        self.csv_filenames = get_csv_filenames()
        self.headers = CSV_CONFIG["headers"]
        self.base_path = CSV_CONFIG["base_path"]
        self._init_csv_files()

    def _init_csv_files(self):
        """Inicializa os arquivos CSV com cabeçalhos se não existirem."""
        Path(self.base_path).mkdir(parents=True, exist_ok=True)

        for caminho in self.csv_filenames.values():
            if not Path(caminho).exists():
                with open(caminho, "w", newline="", encoding="utf-8") as file:
                    writer = csv.writer(file)
                    writer.writerow(self.headers)

    def save_negocio(self, negocio: Negocio) -> bool:
        try:
            filename = self.csv_filenames.get(negocio.ativo)
            if not filename:
                print(f"❌ Ativo {negocio.ativo} não configurado para CSV")
                return False

            with open(filename, "a", newline="", encoding="utf-8") as file:
                writer = csv.writer(file)
                negocio_dict = asdict(negocio)
                row = [negocio_dict[header] for header in self.headers]
                writer.writerow(row)
            return True

        except Exception as e:
            print(f"❌ Erro ao salvar no CSV: {e}")
            return False

    def read_csv_data(self, ativo: str) -> pd.DataFrame:
        try:
            filename = self.csv_filenames.get(ativo)
            if filename and Path(filename).exists():
                return pd.read_csv(filename)
            return pd.DataFrame(columns=self.headers)

        except Exception as e:
            print(f"❌ Erro ao ler CSV para {ativo}: {e}")
            return pd.DataFrame(columns=self.headers)

    def get_negocios_from_csv(self, ativo: str | None = None) -> list[Negocio]:
        try:
            if ativo:
                df = self.read_csv_data(ativo)
                return self._dataframe_to_negocios(df)

            # Retorna de todos os ativos
            all_negocios = []
            for ativo_name in ATIVOS_TODOS:
                df = self.read_csv_data(ativo_name)
                all_negocios.extend(self._dataframe_to_negocios(df))
            return all_negocios

        except Exception as e:
            print(f"❌ Erro ao converter dados do CSV: {e}")
            return []

    def _dataframe_to_negocios(self, df: pd.DataFrame) -> list[Negocio]:
        if df.empty:
            return []

        return [
            Negocio(
                ativo=row["ativo"],
                operacao=row["operacao"],
                horario_negocio=row["horario_negocio"],
                preco=row["preco"],
                corretora_comprou=row["corretora_comprou"],
                corretora_vendeu=row["corretora_vendeu"],
                quantidade=row["quantidade"],
                identificador_negocio=row["identificador_negocio"],
                condicao_trade=row["condicao_trade"],
                agressor=row["agressor"],
                condicao_trade_original=row["condicao_trade_original"],
                timestamp_recebimento=row["timestamp_recebimento"],
            )
            for _, row in df.iterrows()
        ]
