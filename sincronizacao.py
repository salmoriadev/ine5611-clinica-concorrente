"""Fila produtor-consumidor usada em todas as filas internas (no lugar de queue.Queue)."""

import threading


class FilaSincronizada:
    """
    Uma lista protegida por um mutex, mais um semáforo que conta quantos itens ela tem.
    O get() dorme no semáforo enquanto a fila está vazia, sem espera ocupada.

    Tem o mesmo put() e get() da multiprocessing.Queue, então o Terminal usa as duas do
    mesmo jeito. Com ordenar_por, a fila fica em ordem por essa chave (empates em ordem
    de chegada).
    """

    def __init__(self, ordenar_por=None):
        self._itens = []
        self._ordenar_por = ordenar_por
        self._mutex = threading.Lock()
        self._quantidade = threading.Semaphore(0)

    def put(self, item):
        with self._mutex:
            self._itens.insert(self._posicao_para(item), item)
        self._quantidade.release()

    def get(self):
        self._quantidade.acquire()
        with self._mutex:
            return self._itens.pop(0)

    def get_sem_esperar(self):
        """Como o get(), mas devolve None em vez de bloquear quando a fila está vazia."""
        if not self._quantidade.acquire(blocking=False):
            return None
        with self._mutex:
            return self._itens.pop(0)

    def esvaziar(self):
        """Tira e devolve todos os itens."""
        removidos = []
        item = self.get_sem_esperar()
        while item is not None:
            removidos.append(item)
            item = self.get_sem_esperar()
        return removidos

    def copiar_itens(self):
        with self._mutex:
            return list(self._itens)

    def tamanho(self):
        with self._mutex:
            return len(self._itens)

    def _posicao_para(self, item):
        """Onde o item entra. Precisa ser chamado com o mutex travado."""
        if self._ordenar_por is None:
            return len(self._itens)
        chave = self._ordenar_por(item)
        for posicao, outro in enumerate(self._itens):
            if chave < self._ordenar_por(outro):
                return posicao
        return len(self._itens)
