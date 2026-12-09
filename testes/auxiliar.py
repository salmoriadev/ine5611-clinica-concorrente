"""Funções usadas pelos testes."""

import os
import sys
import time

# para importar os módulos do projeto rodando os testes de qualquer pasta
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def esperar_ate(condicao, tempo_maximo=3.0):
    """Espera até condicao() ser verdadeira ou o tempo acabar."""
    limite = time.time() + tempo_maximo
    while time.time() < limite:
        if condicao():
            return True
        time.sleep(0.01)
    return condicao()


def receber(fila, tempo_maximo=2.0):
    """Tira um item da FilaSincronizada, esperando no máximo tempo_maximo. None se não chegar nada."""
    limite = time.time() + tempo_maximo
    while time.time() < limite:
        item = fila.get_sem_esperar()
        if item is not None:
            return item
        time.sleep(0.01)
    return None
