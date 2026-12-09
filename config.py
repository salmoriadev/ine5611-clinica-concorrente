"""Parâmetros do sistema e regras fixas da clínica."""

import os
from datetime import date, datetime

PASTA_DO_PROJETO = os.path.dirname(os.path.abspath(__file__))
PASTA_DE_LOGS = os.path.join(PASTA_DO_PROJETO, "logs")
ARQUIVO_DA_AGENDA = os.path.join(PASTA_DO_PROJETO, "dados", "agenda.txt")

SEGUNDOS_POR_HORA = 5.0        # tempo real de cada tique do Contador de Tempo (--tique)
N_PRIORITARIOS = 3             # N prioritários para cada comum (--n)
VAGAS_DO_PLANTAO_POR_TURNO = 4
NUMERO_DE_SECRETARIAS = 3      # o enunciado pede no mínimo 3 (--secretarias)
SEGUNDOS_ENTRE_GRAVACOES = 5   # de quanto em quanto tempo o servidor grava a agenda

MEDICOS = ["Dra. Ana", "Dr. Bruno", "Dra. Carla", "Dr. Davi", "Dra. Elisa"]
PLANTONISTA = "Plantonista"

HOJE = date(2026, 11, 3)   # o dia simulado; o servidor agenda a partir do dia seguinte
DIAS_NA_AGENDA = 90        # a agenda cobre 3 meses

# Contador de Tempo -> horário da clínica
HORARIOS = {
    0: "08:00", 1: "09:00", 2: "10:00", 3: "11:00",
    4: "12:00", 5: "13:00",
    6: "14:00", 7: "15:00", 8: "16:00", 9: "17:00",
    10: "18:00",
}
CONTADORES_DE_CONSULTA = [0, 1, 2, 3, 6, 7, 8, 9]  # horários que podem ser agendados
CONTADORES_DO_ALMOCO = (4, 5)
CONTADOR_SEM_CHEGADAS = 9   # a partir das 17:00 ninguém novo entra
CONTADOR_FIM_DO_DIA = 10    # 18:00; no tique seguinte o contador volta a 0

# consultas de hoje: usadas pelo mock e gravadas no arquivo pelo gerar_agenda.py
# formato: (índice do médico, contador da consulta, paciente)
AGENDA_DE_HOJE = [
    (0, 0, "Alice"), (0, 1, "Bernardo"), (0, 3, "Camila"), (0, 7, "Daniel"), (0, 9, "Eduarda"),
    (1, 0, "Felipe"), (1, 2, "Gabriela"), (1, 6, "Heitor"), (1, 8, "Isabela"),
    (2, 1, "João"), (2, 2, "Larissa"), (2, 7, "Marcos"), (2, 9, "Natália"),
    (3, 0, "Otávio"), (3, 3, "Paula"), (3, 6, "Rafael"), (3, 8, "Sofia"),
    (4, 1, "Tiago"), (4, 2, "Valentina"), (4, 6, "Vinícius"), (4, 9, "Yasmin"),
]


def horario(contador):
    return HORARIOS.get(contador, "??:??")


def turno(contador):
    """'manha', 'tarde' ou None (almoço e fim do dia)."""
    if 0 <= contador <= 3:
        return "manha"
    if 6 <= contador <= 9:
        return "tarde"
    return None


def data_para_texto(dia):
    return dia.strftime("%d/%m/%Y")


def texto_para_data(texto):
    return datetime.strptime(texto, "%d/%m/%Y").date()
