import datetime
from dataclasses import dataclass


@dataclass
class Grafico:
    grafico_id: str
    horario_negocio: datetime.datetime
    valor: float


@dataclass
class Negocio:
    """Classe para representar um negócio da API Socket."""

    ativo: str
    operacao: str
    horario_negocio: datetime.datetime
    preco: float
    corretora_comprou: int
    corretora_vendeu: int
    quantidade: int
    identificador_negocio: int
    condicao_trade: int
    agressor: str
    condicao_trade_original: str
    volume: float

    # Propriedades derivadas
    @property
    def is_rlp(self) -> bool:
        """Verifica se é um negócio RLP."""
        return self.condicao_trade == 2

    @property
    def agressor_descricao(self) -> str:
        """Retorna a descrição do agressor."""
        agressores = {"I": "Indefinido", "A": "Comprador", "V": "Vendedor"}
        return agressores.get(self.agressor, f"Desconhecido ({self.agressor})")
