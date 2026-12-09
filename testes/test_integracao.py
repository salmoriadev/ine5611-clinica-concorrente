"""
Teste de integração: o Servidor de verdade roda em outro processo (sem janela) e o
teste conversa com ele pelos mesmos canais do main.py (Queue e Pipe).
"""

import multiprocessing as mp
import os
import shutil
import tempfile
import threading
import unittest

import auxiliar  # ajusta o sys.path para achar os módulos
import config
import gerar_agenda
import servidor


class TesteIntegracaoComServidor(unittest.TestCase):

    def setUp(self):
        self.pasta = tempfile.mkdtemp()
        self.arquivo = os.path.join(self.pasta, "agenda.txt")
        gerar_agenda.gerar(self.arquivo)

        self.fila_do_servidor = mp.Queue()
        pipes_lado_servidor = {}
        self.pipes_lado_cliente = {}
        for cliente in ["terminal", "secretaria1", "secretaria2", "secretaria3"]:
            pipes_lado_servidor[cliente], self.pipes_lado_cliente[cliente] = mp.Pipe()
        self.processo = mp.Process(target=servidor.main, args=(self.fila_do_servidor, pipes_lado_servidor),
                                   kwargs={"com_janela": False, "arquivo": self.arquivo,
                                           "nome_do_log": "teste_servidor"})
        self.processo.start()

    def tearDown(self):
        if self.processo.is_alive():
            self.processo.terminate()
        self.processo.join(5)
        shutil.rmtree(self.pasta)

    def agendar(self, cliente, paciente, medico, decisao="SIM"):
        """Faz a conversa completa de um agendamento e devolve a proposta recebida."""
        pipe = self.pipes_lado_cliente[cliente]
        self.fila_do_servidor.put(("AGENDAR", cliente, paciente, medico))
        proposta = pipe.recv()
        pipe.send(decisao)
        self.assertEqual(pipe.recv()[0], "CONFIRMADO" if decisao == "SIM" else "ENCERRADO")
        return proposta

    def test_consulta_do_terminal(self):
        hoje = config.data_para_texto(config.HOJE)
        terminal = self.pipes_lado_cliente["terminal"]
        self.fila_do_servidor.put(("CONSULTAR", "terminal", "Camila", hoje))
        self.assertEqual(terminal.recv(), ("CONSULTA", "Dra. Ana", 3))
        self.fila_do_servidor.put(("CONSULTAR", "terminal", "Fulano", hoje))
        self.assertEqual(terminal.recv(), ("SEM_CONSULTA",))

    def test_recusa_libera_o_horario(self):
        recusada = self.agendar("secretaria1", "Recusado", "Dr. Bruno", decisao="NAO")
        aceita = self.agendar("secretaria2", "Aceito", "Dr. Bruno")
        self.assertEqual(recusada, aceita)

    def test_tres_secretarias_ao_mesmo_tempo_no_mesmo_medico(self):
        propostas = {}
        largada = threading.Barrier(3)

        def secretaria(cliente):
            largada.wait()
            for i in range(5):
                propostas[(cliente, i)] = self.agendar(cliente, f"{cliente}-{i}", "Dra. Elisa")

        threads = [threading.Thread(target=secretaria, args=(f"secretaria{n}",)) for n in (1, 2, 3)]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join(10)

        horarios = [(data, contador) for _, data, contador in propostas.values()]
        self.assertEqual(len(horarios), 15)
        self.assertEqual(len(set(horarios)), 15)  # nenhum horário dado a dois pacientes

        # no encerramento o servidor grava a agenda e termina
        self.fila_do_servidor.put(("ENCERRAR",))
        self.processo.join(5)
        self.assertFalse(self.processo.is_alive())
        with open(self.arquivo, encoding="utf-8") as arquivo:
            conteudo = arquivo.read()
        for (cliente, i), (_, data, contador) in propostas.items():
            self.assertIn(f"Dra. Elisa;{data};{contador};{cliente}-{i}", conteudo)


if __name__ == "__main__":
    unittest.main()
