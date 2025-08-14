from sqlalchemy import TIMESTAMP, BigInteger, Column, Float, Index, Text, text
from sqlalchemy.dialects.postgresql import TIMESTAMP as PG_TIMESTAMP
from sqlalchemy.orm import declarative_base

from .connection import ENGINE, Session

Base = declarative_base()


class NegocioDB(Base):
    __tablename__ = "negocio"

    id = Column(BigInteger, primary_key=True, autoincrement=True)  # PK simples
    horario_negocio = Column(PG_TIMESTAMP(timezone=True), primary_key=True)
    grafico_id = Column(Text, nullable=False, index=True)
    valor = Column(Float, nullable=False)  # considere Numeric(18,8) p/ preços

    __table_args__ = (Index("ix_negocio_grafico_horario", "grafico_id", "horario_negocio"),)


def init_db():
    with ENGINE.begin() as conn:
        # 1) TimescaleDB
        conn.execute(text("CREATE EXTENSION IF NOT EXISTS timescaledb"))

        # 2) Tabelas
        Base.metadata.create_all(bind=conn)

        # 3) Hypertable (se ainda não for)
        conn.execute(
            text("""
            SELECT public.create_hypertable(
                'negocio', 
                'horario_negocio', 
                if_not_exists => TRUE
            )
        """)
        )


def delet():
    with Session() as session:
        session.execute(text("DROP TABLE negocio"))
        session.commit()
