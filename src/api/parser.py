import datetime
from zoneinfo import ZoneInfo

from config.models import Negocio


def parse_socket_message(message: str) -> Negocio | None:
    """Faz o parse de uma mensagem de negociação da API Socket.

    Args:
        message: Mensagem no formato da API Socket

    Returns:
        Objeto Negocio ou None se não conseguir fazer o parse

    """
    try:
        # Remove quebras de linha e espaços extras
        clean_message = message.strip().replace("\r\n", "").replace("\n", "").replace("\r", "")

        # Verifica se é uma mensagem de negociação (começa com V:)
        if clean_message == "SYN" or clean_message in [
            "Welcome to Cedro Crystal",
            "Username:",
            "Password:",
            "You are connected",
        ]:
            return None
        if not clean_message.startswith("V:"):
            print("nao é um negociação",clean_message)
            return None

        # Divide os campos
        parts = clean_message.split(":")

        # Verifica se tem o número mínimo de campos
        # V:ATIVO:OPERACAO:HORARIO:PRECO:CORR_COMP:CORR_VEND:QTD:ID:COND:AGR:COND_ORIG
        if len(parts) < 12:
            print("mensagem inválida", clean_message)
            return None

        # Verifica se é uma operação de adição de negócio
        if parts[2] != "A":
            print("Operação não é de adição de negócio", clean_message)
            return None

        raw = parts[3]
        s = f"{raw:09d}"  # HHMMSSmmm

        hh = int(s[0:2])
        mm = int(s[2:4])
        ss = int(s[4:6])
        us = int(s[6:9]) * 1000  # milissegundos -> microssegundos

        tz = ZoneInfo("America/Sao_Paulo")
        agora = datetime.datetime.now(tz=tz)

        # Cria um datetime timezone-aware diretamente, sem passar por naive
        horario_completo = agora.replace(hour=hh, minute=mm, second=ss, microsecond=us)

        # Extrai os campos
        ativo = parts[1]
        operacao = parts[2]
        horario_negocio = horario_completo
        preco = float(parts[4])
        corretora_comprou = int(parts[5])
        corretora_vendeu = int(parts[6])
        quantidade = int(parts[7])
        identificador_negocio = int(parts[8])
        condicao_trade = int(parts[9])
        agressor = parts[10]

        # A condição do trade original pode ter múltiplos campos
        condicao_trade_original = ":".join(parts[11:]) if len(parts) > 11 else ""

        return Negocio(
            ativo=ativo,
            operacao=operacao,
            horario_negocio=horario_negocio,
            preco=preco,
            corretora_comprou=corretora_comprou,
            corretora_vendeu=corretora_vendeu,
            quantidade=quantidade,
            identificador_negocio=identificador_negocio,
            condicao_trade=condicao_trade,
            agressor=agressor,
            condicao_trade_original=condicao_trade_original,
            volume=preco * quantidade,
        )

    except (ValueError, IndexError) as e:
        print(f"Erro ao fazer parse da mensagem: {clean_message}")
        print(f"Erro: {e}")
        return None
