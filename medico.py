"""
Programa Front End dos Médicos (um processo por médico).

Protocolo com o Terminal: o médico manda ("PRONTO", índice), espera o nome do paciente,
atende e manda ("TERMINEI", índice, paciente). Depois volta para o começo.
"""

import random
import threading
import time
import tkinter as tk
from tkinter import ttk

import config
from interface import CaixaDeLog, ignorar_ctrl_c, posicionar
from registro import Registro


def atender_pacientes(profissional, avisos_ao_terminal, minha_fila, segundos_por_hora, janela=None):
    """
    Laço de atendimento de um médico (profissional = índice) ou do plantonista
    (profissional = "plantonista"). Também é usado, sem janela, pelos médicos
    simulados quando o Terminal roda sozinho.
    """
    while True:
        avisos_ao_terminal.put(("PRONTO", profissional))
        if janela:
            janela.mostrar_situacao("Livre, aguardando paciente")

        paciente = minha_fila.get()  # bloqueia até o Terminal mandar alguém
        duracao = random.uniform(0.6, 0.95) * segundos_por_hora  # sempre menos de 1 hora simulada
        if janela:
            janela.mostrar_situacao(f"Atendendo {paciente}")
        time.sleep(duracao)

        avisos_ao_terminal.put(("TERMINEI", profissional, paciente))
        if janela:
            janela.registrar_atendido(paciente, duracao)


class JanelaFrontEnd:
    """Janela dos front ends (médicos e plantonista)."""

    def __init__(self, titulo, registro, posicao=None):
        self.registro = registro
        self.mutex = threading.Lock()  # protege situacao e atendidos
        self.situacao = "Iniciando..."
        self.atendidos = []

        self.raiz = tk.Tk()
        self.raiz.title(titulo)
        posicionar(self.raiz, 330, 330, posicao)
        ttk.Label(self.raiz, text=titulo, font=("TkDefaultFont", 13, "bold")).pack(pady=(8, 0))
        self.texto_situacao = ttk.Label(self.raiz, font=("TkDefaultFont", 11))
        self.texto_situacao.pack(pady=4)
        ttk.Label(self.raiz, text="Pacientes atendidos:").pack(anchor="w", padx=8)
        self.lista_atendidos = tk.Listbox(self.raiz, height=5)
        self.lista_atendidos.pack(fill="x", padx=8)
        self.caixa_de_log = CaixaDeLog(self.raiz, registro, altura=6)
        self.caixa_de_log.texto.pack(fill="both", expand=True, padx=8, pady=8)

    def executar(self):
        self.raiz.after(100, self._atualizar)
        self.raiz.mainloop()

    # chamados pela thread de atendimento: só guardam o estado, quem desenha é a janela

    def mostrar_situacao(self, situacao):
        with self.mutex:
            self.situacao = situacao
        self.registro.log(situacao)

    def registrar_atendido(self, paciente, duracao):
        with self.mutex:
            self.atendidos.append(paciente)
        self.mostrar_situacao(f"Terminou {paciente} ({duracao:.1f} s)")

    def _atualizar(self):
        with self.mutex:
            situacao = self.situacao
            atendidos = list(self.atendidos)
        self.texto_situacao.configure(text=situacao)
        if self.lista_atendidos.size() != len(atendidos):
            self.lista_atendidos.delete(0, "end")
            for nome in atendidos:
                self.lista_atendidos.insert("end", nome)
            self.lista_atendidos.see("end")
        self.caixa_de_log.atualizar()
        self.raiz.after(250, self._atualizar)


def main(indice_medico, avisos_ao_terminal, minha_fila, segundos_por_hora=config.SEGUNDOS_POR_HORA,
         posicao=None):
    ignorar_ctrl_c()
    registro = Registro(f"medico{indice_medico + 1}")
    janela = JanelaFrontEnd("Front End - " + config.MEDICOS[indice_medico], registro, posicao)
    threading.Thread(target=atender_pacientes, name="Atendimento", daemon=True,
                     args=(indice_medico, avisos_ao_terminal, minha_fila, segundos_por_hora, janela)).start()
    janela.executar()
