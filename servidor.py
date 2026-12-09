"""
Programa Servidor: guarda a agenda e atende os pedidos das secretárias e do Terminal.

Threads: Principal (lê a fila de pedidos e cria uma Atendente por pedido),
Atendente-N (trata um pedido e termina) e Persistencia (grava o arquivo de tempos em tempos).

Todos os clientes mandam pedidos pela mesma fila e recebem as respostas pelo seu pipe:
  ("AGENDAR", cliente, paciente, médico)  -> ("PROPOSTA", data, contador), espera "SIM" ou "NAO"
                                             e responde ("CONFIRMADO", data, contador) ou ("ENCERRADO",);
                                             ("SEM_HORARIO",) se não tiver horário livre
  ("CONSULTAR", cliente, paciente, data)  -> ("CONSULTA", médico, contador) ou ("SEM_CONSULTA",)
  ("ENCERRAR",)                           -> grava a agenda e termina (mandado pelo main.py)

Toda conversa termina com uma mensagem do servidor, e o cliente só manda outro pedido
depois dela. Assim duas threads atendentes nunca leem o mesmo pipe ao mesmo tempo.
O servidor não conhece o Contador de Tempo, só a data de hoje.
"""

import os
import threading
import time
import tkinter as tk
from tkinter import ttk

import config
import gerar_agenda
from agenda import Agenda
from interface import CaixaDeLog, ignorar_ctrl_c, posicionar
from registro import Registro


class Servidor:

    def __init__(self, fila_de_pedidos, pipes_dos_clientes, arquivo=config.ARQUIVO_DA_AGENDA, registro=None):
        self.fila_de_pedidos = fila_de_pedidos
        self.pipes_dos_clientes = pipes_dos_clientes  # nome do cliente -> ponta do pipe do lado do servidor
        self.arquivo = arquivo
        self.registro = registro or Registro("servidor")
        self.log = self.registro.log

        self.agenda = Agenda()
        if not os.path.exists(arquivo):
            gerar_agenda.gerar(arquivo)
            self.log("O arquivo da agenda não existia: agenda inicial gerada.")
        ignoradas = self.agenda.carregar_arquivo(arquivo)
        self.log(f"Agenda carregada de {os.path.basename(arquivo)} ({ignoradas} linhas ignoradas).")

        # números mostrados na janela
        self.mutex_estatisticas = threading.Lock()
        self.pedidos_atendidos = 0
        self.atendentes_ativas = 0
        self.ultima_gravacao = "-"
        self.encerrado = threading.Event()

    def iniciar_threads(self):
        threading.Thread(target=self.thread_principal, name="Principal", daemon=True).start()
        threading.Thread(target=self.thread_persistencia, name="Persistencia", daemon=True).start()

    def thread_principal(self):
        numero_do_pedido = 0
        while True:
            pedido = self.fila_de_pedidos.get()
            if pedido[0] == "ENCERRAR":
                self.agenda.salvar_arquivo(self.arquivo, forcar=True)
                self.log("Pedido de encerramento: agenda gravada.")
                self.encerrado.set()
                return
            numero_do_pedido += 1
            threading.Thread(target=self.thread_atendente, args=(pedido,),
                             name=f"Atendente-{numero_do_pedido}", daemon=True).start()

    def thread_atendente(self, pedido):
        with self.mutex_estatisticas:
            self.atendentes_ativas += 1
        try:
            if pedido[0] == "AGENDAR":
                _, cliente, paciente, medico = pedido
                self._atender_agendamento(cliente, paciente, medico)
            elif pedido[0] == "CONSULTAR":
                _, cliente, paciente, data = pedido
                self._atender_consulta(cliente, paciente, data)
            else:
                self.log(f"Pedido desconhecido: {pedido!r}")
        except (EOFError, OSError, KeyError) as erro:
            self.log(f"Erro ao atender {pedido!r}: {erro}")
        finally:
            with self.mutex_estatisticas:
                self.atendentes_ativas -= 1
                self.pedidos_atendidos += 1

    def _atender_agendamento(self, cliente, paciente, medico):
        pipe = self.pipes_dos_clientes[cliente]
        horario_proposto = self.agenda.reservar_primeiro_livre(medico, config.HOJE)
        if horario_proposto is None:
            pipe.send(("SEM_HORARIO",))
            self.log(f"{cliente}: {medico} não tem horário livre.")
            return

        data = config.data_para_texto(horario_proposto.dia)
        hora = config.horario(horario_proposto.contador)
        self.log(f"{cliente} pediu horário para {paciente} com {medico}: proposto {data} {hora} (reservado).")
        pipe.send(("PROPOSTA", data, horario_proposto.contador))

        resposta = pipe.recv()  # sem timeout, como diz o enunciado
        if resposta == "SIM":
            self.agenda.confirmar_reserva(medico, horario_proposto, paciente)
            pipe.send(("CONFIRMADO", data, horario_proposto.contador))
            self.log(f"{cliente} confirmou: {paciente} com {medico} em {data} {hora}.")
        else:
            self.agenda.cancelar_reserva(medico, horario_proposto)
            pipe.send(("ENCERRADO",))
            self.log(f"{cliente} recusou o horário de {medico}; sessão encerrada e horário liberado.")

    def _atender_consulta(self, cliente, paciente, data):
        consulta = self.agenda.buscar_consulta(paciente, config.texto_para_data(data))
        if consulta:
            medico, contador = consulta
            self.pipes_dos_clientes[cliente].send(("CONSULTA", medico, contador))
            self.log(f"Consulta de {paciente} em {data}: {medico} às {config.horario(contador)}.")
        else:
            self.pipes_dos_clientes[cliente].send(("SEM_CONSULTA",))
            self.log(f"Consulta de {paciente} em {data}: nenhuma consulta agendada.")

    def thread_persistencia(self):
        while not self.encerrado.wait(config.SEGUNDOS_ENTRE_GRAVACOES):
            self.gravar_agenda()

    def gravar_agenda(self, forcar=False):
        if self.agenda.salvar_arquivo(self.arquivo, forcar):
            with self.mutex_estatisticas:
                self.ultima_gravacao = time.strftime("%H:%M:%S")
            self.log("Agenda gravada no arquivo.")

    def estatisticas(self):
        with self.mutex_estatisticas:
            return self.pedidos_atendidos, self.atendentes_ativas, self.ultima_gravacao


