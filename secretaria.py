"""
Programa Secretária (um processo por secretária, no mínimo 3).

A janela coloca os pedidos (paciente, médico) numa fila. A thread Pedidos tira um de
cada vez, manda ao servidor, mostra a proposta e espera o Confirmar ou o Recusar, que
chega por outra fila. Assim a janela nunca fica esperando o servidor.
"""

import random
import threading
import tkinter as tk
from tkinter import ttk

import config
from gerar_agenda import NOMES, SOBRENOMES
from interface import CaixaDeLog, ignorar_ctrl_c, posicionar
from registro import Registro
from sincronizacao import FilaSincronizada


class Secretaria:

    def __init__(self, numero, fila_do_servidor, pipe_do_servidor, registro):
        self.numero = numero
        self.nome_de_cliente = f"secretaria{numero}"
        self.fila_do_servidor = fila_do_servidor
        self.pipe_do_servidor = pipe_do_servidor
        self.log = registro.log

        self.pedidos = FilaSincronizada()   # (paciente, médico, automático)
        self.decisoes = FilaSincronizada()  # "SIM" ou "NAO"
        self.mutex_proposta = threading.Lock()
        self.proposta_pendente = None       # texto da proposta esperando decisão

    def iniciar_thread(self):
        threading.Thread(target=self.thread_pedidos, name="Pedidos", daemon=True).start()

    def novo_pedido(self, paciente, medico, automatico=False):
        paciente = paciente.replace(";", ",")  # ";" separa os campos no arquivo da agenda
        self.pedidos.put((paciente, medico, automatico))

    def decidir(self, decisao):
        """Chamado pelos botões Confirmar ("SIM") e Recusar ("NAO")."""
        # a proposta é consumida dentro do mutex, então um clique duplo não vira duas decisões
        with self.mutex_proposta:
            if self.proposta_pendente is None:
                return
            self.proposta_pendente = None
        self.decisoes.put(decisao)

    def proposta_atual(self):
        with self.mutex_proposta:
            return self.proposta_pendente

    def thread_pedidos(self):
        while True:
            paciente, medico, automatico = self.pedidos.get()
            self._pedir_horario(paciente, medico, automatico)

    def _pedir_horario(self, paciente, medico, automatico):
        self.log(f"Pedindo horário para {paciente} com {medico}...")
        self.fila_do_servidor.put(("AGENDAR", self.nome_de_cliente, paciente, medico))
        resposta = self.pipe_do_servidor.recv()
        if resposta[0] == "SEM_HORARIO":
            self.log(f"{medico} não tem horário livre nos próximos 3 meses.")
            return

        _, data, contador = resposta
        proposta = f"{paciente} com {medico} em {data} às {config.horario(contador)}"
        decisao = "SIM" if automatico else self._esperar_decisao(proposta)

        self.pipe_do_servidor.send(decisao)
        self.pipe_do_servidor.recv()  # CONFIRMADO ou ENCERRADO: só depois disso vai o próximo pedido
        if decisao == "SIM":
            self.log(f"Agendado: {proposta}.")
        else:
            self.log(f"Recusado: {proposta}. Sessão encerrada.")

    def _esperar_decisao(self, proposta):
        with self.mutex_proposta:
            self.proposta_pendente = proposta
        return self.decisoes.get()  # dorme até a secretária clicar em Confirmar ou Recusar


class JanelaSecretaria:

    def __init__(self, secretaria, registro, posicao=None):
        self.secretaria = secretaria
        self.pedidos_automaticos_gerados = 0

        self.raiz = tk.Tk()
        self.raiz.title(f"Secretária {secretaria.numero}")
        posicionar(self.raiz, 420, 420, posicao)
        self._montar_formulario()
        self._montar_proposta()

        self.texto_fila = ttk.Label(self.raiz, padding=(8, 4))
        self.texto_fila.pack(anchor="w")
        self.caixa_de_log = CaixaDeLog(self.raiz, registro, altura=8)
        self.caixa_de_log.texto.pack(fill="both", expand=True, padx=8, pady=(0, 8))

    def executar(self):
        self.raiz.after(100, self._atualizar)
        self.raiz.mainloop()

    def _montar_formulario(self):
        formulario = ttk.Frame(self.raiz, padding=8)
        formulario.pack(fill="x")
        ttk.Label(formulario, text="Paciente:").grid(row=0, column=0, sticky="w")
        self.campo_paciente = ttk.Entry(formulario, width=28)
        self.campo_paciente.grid(row=0, column=1, sticky="we", pady=2)
        ttk.Label(formulario, text="Médico:").grid(row=1, column=0, sticky="w")
        self.escolha_do_medico = ttk.Combobox(formulario, values=config.MEDICOS, state="readonly", width=26)
        self.escolha_do_medico.current(0)
        self.escolha_do_medico.grid(row=1, column=1, sticky="we", pady=2)
        ttk.Button(formulario, text="Solicitar horário", command=self._solicitar_horario).grid(
            row=2, column=0, columnspan=2, sticky="we", pady=(6, 2))
        ttk.Button(formulario, text="Gerar 5 pedidos automáticos (confirma sozinho)",
                   command=self._gerar_pedidos_automaticos).grid(row=3, column=0, columnspan=2, sticky="we")

    def _montar_proposta(self):
        quadro = ttk.LabelFrame(self.raiz, text="Horário proposto pelo servidor", padding=8)
        quadro.pack(fill="x", padx=8)
        self.texto_proposta = ttk.Label(quadro, text="-", wraplength=380)
        self.texto_proposta.pack(anchor="w")
        botoes = ttk.Frame(quadro)
        botoes.pack(fill="x", pady=(6, 0))
        self.botao_confirmar = ttk.Button(botoes, text="Confirmar", command=lambda: self.secretaria.decidir("SIM"))
        self.botao_recusar = ttk.Button(botoes, text="Recusar", command=lambda: self.secretaria.decidir("NAO"))
        self.botao_confirmar.pack(side="left", expand=True, fill="x")
        self.botao_recusar.pack(side="left", expand=True, fill="x", padx=(6, 0))

    def _solicitar_horario(self):
        paciente = self.campo_paciente.get().strip()
        if paciente:
            self.secretaria.novo_pedido(paciente, self.escolha_do_medico.get())
            self.campo_paciente.delete(0, "end")

    def _gerar_pedidos_automaticos(self):
        for _ in range(5):
            self.pedidos_automaticos_gerados += 1
            nome = f"{random.choice(NOMES)} {random.choice(SOBRENOMES)}"
            paciente = f"{nome} (S{self.secretaria.numero}-{self.pedidos_automaticos_gerados})"
            self.secretaria.novo_pedido(paciente, random.choice(config.MEDICOS), automatico=True)

    def _atualizar(self):
        proposta = self.secretaria.proposta_atual()
        estado_dos_botoes = ["!disabled"] if proposta else ["disabled"]
        self.botao_confirmar.state(estado_dos_botoes)
        self.botao_recusar.state(estado_dos_botoes)
        self.texto_proposta.configure(text=proposta or "-")
        self.texto_fila.configure(text=f"Pedidos esperando: {self.secretaria.pedidos.tamanho()}")
        self.caixa_de_log.atualizar()
        self.raiz.after(200, self._atualizar)


def main(numero, fila_do_servidor, pipe_do_servidor, posicao=None):
    ignorar_ctrl_c()
    registro = Registro(f"secretaria{numero}")
    secretaria = Secretaria(numero, fila_do_servidor, pipe_do_servidor, registro)
    secretaria.iniciar_thread()
    JanelaSecretaria(secretaria, registro, posicao).executar()
