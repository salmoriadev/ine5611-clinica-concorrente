"""
Partes de interface usadas por todas as janelas.

Só a thread do tkinter mexe nos widgets. As outras threads só produzem dados (log,
estado), e a janela busca esses dados de tempos em tempos com after().
"""

import signal
from tkinter.scrolledtext import ScrolledText


def ignorar_ctrl_c():
    """Nos processos filhos quem trata o Ctrl+C é o main.py, que encerra todos."""
    signal.signal(signal.SIGINT, signal.SIG_IGN)


def posicionar(janela, largura, altura, posicao=None):
    """
    posicao = (x, y), cada um entre 0 e 1, como fração do espaço livre da tela:
    (0, 0) é o canto de cima à esquerda e (1, 1) o de baixo à direita. Assim a janela
    fica inteira na tela, qualquer que seja o tamanho do monitor.
    """
    if posicao is None:
        janela.geometry(f"{largura}x{altura}")
        return
    x = int(posicao[0] * max(0, janela.winfo_screenwidth() - largura))
    y = int(posicao[1] * max(0, janela.winfo_screenheight() - altura))
    janela.geometry(f"{largura}x{altura}+{x}+{y}")


class CaixaDeLog:
    """Caixa de texto que mostra as linhas novas do log."""

    MAXIMO_DE_LINHAS = 500

    def __init__(self, pai, registro, altura=10):
        self.registro = registro
        self.texto = ScrolledText(pai, height=altura, state="disabled", wrap="word", font="TkFixedFont")

    def atualizar(self):
        linhas = self.registro.linhas_para_janela.esvaziar()
        if not linhas:
            return
        self.texto.configure(state="normal")
        self.texto.insert("end", "\n".join(linhas) + "\n")
        total = int(self.texto.index("end-1c").split(".")[0])
        if total > self.MAXIMO_DE_LINHAS:
            self.texto.delete("1.0", f"{total - self.MAXIMO_DE_LINHAS}.0")
        self.texto.see("end")
        self.texto.configure(state="disabled")
