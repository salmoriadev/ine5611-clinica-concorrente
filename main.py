"""
Sobe o sistema completo: cada programa no seu processo e com a sua janela.

1 Servidor, N Secretárias (no mínimo 3), 1 Terminal, 5 Front Ends de médico e 1 do plantonista.
Os canais são criados aqui porque a Queue e o Pipe do multiprocessing precisam ser
passados aos processos quando eles são criados.

Uso: python3 main.py [--tique 5] [--n 3] [--secretarias 3]
Ctrl+C neste terminal encerra tudo; o servidor grava a agenda antes de sair.
"""

import argparse
import multiprocessing as mp

import config
import medico
import plantonista
import secretaria
import servidor
import terminal

# Posição de cada janela como fração do espaço livre da tela (ver interface.posicionar):
# (0, 0) é o canto de cima à esquerda e (1, 1) o de baixo à direita.
POSICAO_DO_TERMINAL = (0, 0)
POSICAO_DO_SERVIDOR = (1, 0)


def posicao_da_secretaria(numero):
    deslocamento = 0.04 * (numero - 1)
    return max(0, 1 - deslocamento), min(1, 0.8 + deslocamento)


def posicao_do_front_end(ordem):
    """ordem de 0 a 5: os 5 médicos lado a lado na parte de baixo, e o plantonista por último."""
    return ordem / len(config.MEDICOS), 1


class Canais:
    """Todas as filas e pipes entre os processos."""

    def __init__(self, numero_de_secretarias):
        self.fila_do_servidor = mp.Queue()            # pedidos das secretárias e do Terminal
        self.avisos_dos_profissionais = mp.Queue()    # PRONTO / TERMINEI para o Terminal
        self.filas_dos_medicos = [mp.Queue() for _ in config.MEDICOS]  # o Terminal manda o próximo paciente
        self.fila_do_plantonista = mp.Queue()
        self.pipes_lado_servidor = {}                 # cliente -> ponta do pipe que fica com o servidor
        self.pipes_lado_cliente = {}                  # cliente -> ponta do pipe que fica com o cliente
        clientes = ["terminal"] + [f"secretaria{numero}" for numero in range(1, numero_de_secretarias + 1)]
        for cliente in clientes:
            self.pipes_lado_servidor[cliente], self.pipes_lado_cliente[cliente] = mp.Pipe()


def ler_argumentos():
    parser = argparse.ArgumentParser(description="Sistema de agendamento e atendimento da clínica")
    parser.add_argument("--tique", type=float, default=config.SEGUNDOS_POR_HORA,
                        help="segundos reais por hora simulada (padrão: %(default)s)")
    parser.add_argument("--n", type=int, default=config.N_PRIORITARIOS,
                        help="N prioritários para cada comum (padrão: %(default)s)")
    parser.add_argument("--secretarias", type=int, default=config.NUMERO_DE_SECRETARIAS,
                        help="número de secretárias, no mínimo 3 (padrão: %(default)s)")
    argumentos = parser.parse_args()
    argumentos.secretarias = max(3, argumentos.secretarias)
    return argumentos


def criar_processos(argumentos, canais):
    # o servidor é o primeiro da lista: no Ctrl+C ele é o que precisa terminar direito
    processos = [
        mp.Process(target=servidor.main, name="Servidor",
                   args=(canais.fila_do_servidor, canais.pipes_lado_servidor),
                   kwargs={"posicao": POSICAO_DO_SERVIDOR}),
        mp.Process(target=terminal.main, name="Terminal",
                   args=(canais.fila_do_servidor, canais.pipes_lado_cliente["terminal"],
                         canais.avisos_dos_profissionais, canais.filas_dos_medicos, canais.fila_do_plantonista,
                         argumentos.tique, argumentos.n),
                   kwargs={"posicao": POSICAO_DO_TERMINAL}),
    ]
    for numero in range(1, argumentos.secretarias + 1):
        processos.append(mp.Process(
            target=secretaria.main, name=f"Secretaria{numero}",
            args=(numero, canais.fila_do_servidor, canais.pipes_lado_cliente[f"secretaria{numero}"]),
            kwargs={"posicao": posicao_da_secretaria(numero)}))
    for indice_medico in range(len(config.MEDICOS)):
        processos.append(mp.Process(
            target=medico.main, name=f"Medico{indice_medico + 1}",
            args=(indice_medico, canais.avisos_dos_profissionais, canais.filas_dos_medicos[indice_medico],
                  argumentos.tique),
            kwargs={"posicao": posicao_do_front_end(indice_medico)}))
    processos.append(mp.Process(
        target=plantonista.main, name="Plantonista",
        args=(canais.avisos_dos_profissionais, canais.fila_do_plantonista, argumentos.tique),
        kwargs={"posicao": posicao_do_front_end(len(config.MEDICOS))}))
    return processos


def encerrar(processos, fila_do_servidor):
    print("\nEncerrando: pedindo ao servidor para gravar a agenda...")
    fila_do_servidor.put(("ENCERRAR",))
    processos[0].join(timeout=5)
    for processo in processos:
        if processo.is_alive():
            processo.terminate()
    print("Sistema encerrado.")


def main():
    argumentos = ler_argumentos()
    # O main guarda os canais até o fim. Depois do start() o Process solta a referência
    # a eles, e uma Queue apagada aqui deixaria de existir para os filhos que ainda estão
    # iniciando (eles morreriam com FileNotFoundError).
    canais = Canais(argumentos.secretarias)
    processos = criar_processos(argumentos, canais)

    for processo in processos:
        processo.start()
    print(f"{len(processos)} processos iniciados (1 hora = {argumentos.tique:.1f} s). Ctrl+C aqui encerra tudo.")
    for processo in processos:
        print(f"  {processo.name:<12} pid {processo.pid}")

    try:
        # join com timeout curto em vez de join() direto: assim o Ctrl+C é atendido logo
        # (no Windows um join() sem timeout não acorda com o Ctrl+C)
        while any(processo.is_alive() for processo in processos):
            for processo in processos:
                processo.join(0.5)
    except KeyboardInterrupt:
        encerrar(processos, canais.fila_do_servidor)


if __name__ == "__main__":
    main()
