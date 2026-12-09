"""
Testes do Terminal sem a janela.

O relógio é avançado na mão (avancar_hora) e o próprio teste faz o papel dos médicos
e do plantonista: manda PRONTO e lê o nome que o Terminal enviou.
"""

import threading
import unittest

from auxiliar import esperar_ate, receber
import config
from servidor_mock import ServidorMock
from sincronizacao import FilaSincronizada
from terminal import Terminal

ANA, BRUNO = 0, 1


class TesteTerminal(unittest.TestCase):

    def setUp(self):
        self.avisos = FilaSincronizada()
        self.filas_dos_medicos = [FilaSincronizada() for _ in config.MEDICOS]
        self.fila_do_plantonista = FilaSincronizada()
        self.terminal = Terminal(ServidorMock(atraso_maximo=0), self.avisos, self.filas_dos_medicos,
                                 self.fila_do_plantonista, segundos_por_hora=1, n=3, nome_do_log="teste_terminal")
        self.terminal.iniciar_threads(com_contador=False)

    def ir_para(self, contador):
        while self.terminal.relogio.contador() != contador:
            self.terminal.avancar_hora()

    def chegar(self, nome, agendado=True, prioritario=False):
        """Registra a chegada e devolve a resposta dada ao paciente."""
        self.terminal.registrar_chegada(nome, agendado, prioritario)
        resposta = receber(self.terminal.respostas_aos_pacientes)
        self.assertIsNotNone(resposta, "sem resposta para " + nome)
        return resposta

    def medico_avisa_pronto(self, indice_medico):
        self.avisos.put(("PRONTO", indice_medico))

    def plantonista_avisa_pronto(self):
        self.avisos.put(("PRONTO", "plantonista"))

    def pacientes_na_fila(self, indice_medico):
        return self.terminal.filas_agendados[indice_medico].tamanho()

    # agendados

    def test_agendado_no_horario_e_chamado(self):
        resposta = self.chegar("Alice")  # Dra. Ana, 08:00
        self.assertIn("consulta com Dra. Ana às 08:00", resposta)
        self.medico_avisa_pronto(ANA)
        self.assertEqual(receber(self.filas_dos_medicos[ANA]), "Alice")

    def test_ok_do_medico_fica_guardado_ate_chegar_paciente(self):
        self.medico_avisa_pronto(BRUNO)
        self.assertIsNone(receber(self.filas_dos_medicos[BRUNO], 0.3))  # ninguém na fila ainda
        self.chegar("Gabriela")  # Dr. Bruno, 10:00
        self.assertEqual(receber(self.filas_dos_medicos[BRUNO]), "Gabriela")

    def test_fila_ordenada_por_horario_da_consulta(self):
        self.chegar("Eduarda")   # Ana 17:00
        self.chegar("Camila")    # Ana 11:00
        self.chegar("Bernardo")  # Ana 09:00
        nomes = [paciente.nome for paciente in self.terminal.filas_agendados[ANA].copiar_itens()]
        self.assertEqual(nomes, ["Bernardo", "Camila", "Eduarda"])

    def test_atrasado_e_recusado(self):
        self.ir_para(1)                   # 09:00
        resposta = self.chegar("Alice")   # a consulta era às 08:00
        self.assertIn("não tem horário agendado válido", resposta)
        self.assertEqual(self.pacientes_na_fila(ANA), 0)

    def test_sem_consulta_agendada(self):
        self.assertIn("não tem consulta agendada", self.chegar("Fulano de Tal"))

    def test_agendado_so_entra_uma_vez_por_dia(self):
        self.chegar("Camila")
        self.assertIn("já passou pelo Terminal hoje", self.chegar("Camila"))  # ainda na fila
        self.assertEqual(self.pacientes_na_fila(ANA), 1)
        self.medico_avisa_pronto(ANA)
        self.assertEqual(receber(self.filas_dos_medicos[ANA]), "Camila")
        self.assertIn("já passou pelo Terminal hoje", self.chegar("Camila"))  # já atendida
        self.ir_para(10)
        self.ir_para(0)  # novo expediente
        self.assertIn("Aguarde na sala de espera", self.chegar("Camila"))

    def test_resposta_do_servidor_chega_no_almoco(self):
        # o paciente chega às 11:00, mas o servidor só responde às 12:00: não entra na fila
        terminal = self.terminal

        class ServidorQueDemora:
            def consultar(self, paciente, dia):
                terminal.avancar_hora()  # o tempo passa enquanto o servidor responde
                return ("Dra. Ana", 7)

        self.ir_para(3)
        terminal.servidor = ServidorQueDemora()
        self.assertIn("almoço", self.chegar("Daniel"))
        self.assertEqual(self.pacientes_na_fila(ANA), 0)

    # almoço, 17:00 e fim do dia

    def test_almoco(self):
        self.ir_para(3)
        self.chegar("Daniel")  # Ana 15:00, chega às 11:00
        self.ir_para(4)        # 12:00
        self.assertIn("almoço", self.chegar("Marcos"))
        self.assertIn("almoço", self.chegar("Avulso", agendado=False))
        self.medico_avisa_pronto(ANA)
        self.assertIsNone(receber(self.filas_dos_medicos[ANA], 0.3))  # ninguém é chamado no almoço
        self.ir_para(6)                                               # 14:00
        self.assertEqual(receber(self.filas_dos_medicos[ANA]), "Daniel")

    def test_depois_das_17h(self):
        self.ir_para(8)
        self.chegar("Eduarda")  # Ana 17:00, chega às 16:00
        self.ir_para(9)         # 17:00
        self.assertIn("após as 17:00", self.chegar("Natália"))
        self.assertIn("após as 17:00", self.chegar("Avulso", agendado=False))
        self.medico_avisa_pronto(ANA)
        self.assertEqual(receber(self.filas_dos_medicos[ANA]), "Eduarda")  # quem já estava é atendido

    def test_reinicializacao(self):
        self.ir_para(7)
        self.chegar("Isabela")  # Bruno 16:00
        self.chegar("Avulso 1", agendado=False)
        self.ir_para(10)        # 18:00, fim do expediente
        self.assertEqual(self.pacientes_na_fila(BRUNO), 0)
        self.assertEqual(self.terminal.fila_comuns.tamanho(), 0)
        self.ir_para(0)
        estado = self.terminal.copiar_estado()
        self.assertEqual(estado.vagas_do_plantao, {"manha": 4, "tarde": 4})
        self.assertEqual(estado.expediente, 2)
        self.assertEqual(estado.prioritarios_restantes, 3)
        self.assertIn("Aguarde na sala de espera", self.chegar("Alice"))

    def test_dia_seguinte_preparado_as_18h(self):
        # às 18:00 ninguém entra, então o estado do dia seguinte já fica pronto ali;
        # quando o contador volta a 0 não sobra nada do dia anterior
        self.chegar("Alice")
        for i in range(4):
            self.chegar(f"Manhã {i}", agendado=False)
        self.ir_para(10)
        estado = self.terminal.copiar_estado()
        self.assertEqual(estado.vagas_do_plantao, {"manha": 4, "tarde": 4})
        self.assertEqual(self.terminal.agendados_que_ja_entraram, set())
        self.assertIn("após as 17:00", self.chegar("Avulso", agendado=False))

    # não agendados

    def test_vagas_por_turno(self):
        for i in range(4):
            self.assertIn("entrou na fila", self.chegar(f"Manhã {i}", agendado=False))
        self.assertIn("Não há mais atendimentos", self.chegar("Manhã 5", agendado=False))
        self.ir_para(6)  # a tarde tem 4 vagas novas
        self.assertIn("Vagas restantes no turno: 3", self.chegar("Tarde 1", agendado=False))

    def test_prioridade_com_o_plantonista(self):
        self.chegar("C1", agendado=False)
        self.chegar("C2", agendado=False)
        self.chegar("P1", agendado=False, prioritario=True)
        self.chegar("P2", agendado=False, prioritario=True)
        chamados = []
        for _ in range(4):
            self.plantonista_avisa_pronto()
            chamados.append(receber(self.fila_do_plantonista))
        self.assertEqual(chamados, ["P1", "P2", "C1", "C2"])

    def test_plantonista_bloqueado_fora_do_turno(self):
        self.ir_para(3)
        self.chegar("Comum", agendado=False)
        self.ir_para(4)
        self.plantonista_avisa_pronto()
        self.assertIsNone(receber(self.fila_do_plantonista, 0.3))
        self.ir_para(6)
        self.assertEqual(receber(self.fila_do_plantonista), "Comum")

    # concorrência

    def test_todos_os_agendados_com_cinco_medicos_concorrentes(self):
        # 21 pacientes e 5 médicos pedindo ao mesmo tempo: ninguém perdido nem repetido,
        # e cada médico recebe os seus pacientes em ordem de horário
        for _, _, paciente in config.AGENDA_DE_HOJE:
            self.terminal.registrar_chegada(paciente, agendado=True)
        total = len(config.AGENDA_DE_HOJE)
        esperar_ate(lambda: sum(self.pacientes_na_fila(i) for i in range(5)) == total)

        recebidos = {indice_medico: [] for indice_medico in range(5)}

        def medico(indice_medico):
            esperados = sum(1 for m, _, _ in config.AGENDA_DE_HOJE if m == indice_medico)
            while len(recebidos[indice_medico]) < esperados:
                self.medico_avisa_pronto(indice_medico)
                nome = receber(self.filas_dos_medicos[indice_medico])
                if nome is None:
                    return
                recebidos[indice_medico].append(nome)
                self.avisos.put(("TERMINEI", indice_medico, nome))

        threads = [threading.Thread(target=medico, args=(i,)) for i in range(5)]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join(10)

        por_horario = sorted(config.AGENDA_DE_HOJE, key=lambda consulta: consulta[1])
        for indice_medico in range(5):
            esperados = [paciente for m, _, paciente in por_horario if m == indice_medico]
            self.assertEqual(recebidos[indice_medico], esperados)


if __name__ == "__main__":
    unittest.main()
