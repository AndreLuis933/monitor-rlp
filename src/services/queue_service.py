import queue

from config.models import Grafico, Negocio
from config.settings import ATIVOS_VIEW


class QueueService:
    """Serviço responsável pelo gerenciamento de filas de negócios."""

    def __init__(self):
        self.negocio_queues: dict[str, queue.Queue] = {ativo: queue.Queue() for ativo in ATIVOS_VIEW}

    def add_negocio(self, negocio: Grafico):
        if negocio.grafico_id in self.negocio_queues:
            self.negocio_queues[negocio.grafico_id].put(negocio)
        else:
            print("id nao existente na fila")



    def get_negocios(self, ativo: str | None = None) -> dict[str, list[Grafico]]:
        result = {}

        if ativo:
            # Retorna apenas do ativo específico
            if ativo in self.negocio_queues:
                result[ativo] = self._get_all_from_queue(ativo)
        else:
            # Retorna de todos os ativos
            for ativo_name in ATIVOS_VIEW:
                result[ativo_name] = self._get_all_from_queue(ativo_name)
        return result

    def _get_all_from_queue(self, ativo: str) -> list[Grafico]:
        negocios = []
        try:
            while True:
                negocio = self.negocio_queues[ativo].get_nowait()
                negocios.append(negocio)
        except queue.Empty:
            pass

        return negocios

    def get_queue_sizes(self) -> dict[str, int]:
        return {ativo: q.qsize() for ativo, q in self.negocio_queues.items()}

    def clear_queue(self, ativo: str) -> int:
        if ativo not in self.negocio_queues:
            return 0

        count = 0
        try:
            while True:
                self.negocio_queues[ativo].get_nowait()
                count += 1
        except queue.Empty:
            pass

        return count

    def clear_all_queues(self) -> dict[str, int]:
        return {ativo: self.clear_queue(ativo) for ativo in ATIVOS_VIEW}
