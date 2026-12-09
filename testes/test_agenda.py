"""Testes da agenda do Servidor: multilista, mutex por médico e reserva provisória."""

import os
import tempfile
import threading
import unittest
from datetime import timedelta

import auxiliar  # ajusta o sys.path para achar os módulos
import config
import gerar_agenda
from agenda import Agenda

HOJE = config.HOJE


class TesteAgenda(unittest.TestCase):

    def test_primeiro_livre_e_a_partir_de_amanha(self):
        horario = Agenda().reservar_primeiro_livre("Dra. Ana", HOJE)
        self.assertEqual((horario.dia, horario.contador), (HOJE + timedelta(days=1), 0))

    def test_reserva_nao_vai_para_outro_e_recusa_libera(self):
        agenda = Agenda()
        primeiro = agenda.reservar_primeiro_livre("Dr. Bruno", HOJE)
        segundo = agenda.reservar_primeiro_livre("Dr. Bruno", HOJE)  # o primeiro está reservado
        self.assertNotEqual((primeiro.dia, primeiro.contador), (segundo.dia, segundo.contador))
        agenda.cancelar_reserva("Dr. Bruno", primeiro)  # a secretária recusou
        self.assertIs(agenda.reservar_primeiro_livre("Dr. Bruno", HOJE), primeiro)

    def test_agendamentos_concorrentes_no_mesmo_medico(self):
        # 40 threads agendando ao mesmo tempo no mesmo médico: nenhum horário repetido
        agenda = Agenda()
        largada = threading.Barrier(40)
        horarios_dados = []
        mutex = threading.Lock()

        def agendar(numero):
            largada.wait()  # todas começam juntas
            horario = agenda.reservar_primeiro_livre("Dra. Carla", HOJE)
            agenda.confirmar_reserva("Dra. Carla", horario, f"Paciente {numero}")
            with mutex:
                horarios_dados.append((horario.dia, horario.contador))

        threads = [threading.Thread(target=agendar, args=(i,)) for i in range(40)]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join(5)
        self.assertEqual(len(horarios_dados), 40)
        self.assertEqual(len(set(horarios_dados)), 40)
        ocupados = sum(1 for h in agenda.agenda_do_medico("Dra. Carla").horarios if h.paciente)
        self.assertEqual(ocupados, 40)

    def test_busca_consulta_do_dia(self):
        with tempfile.TemporaryDirectory() as pasta:
            caminho = os.path.join(pasta, "agenda.txt")
            gerar_agenda.gerar(caminho)
            agenda = Agenda()
            agenda.carregar_arquivo(caminho)
        self.assertEqual(agenda.buscar_consulta("Alice", HOJE), ("Dra. Ana", 0))
        self.assertEqual(agenda.buscar_consulta("  yasmin ", HOJE), ("Dra. Elisa", 9))
        self.assertIsNone(agenda.buscar_consulta("Alice", HOJE + timedelta(days=1)))
        self.assertIsNone(agenda.buscar_consulta("Ninguém", HOJE))

    def test_salvar_e_carregar(self):
        agenda = Agenda()
        horario = agenda.reservar_primeiro_livre("Dr. Davi", HOJE)
        agenda.confirmar_reserva("Dr. Davi", horario, "Teste Persistência")
        with tempfile.TemporaryDirectory() as pasta:
            caminho = os.path.join(pasta, "agenda.txt")
            self.assertTrue(agenda.salvar_arquivo(caminho))
            self.assertFalse(agenda.salvar_arquivo(caminho))  # nada mudou: não grava de novo
            outra = Agenda()
            outra.carregar_arquivo(caminho)
        self.assertEqual(outra.buscar_consulta("Teste Persistência", horario.dia), ("Dr. Davi", horario.contador))


if __name__ == "__main__":
    unittest.main()