class JanelaServidor:

    def __init__(self, servidor, posicao=None):
        self.servidor = servidor
        self.atualizacoes = 0

        self.raiz = tk.Tk()
        self.raiz.title("Servidor - Agenda dos médicos")
        posicionar(self.raiz, 620, 520, posicao)

        self.texto_estatisticas = ttk.Label(self.raiz, padding=8)
        self.texto_estatisticas.pack(anchor="w")

        linha = ttk.Frame(self.raiz, padding=(8, 0))
        linha.pack(fill="x")
        ttk.Label(linha, text="Agenda de:").pack(side="left")
        self.escolha_do_medico = ttk.Combobox(linha, values=config.MEDICOS, state="readonly", width=14)
        self.escolha_do_medico.current(0)
        self.escolha_do_medico.pack(side="left", padx=4)
        ttk.Button(linha, text="Gravar agora", command=self._gravar_agora).pack(side="right")

        self.lista_consultas = tk.Listbox(self.raiz, height=10, font="TkFixedFont")
        self.lista_consultas.pack(fill="both", expand=True, padx=8, pady=4)
        ttk.Label(self.raiz, text="Log").pack(anchor="w", padx=8)
        self.caixa_de_log = CaixaDeLog(self.raiz, servidor.registro, altura=9)
        self.caixa_de_log.texto.pack(fill="both", expand=True, padx=8, pady=(0, 8))

    def executar(self):
        self.raiz.after(100, self._atualizar)
        self.raiz.mainloop()

    def _gravar_agora(self):
        # grava numa thread para a janela não travar esperando o arquivo
        threading.Thread(target=self.servidor.gravar_agenda, args=(True,), name="GravarAgora", daemon=True).start()

    def _atualizar(self):
        if self.servidor.encerrado.is_set():
            self.raiz.destroy()
            return
        atendidos, ativas, ultima_gravacao = self.servidor.estatisticas()
        self.texto_estatisticas.configure(text=f"Pedidos atendidos: {atendidos}    Threads atendentes ativas: "
                                               f"{ativas}    Última gravação: {ultima_gravacao}")

        self.atualizacoes += 1
        if self.atualizacoes % 4 == 1:  # a lista só é refeita a cada ~1 s
            self._mostrar_consultas()

        self.caixa_de_log.atualizar()
        self.raiz.after(250, self._atualizar)

    def _mostrar_consultas(self):
        consultas = self.servidor.agenda.consultas_marcadas(self.escolha_do_medico.get(), config.HOJE)
        self.lista_consultas.delete(0, "end")
        for dia, contador, paciente in consultas:
            self.lista_consultas.insert("end", f"{config.data_para_texto(dia)}  {config.horario(contador)}  {paciente}")


def main(fila_de_pedidos, pipes_dos_clientes, com_janela=True, arquivo=config.ARQUIVO_DA_AGENDA, posicao=None,
         nome_do_log="servidor"):
    ignorar_ctrl_c()
    registro = Registro(nome_do_log, mostrar_na_janela=com_janela)
    servidor = Servidor(fila_de_pedidos, pipes_dos_clientes, arquivo, registro)
    servidor.iniciar_threads()
    if com_janela:
        JanelaServidor(servidor, posicao).executar()
    else:
        servidor.encerrado.wait()
    servidor.gravar_agenda(forcar=True)
    registro.fechar()
