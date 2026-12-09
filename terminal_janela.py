"""
Janela do Terminal (tkinter).

A janela nunca bloqueia: o botão "Iniciar" só coloca a chegada na fila de chegadas,
e quem faz o trabalho é a thread Chegada. A tela é redesenhada a cada 250 ms a
partir de uma cópia do estado do Terminal.
"""

import random
import tkinter as tk
from tkinter import ttk
from tkinter.scrolledtext import ScrolledText

import config
from config import MEDICOS, PLANTONISTA, horario
from interface import CaixaDeLog, posicionar

NOMES_PARA_CHEGADAS_ALEATORIAS = ["Pedro", "Lúcia", "Marta", "Caio", "Renata", "Igor", "Bruna",
                                  "Diego", "Helena", "Murilo", "Clara", "Fábio", "Sílvia", "André"]


def situacao_da_clinica(contador):
    if contador in config.CONTADORES_DO_ALMOCO:
        return "Almoço: clínica fechada"
    if contador == config.CONTADOR_FIM_DO_DIA:
        return "18:00: fim do expediente (reinicia no próximo tique)"
    if contador == config.CONTADOR_SEM_CHEGADAS:
        return "Turno da tarde: sem novas chegadas (após 17:00)"
    if contador <= 3:
        return "Turno da manhã: clínica aberta"
    return "Turno da tarde: clínica aberta"


