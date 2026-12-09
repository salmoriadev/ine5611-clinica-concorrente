"""
Programa Terminal: recebe os pacientes, mantém as filas de espera e o Contador de Tempo.

Threads: Contador, Chegada, ControleAgendados, ControleNaoAgendados e Receptora
(esta última recebe o PRONTO e o TERMINEI dos médicos e do plantonista).

Ordem de travamento, para não ter deadlock:
  1. mutex_agendados ou mutex_nao_agendados (nunca os dois juntos)
  2. mutex de uma FilaSincronizada
  3. mutex do relógio, do log ou dos atendimentos
Nenhuma thread segura lock enquanto espera o servidor, manda mensagem ou dorme.

No sistema completo o Terminal é iniciado pelo main.py. Para rodar só o Terminal,
com o mock do servidor e médicos simulados: python3 terminal.py [--tique 5] [--n 3]
"""

import argparse
import threading
from dataclasses import dataclass

import config
from config import MEDICOS, PLANTONISTA, horario, turno
from escalonador import Escalonador
from registro import Registro
from relogio import Relogio
from servidor_mock import ServidorMock
from sincronizacao import FilaSincronizada


@dataclass
class Paciente:
    nome: str
    agendado: bool
    prioritario: bool = False
    indice_medico: int = None      # só agendados
    contador_consulta: int = None  # só agendados: horário da consulta no Contador de Tempo


@dataclass
class EstadoDoTerminal:
    """Cópia do estado do Terminal, para a janela mostrar."""
    contador: int
    expediente: int
    filas_agendados: list
    fila_prioritarios: list
    fila_comuns: list
    medicos_livres: list
    plantonista_livre: bool
    vagas_do_plantao: dict
    prioritarios_restantes: int
    atendimentos: dict


def motivo_para_recusar_chegada(contador):
    if contador in config.CONTADORES_DO_ALMOCO:
        return "a clínica está fechada para o almoço (12:00 às 14:00)"
    if contador >= config.CONTADOR_SEM_CHEGADAS:
        return "após as 17:00 a clínica não admite novas chegadas"
    return None


def nome_do_profissional(profissional):
    """profissional é o índice de um médico ou a palavra "plantonista"."""
    return PLANTONISTA if profissional == "plantonista" else MEDICOS[profissional]


def vagas_cheias():
    return {"manha": config.VAGAS_DO_PLANTAO_POR_TURNO, "tarde": config.VAGAS_DO_PLANTAO_POR_TURNO}


class ServidorRemoto:
    """Fala com o Servidor de verdade: o pedido vai pela fila do servidor e a resposta volta pelo pipe."""

    def __init__(self, fila_do_servidor, pipe_do_servidor):
        self.fila_do_servidor = fila_do_servidor
        self.pipe_do_servidor = pipe_do_servidor

    def consultar(self, paciente, dia):
        # só a thread Chegada usa este pipe, então não precisa de lock aqui
        self.fila_do_servidor.put(("CONSULTAR", "terminal", paciente, dia))
        resposta = self.pipe_do_servidor.recv()  # ("CONSULTA", médico, contador) ou ("SEM_CONSULTA",)
        if resposta[0] == "CONSULTA":
            return resposta[1], resposta[2]
        return None


