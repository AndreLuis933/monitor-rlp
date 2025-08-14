import logging
import queue
import socket
import threading
import time

from config.logging_config import setup_logger
from config.settings import ATIVOS_DI1, ATIVOS_IND, ATIVOS_TODOS, ATIVOS_VIEW, CEDRO_CONFIG
from data.manager import data_manager

logger = setup_logger(log_level=logging.INFO)
class CedroClient:
    """Cliente para conexão com o feed de dados Cedro."""

    def __init__(self, config: dict | None = None):
        config = config or CEDRO_CONFIG
        self.host = config["host"]
        self.port = config["port"]
        self.username = config["username"]
        self.password = config["password"]
        self.sock: socket.socket | None = None
        self.lock = threading.Lock()
        self._running = False
        self._reader_thread: threading.Thread | None = None
        self.message_queue = queue.Queue(maxsize=10000)
        self._processor_thread: threading.Thread | None = None

        # ✅ MONITORAMENTO SIMPLES
        self.last_monitor_time = 0
        self.monitor_interval = 10

    def connect(self, timeout: int = 10) -> bool:
        """Conecta ao servidor Cedro.

        Args:
            timeout: Timeout da conexão em segundos

        Returns:
            bool: True se conectou com sucesso

        """
        try:
            self.sock = socket.create_connection((self.host, self.port), timeout)

            # Buffer de recepção 1MB (vs padrão ~64KB)
            self.sock.setsockopt(socket.SOL_SOCKET, socket.SO_RCVBUF, 1024 * 1024)
            # Buffer de envio 1MB
            self.sock.setsockopt(socket.SOL_SOCKET, socket.SO_SNDBUF, 1024 * 1024)
            # Desabilita Nagle para menor latência
            self.sock.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)

            self._send_line("")
            self._send_line(self.username)
            self._send_line(self.password)

            resp = self.sock.recv(4096)
            print(f"📡 Resposta do servidor: {resp.decode('ascii', errors='ignore')}")

            self._running = True
            self._reader_thread = threading.Thread(target=self._reader, daemon=True)
            self._reader_thread.start()

            self._processor_thread = threading.Thread(target=self._processor, daemon=True)
            self._processor_thread.start()

            data_manager.start()

            print("✅ Conectado ao Cedro com sucesso")
            return True

        except Exception as e:
            print(f"❌ Erro ao conectar ao Cedro: {e}")
            return False

    def _send_line(self, line: str):
        """Envia uma linha para o servidor."""
        with self.lock:
            if self.sock:
                data = (line + "\r\n").encode("ascii")
                self.sock.sendall(data)

    def _reader(self):
        """Thread que lê mensagens do servidor continuamente."""
        buffer = ""
        while self._running and self.sock:
            try:
                chunk = self.sock.recv(65536)
                if not chunk:
                    break

                buffer += chunk.decode("ascii", errors="ignore")

                # Processa mensagens completas
                while "\n" in buffer:
                    line, buffer = buffer.split("\n", 1)
                    if line.strip():
                        try:
                            self.message_queue.put_nowait(line.strip())
                        except queue.Full:
                            continue

            except TimeoutError:
                continue
            except (ConnectionResetError, ConnectionAbortedError, OSError) as ex:
                print(f"📡 Conexão perdida: {ex}")
                break
            except Exception as ex:
                print(f"❌ Erro na leitura: {ex}")
                break

        self._running = False

    def _processor(self):
        """Thread dedicada para processamento."""
        while self._running:
            try:
                msg = self.message_queue.get(timeout=1)

                # Verifica erros primeiro
                if msg.startswith("E:"):
                    print(f"Error received: {msg[2:]}")
                    continue

                data_manager.process_socket_message(msg)

                self._check_queue_monitor()

            except queue.Empty:
                self._check_queue_monitor()
                continue

    def _check_queue_monitor(self):
        """Verifica se deve mostrar o status da fila (a cada 30s)."""
        current_time = time.time()

        # Verifica se passaram 30 segundos desde o último monitor
        if current_time - self.last_monitor_time >= self.monitor_interval:
            queue_size = self.message_queue.qsize()
            queue_usage = (queue_size / 10000) * 100
            if queue_usage > 10:
                print(f"📊 Fila: {queue_size:,}/10,000 ({queue_usage:.1f}%)")

            self.last_monitor_time = current_time

    def send_command(self, command: str):
        """Envia um comando para o servidor.

        Args:
            command: Comando a ser enviado

        """
        if not self.sock:
            raise RuntimeError("Não conectado ao Cedro.")
        self._send_line(command)
        # print(f"📤 Comando enviado: {command}")

    def subscribe_quote(self, symbol: str, monitor: bool = True):
        """Subscreve para cotações de um símbolo.

        Args:
            symbol: Símbolo do ativo
            monitor: Se deve monitorar continuamente

        """
        cmd = f"SQT {symbol}" + ("" if monitor else " N")
        self.send_command(cmd)

    def get_quote_trade(self, symbol: str):
        """Solicita dados de negociação para um símbolo.

        Args:
            symbol: Símbolo do ativo

        """
        cmd = f"GQT {symbol} S"
        self.send_command(cmd)

    def unsubscribe_quote(self, symbol: str):
        """Remove subscrição de um símbolo.

        Args:
            symbol: Símbolo do ativo

        """
        self.send_command(f"USQ {symbol}")

    def close(self):
        """Fecha a conexão com o servidor."""
        self._running = False

        if self.sock:
            try:
                self.send_command("QUIT")
                self.sock.close()
            except Exception:
                pass
            finally:
                self.sock = None
        data_manager.stop()
        if self._reader_thread and self._reader_thread.is_alive():
            self._reader_thread.join(timeout=1)
            self._processor_thread.join(timeout=1)

        print("📡 Conexão com Cedro encerrada")


_client: CedroClient | None = None


def start_cedro_client() -> CedroClient | None:
    """Inicia o cliente Cedro em background.

    Returns:
        Instância do cliente ou None se erro

    """
    global _client

    ativos_di1_set = set(ATIVOS_DI1["CAP_di1"])
    lista = ["WINQ25"]

    if _client is None:
        _client = CedroClient()
    if _client.connect():
        for i, ativo in enumerate(ATIVOS_TODOS):
            if ativo in ativos_di1_set:
                _client.subscribe_quote(ativo)

            _client.get_quote_trade(ativo)

            if i % 10 == 9:
                time.sleep(0.3)
    _client = None


def stop_cedro_client():
    """Para o cliente Cedro."""
    global _client

    if _client:
        _client.close()
        _client = None


def get_csv_negocios(ativo: str | None = None):
    """Função de compatibilidade - retorna negócios do CSV."""
    if ativo:
        result = data_manager.get_negocios_from_csv(ativo)
        return result.get(ativo, [])

    # Retorna apenas do primeiro ativo para compatibilidade
    result = data_manager.get_negocios_from_csv(ATIVOS_TODOS[0])
    return result.get(ATIVOS_TODOS[0], [])
