import datetime
from dataclasses import dataclass


@dataclass
class Grafico:
    grafico_id: str
    horario_negocio: datetime.datetime
    valor:float

@dataclass
class Negocio:
    """Classe para representar um negócio da API Socket."""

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
    volume: float
    timestamp_recebimento: str = None  # Quando foi recebido

    def __post_init__(self):
        """Inicializa o timestamp de recebimento se não for fornecido."""
        if self.timestamp_recebimento is None:
            self.timestamp_recebimento = datetime.datetime.now(tz=datetime.UTC).strftime("%Y-%m-%d %H:%M:%S.%f")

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


