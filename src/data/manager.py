import logging
import re
import threading
import time
from dataclasses import asdict
from queue import Empty, Full, Queue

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
from data.database.models_db import NegocioDB, delet, init_db
from data.database.negocio import set_negocio
from services.data_processing import DataProcessingService
from services.queue_service import QueueService

logger = logging.getLogger(__name__)


class DataManager:
    """Gerenciador principal que coordena todos os serviços de dados."""

    def __init__(
        self,
        out_queue_maxsize: int = 10000,
        batch_size: int = 5000,
        max_latency_s: float = 0.2,
        max_db_retries: int = 7,
        base_backoff_s: float = 0.2,
        max_backoff_s: float = 3.0,
    ):
        self.queue_service = QueueService()
        self.data_processor = DataProcessingService()

        self.di_vencimento: dict[str, int] = {}
        self.message_queue = Queue(maxsize=out_queue_maxsize)

        self.BATCH_SIZE = batch_size
        self.MAX_LAT_S = max_latency_s
        self.MAX_DB_RETRIES = max_db_retries
        self.BASE_BACKOFF = base_backoff_s
        self.MAX_BACKOFF = max_backoff_s

        self._shutdown = threading.Event()
        self._writer_thread = threading.Thread(target=self._db_writer, daemon=True, name="DBWriter")

        init_db()

    def start(self):
        if not self._writer_thread.is_alive():
            self._writer_thread.start()
            logger.info("DB writer thread iniciado.")

    def stop(self, timeout: float = 2.0):
        self._shutdown.set()
        self._writer_thread.join(timeout=timeout)
        if self._writer_thread.is_alive():
            logger.warning("DB writer ainda ativo após timeout de shutdown.")
        else:
            logger.info("DB writer finalizado com sucesso.")

    def _db_writer(self):
        batch = []
        last_flush = time.time()

        def should_flush() -> bool:
            return (len(batch) >= self.BATCH_SIZE) or (batch and (time.time() - last_flush) >= self.MAX_LAT_S)

        while not self._shutdown.is_set() or not self.message_queue.empty() or batch:
            timeout = max(0.0, self.MAX_LAT_S - (time.time() - last_flush))
            try:
                item = self.message_queue.get(timeout=timeout)
                batch.append(item)
            except Empty:
                pass

            if should_flush():
                attempt = 0
                while True:
                    try:
                        # Escreve em transação e com UPSERT/idempotência
                        set_negocio(batch)
                        last_flush = time.time()
                        batch.clear()
                        break
                    except Exception as e:
                        attempt += 1
                        backoff = min(self.MAX_BACKOFF, self.BASE_BACKOFF * (2 ** (attempt - 1)))
                        logger.warning("Erro no DB (tentativa %d): %s. Retentando em %.2fs", attempt, e, backoff)
                        time.sleep(backoff)

    def process_socket_message(self, msg: str) -> None:
        # Permite mensagens multi-linha
        if "\r\n" in msg or "\n" in msg:
            for sub_msg in re.split(r"[\r\n]+", msg):
                sub_msg = sub_msg.strip()
                if sub_msg:
                    self._process_single_message(sub_msg)
        else:
            self._process_single_message(msg.strip())

    def _process_single_message(self, msg: str) -> None:
        """Processa uma única mensagem do socket."""
        try:
            negocio = parse_socket_message(msg)
        except Exception:
            logger.exception("Erro ao parsear mensagem: %r", msg)
            return

        if negocio is None:
            return

        if isinstance(negocio, Negocio):
            try:
                operacao = self.add_negocio(negocio)
            except Exception:
                logger.exception("Erro em add_negocio para: %r", negocio)
                return

            if operacao:
                self.queue_service.add_negocio(operacao)

                db_item = NegocioDB(**asdict(operacao))
                try:
                    self.message_queue.put(db_item, timeout=0.2)
                except Full:
                    logger.warning("Fila para DB cheia; descartando item ")

        elif isinstance(negocio, dict):
            self.di_vencimento.update(negocio)

    def ativo_em_dicionario(self, ativo, dicionario: dict, *, keys=False):
        """Verifica se um ativo está em qualquer lista de valores do dicionário."""
        itens = dicionario.values() if not keys else dicionario.keys()
        return any(ativo in lista for lista in itens)

    def add_negocio(self, negocio: Negocio) -> bool:
        if negocio.ativo not in ATIVOS_TODOS:
            return None

        inner_dict = next(iter(ATIVOS_IBOV_PESSOS.values()))
        grafico_id = None
        valor = 0
        if negocio.agressor != "I":
            if self.ativo_em_dicionario(negocio.ativo, ATIVOS_BOVA):
                valor = negocio.volume if negocio.agressor == "A" else -negocio.volume
                grafico_id = next(iter(ATIVOS_BOVA.keys()))
                return Grafico(grafico_id=grafico_id, horario_negocio=negocio.horario_negocio, valor=valor)

            if self.ativo_em_dicionario(negocio.ativo, inner_dict, keys=True):
                grafico_id = next(iter(ATIVOS_IBOV_PESSOS.keys()))
                volume = negocio.volume * ATIVOS_IBOV_PESSOS[grafico_id][negocio.ativo] / len(ATIVOS_IBOV_PESSOS)
                valor = volume if negocio.agressor == "A" else -volume
                return Grafico(grafico_id=grafico_id, horario_negocio=negocio.horario_negocio, valor=valor)

            if self.ativo_em_dicionario(negocio.ativo, ATIVOS_IND):
                volume = negocio.volume if negocio.ativo == "WINQ25" else negocio.volume / 5
                valor = volume if negocio.agressor == "A" else -volume
                grafico_id = next(iter(ATIVOS_IND.keys()))
                return Grafico(grafico_id=grafico_id, horario_negocio=negocio.horario_negocio, valor=valor)

            if self.ativo_em_dicionario(negocio.ativo, ATIVOS_DI1):
                du = self.di_vencimento.get(negocio.ativo, None)
                if du is None:
                    return None
                taxa = negocio.preco / 100.0
                pu = 100000.0 / ((1.0 + taxa) ** (du / 252.0))
                volume = pu * negocio.quantidade
                valor = volume if negocio.agressor == "A" else -volume
                grafico_id = next(iter(ATIVOS_DI1.keys()))
                return Grafico(grafico_id=grafico_id, horario_negocio=negocio.horario_negocio, valor=valor)

        elif negocio.is_rlp:
            if self.ativo_em_dicionario(negocio.ativo, ATIVOS_RLP_DOL):
                return Grafico(
                    grafico_id=next(iter(ATIVOS_RLP_DOL.keys())),
                    horario_negocio=negocio.horario_negocio,
                    valor=negocio.quantidade,
                )

            if self.ativo_em_dicionario(negocio.ativo, ATIVOS_RLP_WIN):
                return Grafico(
                    grafico_id=next(iter(ATIVOS_RLP_WIN.keys())),
                    horario_negocio=negocio.horario_negocio,
                    valor=negocio.quantidade,
                )

        return None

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


# Instância global do gerenciador
data_manager = DataManager()
