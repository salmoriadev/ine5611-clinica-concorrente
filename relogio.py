"""Contador de Tempo do Terminal (0 = 08:00, ..., 10 = 18:00)."""

import threading

import config


class Relogio:
    # Só a thread Contador escreve, mas a leitura também passa pelo mutex.
    # Quem segura este mutex não pega nenhum outro lock.

    def __init__(self):
        self._contador = 0
        self._mutex = threading.Lock()

    def contador(self):
        with self._mutex:
            return self._contador

    def avancar_uma_hora(self):
        """Soma 1 hora. Depois das 18:00 volta para 0 (novo expediente)."""
        with self._mutex:
            if self._contador >= config.CONTADOR_FIM_DO_DIA:
                self._contador = 0
            else:
                self._contador += 1
            return self._contador