class Terminal:

    def __init__(self, servidor, avisos_dos_profissionais, filas_dos_medicos, fila_do_plantonista,
                 segundos_por_hora=config.SEGUNDOS_POR_HORA, n=config.N_PRIORITARIOS, nome_do_log="terminal"):
        self.servidor = servidor                                  # ServidorRemoto ou ServidorMock
        self.avisos_dos_profissionais = avisos_dos_profissionais  # chegam aqui os PRONTO e TERMINEI
        self.filas_dos_medicos = filas_dos_medicos                # o nome do próximo paciente de cada médico
        self.fila_do_plantonista = fila_do_plantonista
        self.segundos_por_hora = segundos_por_hora
        self.n = n
        self.hoje = config.data_para_texto(config.HOJE)

        self.relogio = Relogio()
        self.registro = Registro(nome_do_log, relogio=self.relogio)
        self.log = self.registro.log

        self.fila_de_chegadas = FilaSincronizada()         # janela -> thread Chegada
        self.respostas_aos_pacientes = FilaSincronizada()  # mensagens que a janela mostra

        # agendados: uma fila por médico, ordenada pelo horário da consulta
        self.mutex_agendados = threading.Lock()
        self.cond_agendados = threading.Condition(self.mutex_agendados)
        self.filas_agendados = [FilaSincronizada(ordenar_por=lambda p: p.contador_consulta) for _ in MEDICOS]
        self.medicos_livres = [False] * len(MEDICOS)
        self.agendados_que_ja_entraram = set()

        # não agendados
        self.mutex_nao_agendados = threading.Lock()
        self.cond_nao_agendados = threading.Condition(self.mutex_nao_agendados)
        self.fila_prioritarios = FilaSincronizada()
        self.fila_comuns = FilaSincronizada()
        self.plantonista_livre = False
        self.vagas_do_plantao = vagas_cheias()
        self.escalonador = Escalonador(n)
        self.expediente = 1

        # quem está atendendo quem (só para a janela)
        self.mutex_atendimentos = threading.Lock()
        self.atendimentos = {}

        # botões "Pausar relógio" e "Avançar 1 hora"
        self.relogio_pausado = threading.Event()
        self.pedido_para_avancar = threading.Event()

    def iniciar_threads(self, com_contador=True):
        threads = [
            ("Chegada", self.thread_atendimento_de_chegada),
            ("ControleAgendados", self.thread_controle_agendados),
            ("ControleNaoAgendados", self.thread_controle_nao_agendados),
            ("Receptora", self.thread_receptora),
        ]
        if com_contador:  # nos testes o relógio é avançado na mão
            threads.append(("Contador", self.thread_contador_de_tempo))
        for nome, funcao in threads:
            threading.Thread(target=funcao, name=nome, daemon=True).start()
        self.log(f"Terminal iniciado. Dia {self.hoje}, 1 hora = {self.segundos_por_hora:.1f} s, "
                 f"escalonamento {self.n}:1.")

    def registrar_chegada(self, nome, agendado, prioritario=False):
        """Chamado pela janela. Só coloca o paciente na fila de chegadas."""
        self.fila_de_chegadas.put(Paciente(nome, agendado, prioritario))

    # Thread Contador de Tempo

    def thread_contador_de_tempo(self):
        while True:
            # dorme um tique; o botão "Avançar 1 hora" acorda antes
            botao_apertado = self.pedido_para_avancar.wait(self.segundos_por_hora)
            self.pedido_para_avancar.clear()
            if self.relogio_pausado.is_set() and not botao_apertado:
                continue
            self.avancar_hora()

    def avancar_hora(self):
        contador = self.relogio.avancar_uma_hora()
        texto = f"Contador de Tempo = {contador} ({horario(contador)})"

        if contador == config.CONTADOR_FIM_DO_DIA:
            self.log(texto + ": fim do expediente.")
            self._dispensar_quem_ficou_nas_filas()
            # o dia seguinte é preparado já às 18:00, quando ninguém mais entra. Se fosse
            # feito no 0, alguém poderia chegar entre a volta do contador e a limpeza e
            # ser tratado com as vagas e a lista de agendados do dia anterior
            self._comecar_novo_expediente()
        elif contador == 0:
            self.log(f"=== Reinicialização: {texto}, novo expediente. ===")
        elif contador == 4:
            self.log(texto + ": almoço. Nenhuma chegada e nenhum atendimento novo até 14:00.")
        elif contador == 6:
            self.log(texto + ": fim do almoço, começa o turno da tarde.")
        elif contador == config.CONTADOR_SEM_CHEGADAS:
            self.log(texto + ": não entram mais pacientes; quem está nas filas continua sendo atendido.")
        else:
            self.log(texto)

        # a hora nova pode abrir ou fechar um turno, então acorda as threads de controle
        with self.cond_agendados:
            self.cond_agendados.notify_all()
        with self.cond_nao_agendados:
            self.cond_nao_agendados.notify_all()

    def _dispensar_quem_ficou_nas_filas(self):
        dispensados = []
        with self.cond_agendados:
            for fila in self.filas_agendados:
                dispensados += fila.esvaziar()
        with self.cond_nao_agendados:
            dispensados += self.fila_prioritarios.esvaziar()
            dispensados += self.fila_comuns.esvaziar()
        for paciente in dispensados:
            self.log(f"{paciente.nome} ficou sem atendimento hoje (fim do expediente).")

    def _comecar_novo_expediente(self):
        with self.cond_agendados:
            self.agendados_que_ja_entraram.clear()
        with self.cond_nao_agendados:
            self.vagas_do_plantao = vagas_cheias()
            self.escalonador.reiniciar()
            self.expediente += 1

    # Thread Atendimento de Chegada

    def thread_atendimento_de_chegada(self):
        while True:
            paciente = self.fila_de_chegadas.get()  # dorme no semáforo até alguém chegar
            if paciente.agendado:
                self._receber_agendado(paciente)
            else:
                self._receber_nao_agendado(paciente)

    def _responder_paciente(self, mensagem):
        # chamado dentro da região crítica, para o log sair na mesma ordem dos eventos
        self.log(mensagem)
        self.respostas_aos_pacientes.put(f"[{horario(self.relogio.contador())}] {mensagem}")

    def _receber_agendado(self, paciente):
        motivo = motivo_para_recusar_chegada(self.relogio.contador())
        if motivo:
            self._responder_paciente(f"{paciente.nome} não pode entrar: {motivo}.")
            return

        self.log(f"{paciente.nome} chegou (consulta agendada). Consultando o servidor...")
        consulta = self.servidor.consultar(paciente.nome, self.hoje)  # sem nenhum lock travado
        if consulta is None:
            self._responder_paciente(f"{paciente.nome} não tem consulta agendada para hoje.")
            return

        nome_medico, contador_consulta = consulta
        paciente.indice_medico = MEDICOS.index(nome_medico)
        paciente.contador_consulta = contador_consulta

        with self.cond_agendados:
            # o relógio pode ter mudado enquanto o servidor respondia, então confere de novo
            motivo = self._motivo_para_recusar_agendado(paciente, nome_medico)
            if motivo:
                self._responder_paciente(motivo)
                return
            self.filas_agendados[paciente.indice_medico].put(paciente)
            self.agendados_que_ja_entraram.add(paciente.nome.lower())
            self.cond_agendados.notify_all()
            self._responder_paciente(f"{paciente.nome}: consulta com {nome_medico} às "
                                     f"{horario(contador_consulta)}. Aguarde na sala de espera.")

    def _motivo_para_recusar_agendado(self, paciente, nome_medico):
        """Mensagem dizendo por que o agendado não pode entrar agora, ou None se ele pode.
        Precisa ser chamado com mutex_agendados travado."""
        agora = self.relogio.contador()
        motivo = motivo_para_recusar_chegada(agora)
        if motivo:
            return f"{paciente.nome} não pode entrar: {motivo}."
        if paciente.contador_consulta < agora:
            return (f"{paciente.nome} não tem horário agendado válido para hoje: a consulta "
                    f"era às {horario(paciente.contador_consulta)} e não há tolerância de atraso.")
        if paciente.nome.lower() in self.agendados_que_ja_entraram:
            return f"{paciente.nome} já passou pelo Terminal hoje (consulta com {nome_medico})."
        return None

    def _receber_nao_agendado(self, paciente):
        with self.cond_nao_agendados:
            agora = self.relogio.contador()
            motivo = motivo_para_recusar_chegada(agora)
            if motivo:
                self._responder_paciente(f"{paciente.nome} não pode entrar: {motivo}.")
                return

            turno_atual = turno(agora)
            if self.vagas_do_plantao[turno_atual] == 0:
                nome_do_turno = "manhã" if turno_atual == "manha" else "tarde"
                self._responder_paciente(f"Não há mais atendimentos de plantão no turno da {nome_do_turno} "
                                         f"({paciente.nome} não entrou).")
                return

            # se é comum ou prioritário, o paciente já respondeu na tela de chegada
            fila = self.fila_prioritarios if paciente.prioritario else self.fila_comuns
            fila.put(paciente)
            self.vagas_do_plantao[turno_atual] -= 1
            self.cond_nao_agendados.notify_all()
            tipo = "prioritário" if paciente.prioritario else "comum"
            self._responder_paciente(f"{paciente.nome} entrou na fila de não agendados ({tipo}). "
                                     f"Vagas restantes no turno: {self.vagas_do_plantao[turno_atual]}.")

    # Thread de Controle da Fila de Agendados

    def thread_controle_agendados(self):
        while True:
            with self.cond_agendados:
                indice_medico = self._medico_livre_com_paciente()
                while indice_medico is None:
                    # solta o mutex e dorme até um OK de médico, uma chegada ou a troca de hora
                    self.cond_agendados.wait()
                    indice_medico = self._medico_livre_com_paciente()
                paciente = self.filas_agendados[indice_medico].get()  # o de menor horário entre os que chegaram
                self.medicos_livres[indice_medico] = False
                self.log(f"{MEDICOS[indice_medico]} chamou {paciente.nome} "
                         f"(consulta das {horario(paciente.contador_consulta)}).")
            self._enviar_paciente(MEDICOS[indice_medico], self.filas_dos_medicos[indice_medico], paciente)

    def _medico_livre_com_paciente(self):
        """Índice de um médico livre que tem paciente esperando, ou None.
        Precisa ser chamado com mutex_agendados travado."""
        if turno(self.relogio.contador()) is None:  # almoço ou fim do dia
            return None
        for indice_medico, livre in enumerate(self.medicos_livres):
            if livre and self.filas_agendados[indice_medico].tamanho() > 0:
                return indice_medico
        return None

    # Thread de Controle das Filas de Não Agendados

    def thread_controle_nao_agendados(self):
        while True:
            with self.cond_nao_agendados:
                while not self._plantonista_pode_atender():
                    self.cond_nao_agendados.wait()
                paciente = self.escalonador.escolher_proximo(self.fila_prioritarios, self.fila_comuns)
                self.plantonista_livre = False
                tipo = "prioritário" if paciente.prioritario else "comum"
                self.log(f"Plantonista chamou {paciente.nome} ({tipo}). "
                         f"Prioritários até o próximo comum: {self.escalonador.prioritarios_restantes}.")
            self._enviar_paciente(PLANTONISTA, self.fila_do_plantonista, paciente)

    def _plantonista_pode_atender(self):
        """Precisa ser chamado com mutex_nao_agendados travado."""
        if not self.plantonista_livre or turno(self.relogio.contador()) is None:
            return False
        return self.fila_prioritarios.tamanho() > 0 or self.fila_comuns.tamanho() > 0

    def _enviar_paciente(self, nome_do_profissional, fila_do_profissional, paciente):
        # chamado fora da região crítica
        with self.mutex_atendimentos:
            self.atendimentos[nome_do_profissional] = paciente.nome
        fila_do_profissional.put(paciente.nome)

    # Thread Receptora

    def thread_receptora(self):
        while True:
            aviso = self.avisos_dos_profissionais.get()  # ("PRONTO", profissional) ou ("TERMINEI", profissional, paciente)
            if aviso[0] == "PRONTO":
                self._marcar_como_livre(aviso[1])
            else:
                self._marcar_fim_do_atendimento(aviso[1], aviso[2])

    def _marcar_como_livre(self, profissional):
        # O PRONTO vira um flag protegido pelo mesmo mutex das filas. Se ainda não tem
        # paciente, o flag fica guardado até alguém chegar: o sinal não se perde.
        if profissional == "plantonista":
            with self.cond_nao_agendados:
                self.plantonista_livre = True
                self.log("Plantonista está livre para atender.")
                self.cond_nao_agendados.notify_all()
        else:
            with self.cond_agendados:
                self.medicos_livres[profissional] = True
                self.log(f"{MEDICOS[profissional]} está livre para atender.")
                self.cond_agendados.notify_all()

    def _marcar_fim_do_atendimento(self, profissional, paciente):
        nome = nome_do_profissional(profissional)
        with self.mutex_atendimentos:
            self.atendimentos.pop(nome, None)
        self.log(f"{nome} terminou o atendimento de {paciente}.")

    def copiar_estado(self):
        """Cópia do estado para a janela, pegando um lock de cada vez."""
        contador = self.relogio.contador()
        with self.cond_agendados:
            filas_agendados = [fila.copiar_itens() for fila in self.filas_agendados]
            medicos_livres = list(self.medicos_livres)
        with self.cond_nao_agendados:
            fila_prioritarios = self.fila_prioritarios.copiar_itens()
            fila_comuns = self.fila_comuns.copiar_itens()
            plantonista_livre = self.plantonista_livre
            vagas_do_plantao = dict(self.vagas_do_plantao)
            prioritarios_restantes = self.escalonador.prioritarios_restantes
            expediente = self.expediente
        with self.mutex_atendimentos:
            atendimentos = dict(self.atendimentos)
        return EstadoDoTerminal(contador, expediente, filas_agendados, fila_prioritarios, fila_comuns,
                                medicos_livres, plantonista_livre, vagas_do_plantao,
                                prioritarios_restantes, atendimentos)


