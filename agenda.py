"""
Agenda dos médicos, guardada pelo Servidor numa multilista.

Lista principal: uma AgendaDoMedico por médico (nome, mutex e a sub-lista).
Sub-lista: todos os horários dos próximos 3 meses, em ordem de dia e hora.

Cada médico tem o seu mutex, então duas threads podem agendar ao mesmo tempo em
médicos diferentes. Ordem de travamento: mutex_do_arquivo e depois o mutex de um
médico de cada vez.
"""

import os
import threading
from datetime import timedelta

import config


class Horario:

    def __init__(self, dia, contador):
        self.dia = dia
        self.contador = contador
        self.paciente = None
        self.reservado = False  # proposto a uma secretária que ainda não respondeu

    def esta_livre(self):
        return self.paciente is None and not self.reservado


class AgendaDoMedico:

    def __init__(self, nome, primeiro_dia, dias):
        self.nome = nome
        self.mutex = threading.Lock()
        self.horarios = [Horario(primeiro_dia + timedelta(days=d), contador)
                         for d in range(dias) for contador in config.CONTADORES_DE_CONSULTA]


class Agenda:

    def __init__(self, nomes_dos_medicos=config.MEDICOS, primeiro_dia=config.HOJE, dias=config.DIAS_NA_AGENDA):
        self.primeiro_dia = primeiro_dia
        # a lista de médicos não muda depois de criada, então percorrer ela não precisa de lock
        self.medicos = [AgendaDoMedico(nome, primeiro_dia, dias) for nome in nomes_dos_medicos]
        self.mutex_do_arquivo = threading.Lock()  # protege o arquivo e o flag alterada
        self.alterada = False

    def agenda_do_medico(self, nome_medico):
        for agenda_do_medico in self.medicos:
            if agenda_do_medico.nome == nome_medico:
                return agenda_do_medico
        return None

    def reservar_primeiro_livre(self, nome_medico, dia):
        """
        Reserva o primeiro horário livre depois de 'dia'. A reserva é feita com o mutex
        do médico, mas a espera pela secretária acontece fora dele: enquanto ela decide,
        as outras threads só pulam esse horário.
        """
        agenda_do_medico = self.agenda_do_medico(nome_medico)
        if agenda_do_medico is None:
            return None
        with agenda_do_medico.mutex:
            for horario in agenda_do_medico.horarios:
                if horario.dia > dia and horario.esta_livre():
                    horario.reservado = True
                    return horario
        return None

    def confirmar_reserva(self, nome_medico, horario, paciente):
        with self.agenda_do_medico(nome_medico).mutex:
            horario.paciente = paciente
            horario.reservado = False
        with self.mutex_do_arquivo:
            self.alterada = True

    def cancelar_reserva(self, nome_medico, horario):
        with self.agenda_do_medico(nome_medico).mutex:
            horario.reservado = False

    def buscar_consulta(self, paciente, dia):
        """Procura em todos os médicos a consulta do paciente no dia. Devolve (médico, contador) ou None."""
        procurado = paciente.strip().lower()
        for agenda_do_medico in self.medicos:
            with agenda_do_medico.mutex:  # um médico de cada vez, nunca dois locks juntos
                for horario in agenda_do_medico.horarios:
                    if horario.dia == dia and horario.paciente and horario.paciente.lower() == procurado:
                        return agenda_do_medico.nome, horario.contador
        return None

    def consultas_marcadas(self, nome_medico, a_partir_de, limite=200):
        """Cópia das consultas marcadas de um médico, para a janela do servidor."""
        consultas = []
        agenda_do_medico = self.agenda_do_medico(nome_medico)
        with agenda_do_medico.mutex:
            for horario in agenda_do_medico.horarios:
                if horario.dia >= a_partir_de and horario.paciente:
                    consultas.append((horario.dia, horario.contador, horario.paciente))
                    if len(consultas) >= limite:
                        break
        return consultas

    def carregar_arquivo(self, caminho):
        """Lê o arquivo (médico;dd/mm/aaaa;contador;paciente). Roda antes de existir outra thread.
        Devolve quantas linhas foram ignoradas por estarem fora da agenda ou mal escritas."""
        ignoradas = 0
        with open(caminho, encoding="utf-8") as arquivo:
            for linha in arquivo:
                linha = linha.strip()
                if not linha or linha.startswith("#"):
                    continue
                try:
                    nome_medico, data, contador, paciente = linha.split(";")
                    agenda_do_medico = self.agenda_do_medico(nome_medico)
                    posicao = self._posicao_do_horario(config.texto_para_data(data), int(contador))
                    if agenda_do_medico is None or not 0 <= posicao < len(agenda_do_medico.horarios):
                        raise ValueError("fora da agenda")
                    agenda_do_medico.horarios[posicao].paciente = paciente
                except ValueError:
                    ignoradas += 1
        return ignoradas

    def salvar_arquivo(self, caminho, forcar=False):
        """Grava a agenda se ela mudou. Escreve num .tmp e depois troca, para o arquivo nunca ficar pela metade."""
        with self.mutex_do_arquivo:
            if not self.alterada and not forcar:
                return False
            self.alterada = False
            linhas = ["# medico;data;contador;paciente"]
            for agenda_do_medico in self.medicos:
                with agenda_do_medico.mutex:
                    for horario in agenda_do_medico.horarios:
                        if horario.paciente:
                            data = config.data_para_texto(horario.dia)
                            linhas.append(f"{agenda_do_medico.nome};{data};{horario.contador};{horario.paciente}")
            temporario = caminho + ".tmp"
            with open(temporario, "w", encoding="utf-8") as arquivo:
                arquivo.write("\n".join(linhas) + "\n")
            os.replace(temporario, caminho)
            return True

    def _posicao_do_horario(self, dia, contador):
        """Posição do horário na sub-lista (8 horários por dia)."""
        por_dia = len(config.CONTADORES_DE_CONSULTA)
        return (dia - self.primeiro_dia).days * por_dia + config.CONTADORES_DE_CONSULTA.index(contador)
