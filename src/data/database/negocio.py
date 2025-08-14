
from .utils import gerenciador_transacao


@gerenciador_transacao
def set_negocio(session, valores):
    session.bulk_save_objects(valores)



@gerenciador_transacao
def get_negocios():
    pass
