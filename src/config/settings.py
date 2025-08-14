import datetime
import os
from collections import ChainMap
from itertools import chain
from pathlib import Path

from charset_normalizer import from_path
from dotenv import load_dotenv

load_dotenv()

# Configurações do Cedro
CEDRO_CONFIG = {
    "host": os.getenv("CEDRO_HOST"),
    "port": int(os.getenv("CEDRO_PORT")),
    "username": os.getenv("CEDRO_USERNAME"),
    "password": os.getenv("CEDRO_PASSWORD"),
}


ATIVOS_IBOV_PESSOS = {"CAP_ibov_acoes": {}}


def acoes_ibov():
    """Lê o arquivo CSV do IBOV e popula o dicionário com código do ativo e participação."""
    global ATIVOS_IBOV_PESSOS

    ATIVOS_IBOV_PESSOS["CAP_ibov_acoes"].clear()
    csv_path = Path(__file__).parent.parent.parent / "pesso_ibov" / "ibov_acoes.csv"
    i = 0
    try:
        # Detecta automaticamente a codificação do arquivo
        detection = from_path(csv_path).best()
        if detection is None or detection.encoding is None:
            print(f"Erro: Não foi possível detectar a codificação do arquivo {csv_path}")
            return

        encoding = detection.encoding

        with open(csv_path, "r", encoding=encoding, newline="") as file:
            file_content = file.readlines()

        # Skip header lines
        lines_to_process = file_content[2:]  # Skip first 2 lines

        for line_num, line in enumerate(lines_to_process, start=3):
            line = line.strip()

            if not line or "Quantidade Teórica Total" in line or "Redutor" in line:
                continue

            parts = line.split(";")

            if len(parts) >= 5:
                codigo_ativo = parts[0].strip()
                participacao_str = parts[4].strip().replace(",", ".")

                if not codigo_ativo:
                    continue

                # Remove o ponto e vírgula final se existir
                participacao_str = participacao_str.removesuffix(";")

                try:
                    participacao = float(participacao_str)
                    if participacao >= 0:
                        i += 1
                        ATIVOS_IBOV_PESSOS["CAP_ibov_acoes"][codigo_ativo] = participacao
                except ValueError:
                    print(
                        f"Aviso: Não foi possível converter participação '{participacao_str}' para float na linha {line_num}"
                    )
                    continue
            else:
                print(f"Aviso: Linha {line_num} não possui formato esperado (menos de 5 colunas)")

    except FileNotFoundError:
        print(f"Erro: Arquivo {csv_path} não encontrado")
    except Exception as e:
        print(f"Erro ao ler arquivo CSV: {e}")


acoes_ibov()


def filtra_top_n_por_categoria(dados: dict, n: int = 70) -> dict:
    resultado = {}
    for categoria, dct in dados.items():
        if not isinstance(dct, dict):
            # Se não for um dict interno, apenas copia
            resultado[categoria] = dct
            continue
        itens_ordenados = sorted(dct.items(), key=lambda kv: (-kv[1], kv[0]))
        resultado[categoria] = dict(itens_ordenados[:n])
    return resultado


# ATIVOS_IBOV_PESSOS_filtrado = filtra_top_n_por_categoria(ATIVOS_IBOV_PESSOS, n=69)


ATIVOS_RLP_WIN = {"RLP_win": ["WINV25"]}
ATIVOS_RLP_DOL = {"RLP_dol": ["WDOU25"]}
ATIVOS_BOVA = {"CAP_bova": ["BOVA11"]}
ATIVOS_IND = {"CAP_ind": ["INDQ25", "WINV25"]}

ATIVOS_DI1 = {
    "CAP_di1": [
        "DI1F26",
        "DI1F27",
        "DI1F28",
        "DI1F29",
        "DI1F30",
        "DI1F31",
        "DI1F32",
        "DI1F33",
        "DI1F35",
    ],
}

ATIVOS_VIEW = ChainMap(
    ATIVOS_IBOV_PESSOS,
    ATIVOS_RLP_DOL,
    ATIVOS_BOVA,
    ATIVOS_IND,
    ATIVOS_DI1,
    ATIVOS_RLP_WIN,
)

if os.getenv("ONLY_RLP") == "true":
    ATIVOS_TODOS = list(
        set(
            chain(
                ATIVOS_RLP_WIN["RLP_win"],
                ATIVOS_RLP_DOL["RLP_dol"],
            ),
        ),
    )
else:
    ATIVOS_TODOS = list(
        set(
            chain(
                ATIVOS_RLP_WIN["RLP_win"],
                ATIVOS_RLP_DOL["RLP_dol"],
                ATIVOS_BOVA["CAP_bova"],
                ATIVOS_IND["CAP_ind"],
                ATIVOS_DI1["CAP_di1"],
                ATIVOS_IBOV_PESSOS["CAP_ibov_acoes"].keys(),
            ),
        ),
    )

print(f"Quantidade de ativos monitorados {len(ATIVOS_TODOS)}")

CSV_CONFIG = {
    "base_path": "logs",
    "headers": [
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
    ],
}

# Intervalos RLP disponíveis (em segundos)
INTERVALOS_RLP = [5, 10, 20, 40, 90, 300]

INTERVALOS_CVD = [5, 10, 30, 60, 120, 180]
# Configurações da interface
UI_CONFIG = {
    "update_interval_realtime": 0.5,
    "update_interval_csv": 2.0,
    "chart_height": 300,
    "chart_height_small": 200,
}


def get_csv_filename(ativo: str) -> str:
    """Gera o nome do arquivo CSV para um ativo específico."""
    date_str = datetime.datetime.now(tz=datetime.UTC).date()
    return f"{CSV_CONFIG['base_path']}/{date_str}_{ativo}.csv"


def get_csv_filenames() -> dict[str, str]:
    """Retorna dicionário com nomes de arquivos CSV para todos os ativos."""
    return {ativo: get_csv_filename(ativo) for ativo in ATIVOS_TODOS}
