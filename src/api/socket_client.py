import csv
import datetime
import queue
import re
import socket
import threading
from dataclasses import asdict
from pathlib import Path

import pandas as pd

from .parser import Negocio, parse_socket_message

CEDRO_CONFIG = {
    "host": "datafeed1.cedrotech.com",
    "port": 81,
    "username": "josimar_socket",
    "password": "Mk@d74t57",
}

ATIVOS = ["WINQ25", "WDOU25"]

negocio_queues: dict[str, queue.Queue] = {ativo: queue.Queue() for ativo in ATIVOS}

CSV_PAST = "logs"
CSV_FILENAMES = {ativo: f"{CSV_PAST}/{datetime.datetime.now(tz=datetime.UTC).date()}_{ativo}.csv" for ativo in ATIVOS}
CSV_HEADERS = [
    "ativo",
    "operacao",
    "horario_negocio",
    "preco",
    "corretora_comprou",
    "corretora_vendeu",
    "quantidade",
    "identificador_negocio",
    "condicao_trade",
    "agressor",
    "condicao_trade_original",
    "timestamp_recebimento",
]


class CedroClient:
    def __init__(self, config=CEDRO_CONFIG):
        self.host = config["host"]
        self.port = config["port"]
        self.username = config["username"]
        self.password = config["password"]
        self.sock = None
        self.lock = threading.Lock()
        self._running = False
        self._reader_thread = None

    def connect(self, timeout=10):
        self.sock = socket.create_connection((self.host, self.port), timeout)
        self._send_line("")
        self._send_line(self.username)
        self._send_line(self.password)
        resp = self.sock.recv(4096)
        print(resp.decode("ascii", errors="ignore"))

        self._running = True
        self._reader_thread = threading.Thread(target=self._reader, daemon=True)
        self._reader_thread.start()

    def _send_line(self, line: str):
        with self.lock:
            data = (line + "\r\n").encode("ascii")
            self.sock.sendall(data)

    def _reader(self):
        while self._running:
            try:
                chunk = self.sock.recv(4096)
                if not chunk:
                    print("sem chunk")
                    break
                msg = chunk.decode("ascii", errors="ignore")
                if msg.strip() == "SYN":
                    continue
                on_message(msg)
                print(msg, end="")
            except TimeoutError:
                continue
            except (ConnectionResetError, ConnectionAbortedError, OSError) as ex:
                print(f"Conexão perdida: {ex}")
                break
            except Exception as ex:
                print(f"Erro na leitura: {ex}")
                break

    def send_command(self, command: str):
        if not self.sock:
            raise RuntimeError("Não conectado ao Cedro.")
        self._send_line(command)

    def subscribe_quote(self, symbol: str, monitor: bool = True):
        cmd = f"SQT {symbol}" + ("" if monitor else " N")
        self.send_command(cmd)

    def get_quote_trade(self, symbol: str):
        cmd = f"GQT {symbol} S"
        self.send_command(cmd)

    def unsubscribe_quote(self, symbol: str):
        self.send_command(f"USQ {symbol}")

    def close(self):
        self._running = False
        if self.sock:
            self.send_command("QUIT")
            self.sock.close()
            self.sock = None
        if self._reader_thread and self._reader_thread.is_alive():
            self._reader_thread.join(timeout=1)


def read_csv_data(nome):
    """Lê todos os dados do CSV atual."""
    try:
        if Path(CSV_FILENAMES[nome]).exists():
            return pd.read_csv(CSV_FILENAMES)
        return pd.DataFrame(columns=CSV_HEADERS)
    except Exception as e:
        print(f"❌ Erro ao ler CSV: {e}")
        return pd.DataFrame(columns=CSV_HEADERS)


def get_csv_negocios():
    """Retorna os negócios do CSV convertidos para objetos Negocio."""
    try:
        df = read_csv_data("WINQ25")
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
    except Exception as e:
        print(f"❌ Erro ao converter dados do CSV: {e}")
        return []


def init_csv():
    """Inicializa o arquivo CSV com cabeçalhos se não existir."""
    Path(CSV_PAST).mkdir(parents=True, exist_ok=True)
    for caminho in CSV_FILENAMES.values():
        if not Path(caminho).exists():
            with open(caminho, "w", newline="", encoding="utf-8") as file:
                writer = csv.writer(file)
                writer.writerow(CSV_HEADERS)


def save_to_csv(negocio: Negocio, nome: str):
    """Salva um negócio no CSV."""
    try:
        with open(CSV_FILENAMES[nome], "a", newline="", encoding="utf-8") as file:
            writer = csv.writer(file)
            # Converte o dataclass para dict e extrai os valores na ordem dos headers
            negocio_dict = asdict(negocio)
            row = [negocio_dict[header] for header in CSV_HEADERS]
            writer.writerow(row)
    except Exception as e:
        print(f"❌ Erro ao salvar no CSV: {e}")


def add_negocio(negocio: Negocio):
    """Adiciona negócio à memória e salva no CSV."""
    # Adiciona à memória
    if negocio.is_rlp and negocio.ativo in negocio_queues:
        negocio_queues[negocio.ativo].put(negocio)

    # Salva no CSV
    save_to_csv(negocio, negocio.ativo)

    print(f"✅ Negócio salvo: {negocio.ativo} {'RLP' if negocio.is_rlp else negocio.tipo_negocio}")


def get_negocios_from_queue(ativo: str = None) -> dict[str, list[Negocio]]:
    """Retorna todos os negócios disponíveis nas queues.

    Args:
        ativo: Ativo específico ou None para todos os ativos

    Returns:
        Dict com ativo como chave e lista de negócios como valor
    """
    result = {}

    if ativo:
        # Retorna apenas do ativo específico
        if ativo in negocio_queues:
            negocios = []
            try:
                while True:
                    negocio = negocio_queues[ativo].get_nowait()
                    negocios.append(negocio)
            except queue.Empty:
                pass
            result[ativo] = negocios
    else:
        # Retorna de todos os ativos
        for ativo_name in ATIVOS:
            negocios = []
            try:
                while True:
                    negocio = negocio_queues[ativo_name].get_nowait()
                    negocios.append(negocio)
            except queue.Empty:
                pass
            result[ativo_name] = negocios

    return result


def get_available_ativos() -> list[str]:
    """Retorna lista de ativos disponíveis."""
    return ATIVOS.copy()


init_csv()


def on_message(msg: str):
    if "\r\n" in msg or "\n" in msg:
        sub_mensagens = re.split(r"[\r\n]+", msg)
        for sub_msg in sub_mensagens:
            sub_msg = sub_msg.strip()
            if not sub_msg:
                continue  # Ignora linhas vazias
            negocio = parse_socket_message(sub_msg)
            if negocio:
                add_negocio(negocio)
    else:
        negocio = parse_socket_message(msg.strip())
        if negocio:
            add_negocio(negocio)


client = None


def start_cedro_client():
    """Inicia o cliente Cedro em background."""
    global client
    if client is None:
        client = CedroClient()
        client.connect()
        for ativo in ATIVOS:
            client.get_quote_trade(ativo)
    return client


def stop_cedro_client():
    """Para o cliente Cedro."""
    global client
    if client:
        client.close()
        client = None
