"""Política "Múltiplas Filas com Alternância Proporcional": N prioritários para cada comum."""


class Escalonador:
    """
    prioritarios_restantes começa em N e diminui a cada prioritário chamado. Quando
    chega a 0, vai um comum e ele volta para N.

    Exceção 1, só comuns na fila: são chamados um atrás do outro, e cada um reinicia
    o contador. Assim, um prioritário que chegar é o próximo.
    Exceção 2, só prioritários: são chamados sem pausa. Se o bloco de N acaba e não
    tem comum esperando, começa outro bloco.

    Não tem lock próprio: só é usado com o mutex dos não agendados travado.
    """

    def __init__(self, n):
        self.n = n
        self.prioritarios_restantes = n

    def reiniciar(self):
        self.prioritarios_restantes = self.n

    def escolher_proximo(self, fila_prioritarios, fila_comuns):
        """Tira e devolve o próximo paciente, ou None se as duas filas estiverem vazias."""
        tem_prioritario = fila_prioritarios.tamanho() > 0
        tem_comum = fila_comuns.tamanho() > 0

        if tem_prioritario and tem_comum:
            if self.prioritarios_restantes > 0:
                return self._chamar_prioritario(fila_prioritarios)
            return self._chamar_comum(fila_comuns)

        if tem_prioritario:
            if self.prioritarios_restantes == 0:
                self.reiniciar()
            return self._chamar_prioritario(fila_prioritarios)

        if tem_comum:
            return self._chamar_comum(fila_comuns)

        return None

    def _chamar_prioritario(self, fila_prioritarios):
        self.prioritarios_restantes -= 1
        return fila_prioritarios.get()

    def _chamar_comum(self, fila_comuns):
        self.reiniciar()
        return fila_comuns.get()
