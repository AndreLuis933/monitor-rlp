from dataclasses import dataclass
from typing import Optional
import re
from datetime import datetime

@dataclass
class Negocio:
    """Classe para representar um negócio da API Socket"""

    ativo: str
    operacao: str
    horario_negocio: str
    preco: float
    corretora_comprou: int
    corretora_vendeu: int
    quantidade: int
    identificador_negocio: int
    condicao_trade: int
    agressor: str
    condicao_trade_original: str
    timestamp_recebimento: str = None  # Quando foi recebido

    def __post_init__(self):
        if self.timestamp_recebimento is None:
            self.timestamp_recebimento = datetime.now().strftime("%Y-%m-%d %H:%M:%S.%f")

    # Propriedades derivadas
    @property
    def is_rlp(self) -> bool:
        """Verifica se é um negócio RLP"""
        return self.condicao_trade == 2

    @property
    def is_direto(self) -> bool:
        """Verifica se é um negócio direto"""
        return self.condicao_trade == 1

    @property
    def tipo_negocio(self) -> str:
        """Retorna o tipo do negócio baseado na condição"""
        tipos = {
            0: "Não Direto",
            1: "Direto",
            2: "RLP",
            3: "RFQ",
            4: "MIDPOINT TRADE",
            5: "OPENING PRICE (leilão)",
            6: "POINT IN TIME AUCTION",
        }
        return tipos.get(self.condicao_trade, f"Desconhecido ({self.condicao_trade})")

    @property
    def agressor_descricao(self) -> str:
        """Retorna a descrição do agressor"""
        agressores = {"I": "Indefinido", "A": "Comprador", "V": "Vendedor"}
        return agressores.get(self.agressor, f"Desconhecido ({self.agressor})")

def parse_socket_message(message: str) -> Optional[Negocio]:
    """
    Faz o parse de uma mensagem de negociação da API Socket

    Args:
        message: Mensagem no formato da API Socket

    Returns:
        Objeto Negocio ou None se não conseguir fazer o parse
    """
    try:
        # Remove quebras de linha e espaços extras
        clean_message = message.strip().replace("\r\n", "").replace("\n", "").replace("\r", "")

        # Verifica se é uma mensagem de negociação (começa com V:)
        if not clean_message.startswith("V:"):
            return None

        # Divide os campos
        parts = clean_message.split(":")

        # Verifica se tem o número mínimo de campos
        # V:ATIVO:OPERACAO:HORARIO:PRECO:CORR_COMP:CORR_VEND:QTD:ID:COND:AGR:COND_ORIG
        if len(parts) < 12:
            return None

        # Verifica se é uma operação de adição de negócio
        if parts[2] != "A":
            return None

        # Extrai os campos
        ativo = parts[1]
        operacao = parts[2]
        horario_negocio = parts[3]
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
        )

    except (ValueError, IndexError) as e:
        print(f"Erro ao fazer parse da mensagem: {clean_message}")
        print(f"Erro: {e}")
        return None


def is_rlp_trade(negocio: Negocio) -> bool:
    """Verifica se é um negócio RLP"""
    return negocio.is_rlp if negocio else False


def filter_by_corretora(negocio: Negocio, corretora: int) -> bool:
    """Verifica se a corretora está envolvida no negócio"""
    if not negocio:
        return False
    return negocio.corretora_comprou == corretora or negocio.corretora_vendeu == corretora


# # Exemplo de uso
# if __name__ == "__main__":
#     # Teste com suas mensagens (incluindo a problemática)
#     mensagens_teste = [
#         "V:WINQ25:A:135842184:134870:88:88:1:36940320:2:I:L RL",
#         "V:WINQ25:A:140856851:135045:3:3:5:37676950:2:I:RL\r\nV:WINQ25:A:140856910:135045:88:120:2:37676960:0:A:L",
#         "V:WINQ25:A:135842755:134870:4090:39:1:36940450:0:A:L",
#     ]

#     for i, msg in enumerate(mensagens_teste):
#         print(f"\n--- Processando mensagem {i + 1} ---")
#         print(f"Mensagem original: {repr(msg)}")

#         # Se a mensagem tem quebra de linha, pode ter múltiplas mensagens
#         if "\r\n" in msg or "\n" in msg:
#             # Divide por quebras de linha e processa cada uma
#             sub_mensagens = re.split(r"[\r\n]+", msg)
#             for j, sub_msg in enumerate(sub_mensagens):
#                 if sub_msg.strip():
#                     print(f"\nSub-mensagem {j + 1}: {sub_msg}")
#                     negocio = parse_socket_message(sub_msg)
#                     if negocio:
#                         print(f"✅ Parse OK - {negocio.ativo} - Preço: {negocio.preco} - RLP: {negocio.is_rlp}")
#                     else:
#                         print("❌ Falha no parse")
#         else:
#             negocio = parse_socket_message(msg)
#             if negocio:
#                 print(f"✅ Parse OK - {negocio.ativo} - Preço: {negocio.preco} - RLP: {negocio.is_rlp}")
#                 print(f"   Tipo: {negocio.tipo_negocio}")
#                 print(f"   Agressor: {negocio.agressor_descricao}")
#                 print(f"   Corretoras: {negocio.corretora_comprou} -> {negocio.corretora_vendeu}")
#             else:
#                 print("❌ Falha no parse")
