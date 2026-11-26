"""Validação do período e dos documentos nos dois cadastros de eventos."""
from datetime import datetime
from app.utils.uploads import validate_upload


def validar_periodo(inicio, fim):
    def converter(valor):
        data = datetime.fromisoformat(valor)
        if data.tzinfo is not None or 'T' not in valor:
            raise ValueError('Informe data e horário locais válidos.')
        return data

    try:
        data_inicio = converter(inicio)
        data_fim = converter(fim) if fim else None
    except (ValueError, TypeError):
        raise ValueError('Informe uma data e horário válidos para o evento.') from None
    if data_fim and data_fim < data_inicio:
        raise ValueError('O término do evento não pode ser anterior ao início.')
    return data_inicio.isoformat(timespec='minutes'), data_fim.isoformat(timespec='minutes') if data_fim else None


def validar_documentos(arquivos):
    if not arquivos or len(arquivos) > 6 or not all(validate_upload(arquivo) for arquivo in arquivos):
        raise ValueError('Anexe de 1 a 6 arquivos PDF, PNG ou JPEG válidos de até 10 MB cada, incluindo o requerimento assinado.')
