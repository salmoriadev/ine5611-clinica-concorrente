"""Mock do Servidor: responde com a agenda fixa de config.AGENDA_DE_HOJE.

Usado quando o Terminal roda sozinho e nos testes. Tem o mesmo consultar() do
ServidorRemoto (terminal.py), então o Terminal não sabe com qual dos dois fala.
"""

import random
import time

import config


class ServidorMock:

    def __init__(self, atraso_maximo=0.3):
        self.atraso_maximo = atraso_maximo
        self.consultas_de_hoje = {paciente.lower(): (config.MEDICOS[indice_medico], contador)
                                  for indice_medico, contador, paciente in config.AGENDA_DE_HOJE}

    def consultar(self, paciente, dia):
        """Devolve (médico, contador) da consulta do paciente no dia, ou None."""
        time.sleep(random.uniform(0, self.atraso_maximo))  # finge o tempo de resposta
        if dia != config.data_para_texto(config.HOJE):
            return None
        return self.consultas_de_hoje.get(paciente.strip().lower())
