import logging
from functools import wraps

import sqlalchemy

from .connection import Session

logger = logging.getLogger(__name__)


def gerenciador_transacao(func):
    @wraps(func)
    def wrapper(*args, **kwargs):
        try:
            with Session() as session:
                result = func(session, *args, **kwargs)
                session.commit()
                return result
        except sqlalchemy.exc.IntegrityError:
            session.rollback()
            logger.exception(f"Erro de integridade ao executar {func.__name__}: ")
            return None
        except sqlalchemy.exc.SQLAlchemyError:
            session.rollback()
            logger.exception(f"Erro de banco de dados ao executar {func.__name__}: ")
            return None
        except ValueError:
            session.rollback()
            logger.exception(f"Erro de validação em {func.__name__}: ")
            return None
        except Exception:
            session.rollback()
            logger.exception(f"Erro inesperado em {func.__name__}: ")
            raise

    return wrapper