# A janela e os front ends usam tkinter, por isso são importados só dentro das funções
# abaixo: assim os testes do Terminal rodam sem interface gráfica.

def main(fila_do_servidor, pipe_do_servidor, avisos_dos_profissionais, filas_dos_medicos,
         fila_do_plantonista, segundos_por_hora, n, posicao=None):
    """Processo Terminal do sistema completo (iniciado pelo main.py)."""
    from interface import ignorar_ctrl_c
    from terminal_janela import JanelaTerminal

    ignorar_ctrl_c()
    servidor = ServidorRemoto(fila_do_servidor, pipe_do_servidor)
    terminal = Terminal(servidor, avisos_dos_profissionais, filas_dos_medicos, fila_do_plantonista,
                        segundos_por_hora, n)
    janela = JanelaTerminal(terminal, posicao=posicao)
    terminal.iniciar_threads()
    janela.executar()


def main_sozinho(segundos_por_hora, n):
    """Só o Terminal, com o mock do servidor e threads no papel dos médicos e do plantonista."""
    from medico import atender_pacientes
    from terminal_janela import JanelaTerminal

    avisos = FilaSincronizada()
    filas_dos_medicos = [FilaSincronizada() for _ in MEDICOS]
    fila_do_plantonista = FilaSincronizada()
    terminal = Terminal(ServidorMock(), avisos, filas_dos_medicos, fila_do_plantonista, segundos_por_hora, n)
    janela = JanelaTerminal(terminal, sozinho=True)

    for indice_medico, nome in enumerate(MEDICOS):
        threading.Thread(target=atender_pacientes, name=f"Sim-{nome}", daemon=True,
                         args=(indice_medico, avisos, filas_dos_medicos[indice_medico], segundos_por_hora)).start()
    threading.Thread(target=atender_pacientes, name="Sim-Plantonista", daemon=True,
                     args=("plantonista", avisos, fila_do_plantonista, segundos_por_hora)).start()

    terminal.iniciar_threads()
    try:
        janela.executar()
    except KeyboardInterrupt:  # Ctrl+C no terminal fecha sem mostrar erro
        pass


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Só o Terminal da clínica, com o mock do servidor")
    parser.add_argument("--tique", type=float, default=config.SEGUNDOS_POR_HORA,
                        help="segundos reais por hora simulada (padrão: %(default)s)")
    parser.add_argument("--n", type=int, default=config.N_PRIORITARIOS,
                        help="N prioritários para cada comum (padrão: %(default)s)")
    argumentos = parser.parse_args()
    main_sozinho(argumentos.tique, argumentos.n)
