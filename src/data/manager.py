import re

from api.parser import parse_socket_message
from config.models import Grafico, Negocio
from config.settings import (
    ATIVOS_BOVA,
    ATIVOS_DI1,
    ATIVOS_IBOV_PESSOS,
    ATIVOS_IND,
    ATIVOS_RLP_DOL,
    ATIVOS_RLP_WIN,
    ATIVOS_TODOS,
)
from services.csv_service import CSVService
from services.data_processing import DataProcessingService
from services.queue_service import QueueService


class DataManager:
    """Gerenciador principal que coordena todos os serviços de dados."""

    def __init__(self):
        self.csv_service = CSVService()
        self.queue_service = QueueService()
        self.data_processor = DataProcessingService()

    def process_socket_message(self, msg: str) -> bool:
        if "\r\n" in msg or "\n" in msg:
            # Mensagem com múltiplas linhas
            sub_mensagens = re.split(r"[\r\n]+", msg)

            for sub_msg in sub_mensagens:
                sub_msg = sub_msg.strip()
                if not sub_msg:
                    continue

                self._process_single_message(sub_msg)

        else:
            self._process_single_message(msg.strip())

    def _process_single_message(self, msg: str) -> bool:
        """Processa uma única mensagem."""
        negocio = parse_socket_message(msg)
        if negocio is not None:
            self.add_negocio(negocio)

    def ativo_em_dicionario(self, ativo, dicionario: dict, *, keys=False):
        """Verifica se um ativo está em qualquer lista de valores do dicionário."""
        itens = dicionario.values() if not keys else dicionario.keys()
        return any(ativo in lista for lista in itens)

    def add_negocio(self, negocio: Negocio) -> bool:
        if negocio.ativo not in ATIVOS_TODOS:
            return

        inner_dict = next(iter(ATIVOS_IBOV_PESSOS.values()))
        operacaoes = []
        grafico_id = None
        valor = 0
        if negocio.agressor != "I":
            if self.ativo_em_dicionario(negocio.ativo, ATIVOS_BOVA):
                valor = negocio.volume if negocio.agressor == "A" else -negocio.volume
                grafico_id = next(iter(ATIVOS_BOVA.keys()))

            elif self.ativo_em_dicionario(negocio.ativo, inner_dict, keys=True):
                grafico_id = next(iter(ATIVOS_IBOV_PESSOS.keys()))
                volume = negocio.volume * ATIVOS_IBOV_PESSOS[grafico_id][negocio.ativo] / len(ATIVOS_IBOV_PESSOS)
                valor = volume if negocio.agressor == "A" else -volume

            elif self.ativo_em_dicionario(negocio.ativo, ATIVOS_IND):
                volume = negocio.volume if negocio.ativo == "WINQ25" else negocio.volume / 5
                valor = volume if negocio.agressor == "A" else -volume
                grafico_id = next(iter(ATIVOS_IND.keys()))

            elif self.ativo_em_dicionario(negocio.ativo, ATIVOS_DI1):
                pass
                # grafico_id = next(iter(ATIVOS_DI1.keys()))
            if grafico_id and valor:
                # print(grafico_id)
                operacaoes.append(Grafico(grafico_id=grafico_id, horario_negocio=negocio.horario_negocio, valor=valor))

        if self.ativo_em_dicionario(negocio.ativo, ATIVOS_RLP_DOL) and negocio.is_rlp:
            operacaoes.append(
                Grafico(
                    grafico_id=next(iter(ATIVOS_RLP_DOL.keys())),
                    horario_negocio=negocio.horario_negocio,
                    valor=negocio.quantidade,
                )
            )

        if self.ativo_em_dicionario(negocio.ativo, ATIVOS_RLP_WIN) and negocio.is_rlp:
            operacaoes.append(
                Grafico(
                    grafico_id=next(iter(ATIVOS_RLP_WIN.keys())),
                    horario_negocio=negocio.horario_negocio,
                    valor=negocio.quantidade,
                ),
            )

        if operacaoes:
            for operacao in operacaoes:
                self.queue_service.add_negocio(operacao)

    def get_negocios_from_queue(self, ativo: str | None = None) -> dict[str, list[Negocio]]:
        return self.queue_service.get_negocios(ativo)

    def get_negocios_from_csv(self, ativo: str | None = None) -> dict[str, list[Negocio]]:
        if ativo:
            negocios = self.csv_service.get_negocios_from_csv(ativo)
            return {ativo: negocios}

        resultado = {}
        for ativo_name in ATIVOS_TODOS:
            negocios = self.csv_service.get_negocios_from_csv(ativo_name)
            resultado[ativo_name] = negocios
        return resultado

    def get_available_ativos(self) -> list[str]:
        """Retorna lista de ativos disponíveis."""
        return ATIVOS_TODOS.copy()

    def get_queue_status(self) -> dict[str, int]:
        """Retorna status das filas."""
        return self.queue_service.get_queue_sizes()

    def clear_queues(self, ativo: str | None = None) -> dict[str, int]:
        if ativo:
            return {ativo: self.queue_service.clear_queue(ativo)}

        return self.queue_service.clear_all_queues()


# Instância global do gerenciador
data_manager = DataManager()
