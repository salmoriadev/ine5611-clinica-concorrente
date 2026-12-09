"""Log de cada programa: grava em logs/<programa>.log e guarda as linhas para a janela."""

import os
import threading
import time

import config
from sincronizacao import FilaSincronizada


class Registro:

    def __init__(self, nome_do_programa, relogio=None, mostrar_na_janela=True):
        os.makedirs(config.PASTA_DE_LOGS, exist_ok=True)
        caminho = os.path.join(config.PASTA_DE_LOGS, nome_do_programa + ".log")
        self._arquivo = open(caminho, "w", encoding="utf-8")
        self._mutex = threading.Lock()
        self._relogio = relogio  # só o Terminal tem relógio
        self._mostrar_na_janela = mostrar_na_janela
        # as threads não mexem no tkinter: a janela tira as linhas desta fila
        self.linhas_para_janela = FilaSincronizada()

    def log(self, mensagem):
        # lê o relógio antes de pegar o mutex do log, para os dois locks nunca ficarem aninhados
        hora = f"[{config.horario(self._relogio.contador())}] " if self._relogio else ""
        linha = f"{hora}[{threading.current_thread().name}] {mensagem}"

        with self._mutex:
            if self._arquivo.closed:  # o programa já está encerrando
                return
            self._arquivo.write(time.strftime("%H:%M:%S ") + linha + "\n")
            self._arquivo.flush()
        if self._mostrar_na_janela:
            self.linhas_para_janela.put(linha)

    def fechar(self):
        with self._mutex:
            self._arquivo.close()
