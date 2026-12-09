"""Testes da política Múltiplas Filas com Alternância Proporcional."""

import unittest

import auxiliar  # ajusta o sys.path para achar os módulos
from escalonador import Escalonador
from sincronizacao import FilaSincronizada


def criar_filas(prioritarios, comuns):
    fila_prioritarios, fila_comuns = FilaSincronizada(), FilaSincronizada()
    for i in range(1, prioritarios + 1):
        fila_prioritarios.put(f"P{i}")
    for i in range(1, comuns + 1):
        fila_comuns.put(f"C{i}")
    return fila_prioritarios, fila_comuns


def chamar(escalonador, fila_prioritarios, fila_comuns, vezes):
    return [escalonador.escolher_proximo(fila_prioritarios, fila_comuns) for _ in range(vezes)]


class TesteEscalonador(unittest.TestCase):

    def test_regra_geral_3_para_1(self):
        prioritarios, comuns = criar_filas(7, 2)
        ordem = chamar(Escalonador(3), prioritarios, comuns, 9)
        self.assertEqual(ordem, ["P1", "P2", "P3", "C1", "P4", "P5", "P6", "C2", "P7"])

    def test_n_igual_a_1_alterna(self):
        prioritarios, comuns = criar_filas(3, 3)
        self.assertEqual(chamar(Escalonador(1), prioritarios, comuns, 6), ["P1", "C1", "P2", "C2", "P3", "C3"])

    def test_excecao1_so_comuns_e_chega_prioritario(self):
        escalonador = Escalonador(3)
        prioritarios, comuns = criar_filas(0, 5)
        self.assertEqual(chamar(escalonador, prioritarios, comuns, 2), ["C1", "C2"])  # comuns um atrás do outro
        for nome in ["Pa", "Pb", "Pc", "Pd"]:  # chegam prioritários
            prioritarios.put(nome)
        # o primeiro prioritário vem logo depois do comum atual, e o ciclo recomeça
        self.assertEqual(chamar(escalonador, prioritarios, comuns, 5), ["Pa", "Pb", "Pc", "C3", "Pd"])

    def test_excecao2_so_prioritarios_e_chega_comum(self):
        escalonador = Escalonador(3)
        prioritarios, comuns = criar_filas(8, 0)
        self.assertEqual(chamar(escalonador, prioritarios, comuns, 4), ["P1", "P2", "P3", "P4"])  # sem pausas
        comuns.put("Ca")  # chega um comum no meio do bloco (o P4 abriu um bloco novo)
        # o bloco atual termina (P5, P6) e então o comum é chamado
        self.assertEqual(chamar(escalonador, prioritarios, comuns, 4), ["P5", "P6", "Ca", "P7"])

    def test_filas_vazias(self):
        prioritarios, comuns = criar_filas(0, 0)
        self.assertIsNone(Escalonador(3).escolher_proximo(prioritarios, comuns))


if __name__ == "__main__":
    unittest.main()
