import csv
import datetime
import re
import socket
import threading
import time
from dataclasses import asdict
from pathlib import Path
import queue

from parser import Negocio, parse_socket_message

CEDRO_CONFIG = {
    "host": "datafeed1.cedrotech.com",
    "port": 81,
    "username": "josimar_socket",
    "password": "Mk@d74t57",
}

ATIVO = "WINQ25"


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
            self._reader_thread.join(timeout=2.0)


# negocios_memoria: list[Negocio] = []
negocio_queue = queue.Queue()
# Configuração do CSV
CSV_PAST = "logs"
CSV_FILENAME = f"{CSV_PAST}/{datetime.datetime.now(tz=datetime.UTC).date()}.csv"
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


def init_csv():
    """Inicializa o arquivo CSV com cabeçalhos se não existir."""
    Path(CSV_PAST).mkdir(parents=True, exist_ok=True)
    if not Path(CSV_FILENAME).exists():
        with open(CSV_FILENAME, "w", newline="", encoding="utf-8") as file:
            writer = csv.writer(file)
            writer.writerow(CSV_HEADERS)


def save_to_csv(negocio: Negocio):
    """Salva um negócio no CSV."""
    try:
        with open(CSV_FILENAME, "a", newline="", encoding="utf-8") as file:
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
    if negocio.is_rlp:
        negocio_queue.put(negocio)

    # Salva no CSV
    save_to_csv(negocio)

    print(f"✅ Negócio salvo: {negocio.ativo} {'RLP' if negocio.is_rlp else negocio.tipo_negocio}")


# Inicializa o CSV na primeira execução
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


# Cliente global para ser usado no Streamlit
client = None


def get_negocios_from_queue():
    """Retorna todos os negócios disponíveis na queue."""
    negocios = []
    try:
        while True:
            negocio = negocio_queue.get_nowait()
            negocios.append(negocio)
    except queue.Empty:
        pass
    return negocios


def start_cedro_client():
    """Inicia o cliente Cedro em background."""
    global client
    if client is None:
        client = CedroClient()
        client.connect()
        client.get_quote_trade(ATIVO)
    return client


def stop_cedro_client():
    """Para o cliente Cedro."""
    global client
    if client:
        client.close()
        client = None