class JanelaTerminal:

    def __init__(self, terminal, sozinho=False, posicao=None):
        self.terminal = terminal
        self.chegadas_aleatorias_geradas = 0

        self.raiz = tk.Tk()
        titulo = "Terminal da Clínica"
        if sozinho:
            titulo += "  (sozinho: mock do servidor + médicos simulados)"
        self.raiz.title(titulo)
        posicionar(self.raiz, 1050, 700, posicao)

        self._montar_topo()
        meio = ttk.Frame(self.raiz)
        meio.pack(fill="both", expand=True, padx=8)
        self._montar_chegada(meio)
        direita = ttk.Frame(meio)
        direita.pack(side="left", fill="both", expand=True)
        self._montar_filas(direita)
        self._montar_atendimentos(direita)

        ttk.Label(self.raiz, text="Log das threads").pack(anchor="w", padx=8)
        self.caixa_de_log = CaixaDeLog(self.raiz, terminal.registro, altura=9)
        self.caixa_de_log.texto.pack(fill="both", expand=False, padx=8, pady=(0, 8))

    def executar(self):
        self.raiz.after(100, self._atualizar)
        self.raiz.mainloop()

    # montagem da tela

    def _montar_topo(self):
        topo = ttk.Frame(self.raiz, padding=8)
        topo.pack(fill="x")
        topo.columnconfigure(1, weight=1)

        self.texto_relogio = ttk.Label(topo, font=("TkDefaultFont", 18, "bold"))
        self.texto_relogio.grid(row=0, column=0, rowspan=3, sticky="w", padx=(0, 20))
        self.texto_situacao = ttk.Label(topo, font=("TkDefaultFont", 11, "bold"))
        self.texto_situacao.grid(row=0, column=1, sticky="w")
        self.texto_vagas = ttk.Label(topo)
        self.texto_vagas.grid(row=1, column=1, sticky="w")
        self.texto_escalonamento = ttk.Label(topo)
        self.texto_escalonamento.grid(row=2, column=1, sticky="w")

        botoes = ttk.Frame(topo)
        botoes.grid(row=0, column=2, rowspan=3, sticky="e")
        self.botao_pausar = ttk.Button(botoes, text="Pausar relógio", command=self._pausar_ou_continuar)
        self.botao_pausar.pack(fill="x")
        ttk.Button(botoes, text="Avançar 1 hora", command=self.terminal.pedido_para_avancar.set).pack(fill="x", pady=2)
        ttk.Label(botoes, text=f"1 hora = {self.terminal.segundos_por_hora:.1f} s").pack()

    def _montar_chegada(self, pai):
        quadro = ttk.LabelFrame(pai, text="Chegada de paciente", padding=8)
        quadro.pack(side="left", fill="y", padx=(0, 8))

        self.tipo_de_consulta = tk.StringVar(value="agendada")
        ttk.Radiobutton(quadro, text="Consulta agendada", value="agendada", variable=self.tipo_de_consulta,
                        command=self._tipo_de_consulta_mudou).pack(anchor="w")
        ttk.Radiobutton(quadro, text="Consulta não agendada", value="nao_agendada", variable=self.tipo_de_consulta,
                        command=self._tipo_de_consulta_mudou).pack(anchor="w")

        ttk.Label(quadro, text="Nome:").pack(anchor="w", pady=(8, 0))
        nomes_de_hoje = sorted(paciente for _, _, paciente in config.AGENDA_DE_HOJE)
        self.campo_nome = ttk.Combobox(quadro, values=nomes_de_hoje, width=24)
        self.campo_nome.pack(anchor="w")
        self.campo_nome.bind("<Return>", lambda evento: self._iniciar_chegada())

        self.prioritario = tk.BooleanVar(value=False)
        self.caixa_prioritario = ttk.Checkbutton(quadro, text="Paciente prioritário", variable=self.prioritario)
        self.caixa_prioritario.pack(anchor="w", pady=4)

        ttk.Button(quadro, text="Iniciar", command=self._iniciar_chegada).pack(fill="x", pady=(4, 0))
        ttk.Button(quadro, text="Gerar 5 chegadas aleatórias",
                   command=self._gerar_chegadas_aleatorias).pack(fill="x", pady=4)

        ttk.Label(quadro, text="Mensagens ao paciente:").pack(anchor="w", pady=(8, 0))
        self.caixa_mensagens = ScrolledText(quadro, width=36, height=12, wrap="word", state="disabled",
                                            font="TkDefaultFont")
        self.caixa_mensagens.pack(fill="both", expand=True)
        self._tipo_de_consulta_mudou()

    def _montar_filas(self, pai):
        quadro = ttk.LabelFrame(pai, text="Filas de espera", padding=8)
        quadro.pack(fill="both", expand=True)
        self.tabela_filas = ttk.Treeview(quadro, columns=("pacientes",), height=7)
        self.tabela_filas.heading("#0", text="Fila")
        self.tabela_filas.heading("pacientes", text="Pacientes (o primeiro é o próximo)")
        self.tabela_filas.column("#0", width=110, stretch=False)
        self.tabela_filas.column("pacientes", width=300)
        for indice_medico, medico in enumerate(MEDICOS):
            self.tabela_filas.insert("", "end", iid=f"medico{indice_medico}", text=medico, values=("",))
        self.tabela_filas.insert("", "end", iid="prioritarios", text="Prioritários", values=("",))
        self.tabela_filas.insert("", "end", iid="comuns", text="Comuns", values=("",))
        self.tabela_filas.pack(fill="both", expand=True)

    def _montar_atendimentos(self, pai):
        quadro = ttk.LabelFrame(pai, text="Atendimentos em andamento", padding=8)
        quadro.pack(fill="x", pady=(8, 0))
        self.tabela_atendimentos = ttk.Treeview(quadro, columns=("situacao",), height=6)
        self.tabela_atendimentos.heading("#0", text="Profissional")
        self.tabela_atendimentos.heading("situacao", text="Situação")
        self.tabela_atendimentos.column("#0", width=110, stretch=False)
        self.tabela_atendimentos.column("situacao", width=300)
        for nome in MEDICOS + [PLANTONISTA]:
            self.tabela_atendimentos.insert("", "end", iid=nome, text=nome, values=("",))
        self.tabela_atendimentos.pack(fill="both", expand=True)

    # botões (só colocam pedidos em filas, nunca esperam)

    def _tipo_de_consulta_mudou(self):
        # prioridade só existe para os não agendados
        if self.tipo_de_consulta.get() == "agendada":
            self.prioritario.set(False)
            self.caixa_prioritario.state(["disabled"])
        else:
            self.caixa_prioritario.state(["!disabled"])

    def _iniciar_chegada(self):
        nome = self.campo_nome.get().strip()
        if not nome:
            self._mostrar_mensagem("Informe o nome do paciente.")
            return
        agendado = self.tipo_de_consulta.get() == "agendada"
        self.terminal.registrar_chegada(nome, agendado, self.prioritario.get() and not agendado)
        self.campo_nome.set("")

    def _gerar_chegadas_aleatorias(self):
        nomes_de_hoje = [paciente for _, _, paciente in config.AGENDA_DE_HOJE]
        for _ in range(5):
            if random.random() < 0.5:
                self.terminal.registrar_chegada(random.choice(nomes_de_hoje), agendado=True)
            else:
                self.chegadas_aleatorias_geradas += 1
                nome = f"{random.choice(NOMES_PARA_CHEGADAS_ALEATORIAS)} {self.chegadas_aleatorias_geradas}"
                self.terminal.registrar_chegada(nome, agendado=False, prioritario=random.random() < 0.4)

    def _pausar_ou_continuar(self):
        if self.terminal.relogio_pausado.is_set():
            self.terminal.relogio_pausado.clear()
            self.botao_pausar.configure(text="Pausar relógio")
        else:
            self.terminal.relogio_pausado.set()
            self.botao_pausar.configure(text="Continuar relógio")

    # atualização periódica

    def _atualizar(self):
        estado = self.terminal.copiar_estado()
        self._atualizar_topo(estado)
        self._atualizar_filas(estado)
        self._atualizar_atendimentos(estado)
        for mensagem in self.terminal.respostas_aos_pacientes.esvaziar():
            self._mostrar_mensagem(mensagem)
        self.caixa_de_log.atualizar()
        self.raiz.after(250, self._atualizar)

    def _atualizar_topo(self, estado):
        self.texto_relogio.configure(text=f"Contador: {estado.contador}   {horario(estado.contador)}")

        situacao = situacao_da_clinica(estado.contador)
        if self.terminal.relogio_pausado.is_set():
            situacao += "   [RELÓGIO PAUSADO]"
        self.texto_situacao.configure(text=f"{situacao}   (expediente nº {estado.expediente})")

        vagas, total = estado.vagas_do_plantao, config.VAGAS_DO_PLANTAO_POR_TURNO
        self.texto_vagas.configure(text=f"Vagas do plantonista: manhã {vagas['manha']}/{total}, "
                                        f"tarde {vagas['tarde']}/{total}")
        self.texto_escalonamento.configure(text=f"Escalonamento {self.terminal.n}:1, prioritários até o "
                                                f"próximo comum: {estado.prioritarios_restantes}")

    def _atualizar_filas(self, estado):
        for indice_medico, fila in enumerate(estado.filas_agendados):
            texto = ",  ".join(f"{p.nome} ({horario(p.contador_consulta)})" for p in fila)
            self.tabela_filas.item(f"medico{indice_medico}", values=(texto,))
        self.tabela_filas.item("prioritarios", values=(",  ".join(p.nome for p in estado.fila_prioritarios),))
        self.tabela_filas.item("comuns", values=(",  ".join(p.nome for p in estado.fila_comuns),))

    def _atualizar_atendimentos(self, estado):
        livres = estado.medicos_livres + [estado.plantonista_livre]
        for nome, livre in zip(MEDICOS + [PLANTONISTA], livres):
            if nome in estado.atendimentos:
                situacao = "Atendendo " + estado.atendimentos[nome]
            elif livre:
                situacao = "Livre (aguardando paciente)"
            else:
                situacao = "-"
            self.tabela_atendimentos.item(nome, values=(situacao,))

    def _mostrar_mensagem(self, texto):
        self.caixa_mensagens.configure(state="normal")
        self.caixa_mensagens.insert("end", texto + "\n")
        self.caixa_mensagens.see("end")
        self.caixa_mensagens.configure(state="disabled")
