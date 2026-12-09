"""
Gera o arquivo inicial da agenda (dados/agenda.txt).

Hoje: as consultas de config.AGENDA_DE_HOJE, as mesmas que o mock usa.
Próximos dias: mais ou menos metade dos horários ocupados, com nomes sorteados.

Uso: python3 gerar_agenda.py   (apaga os agendamentos feitos pelas secretárias)
"""

import os
import random
from datetime import timedelta

import config

NOMES = ["Ana", "Bruno", "Carlos", "Débora", "Elisa", "Fernanda", "Gustavo", "Hugo", "Ingrid",
         "Júlia", "Kátia", "Leonardo", "Mariana", "Nicolas", "Olívia", "Patrícia", "Ricardo",
         "Samuel", "Teresa", "Ulisses", "Vanessa", "William"]
SOBRENOMES = ["Silva", "Souza", "Oliveira", "Pereira", "Lima", "Costa", "Ribeiro", "Martins",
              "Almeida", "Rocha", "Carvalho", "Gomes"]


def gerar(caminho=config.ARQUIVO_DA_AGENDA, semente=2026, ocupacao=0.5):
    sorteio = random.Random(semente)  # semente fixa: sempre gera a mesma agenda
    consultas_de_hoje = {(indice_medico, contador): paciente
                         for indice_medico, contador, paciente in config.AGENDA_DE_HOJE}
    linhas = ["# medico;data;contador;paciente"]

    for indice_medico, medico in enumerate(config.MEDICOS):
        for d in range(config.DIAS_NA_AGENDA):
            dia = config.HOJE + timedelta(days=d)
            for contador in config.CONTADORES_DE_CONSULTA:
                if d == 0:
                    paciente = consultas_de_hoje.get((indice_medico, contador))
                elif sorteio.random() < ocupacao:
                    paciente = f"{sorteio.choice(NOMES)} {sorteio.choice(SOBRENOMES)}"
                else:
                    paciente = None
                if paciente:
                    linhas.append(f"{medico};{config.data_para_texto(dia)};{contador};{paciente}")

    os.makedirs(os.path.dirname(caminho), exist_ok=True)
    with open(caminho, "w", encoding="utf-8") as arquivo:
        arquivo.write("\n".join(linhas) + "\n")
    return len(linhas) - 1


if __name__ == "__main__":
    total = gerar()
    print(f"Agenda gerada em {config.ARQUIVO_DA_AGENDA} com {total} consultas.")
