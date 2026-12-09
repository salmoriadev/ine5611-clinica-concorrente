"""Programa Front End do Plantonista: o mesmo laço dos médicos, com profissional = "plantonista"."""

import threading

import config
from interface import ignorar_ctrl_c
from medico import JanelaFrontEnd, atender_pacientes
from registro import Registro


def main(avisos_ao_terminal, minha_fila, segundos_por_hora=config.SEGUNDOS_POR_HORA, posicao=None):
    ignorar_ctrl_c()
    registro = Registro("plantonista")
    janela = JanelaFrontEnd("Front End - Plantonista", registro, posicao)
    threading.Thread(target=atender_pacientes, name="Atendimento", daemon=True,
                     args=("plantonista", avisos_ao_terminal, minha_fila, segundos_por_hora, janela)).start()
    janela.executar()
