# Sistema de Agendamento e Atendimento em Clínica

> **English summary:** a multi-process clinic scheduling and check-in simulation built in Python for
> UFSC's Operating Systems course (INE5611). Five programs (server, receptionists, check-in terminal,
> doctors' and on-call physician's front ends) run as 11 processes with Tkinter windows and talk over
> `multiprocessing` queues and pipes. Inside each program, threads coordinate with mutexes, semaphores
> and condition variables: a hand-built producer–consumer queue, proportional N:1 priority scheduling,
> a mutex per doctor's schedule for concurrent bookings, and atomic file persistence. No dependencies
> beyond Python 3.8+ with tkinter; run `python3 main.py`, test with
> `python3 -m unittest discover -s testes -v` (33 tests).

Trabalho de INE5611 (Sistemas Operacionais), 2026/2.

Grupo:

- Arthur De Farias Salmoria
- Isaque Sebold de Almeida
- Luan Schifini Clemente
- Luigi Ferri Maines

São 5 programas, cada um no seu processo e com a sua janela: Servidor, Secretária, Terminal,
Front End dos Médicos e Front End do Plantonista. Eles conversam por `multiprocessing.Queue` e
`multiprocessing.Pipe`. Dentro de cada programa, as threads usam mutex, semáforos e variáveis
de condição, e as filas internas são a nossa `FilaSincronizada` (`sincronizacao.py`).

## 1. Antes de rodar

Precisa só do Python 3.8 ou mais novo, com tkinter. Não tem nada para instalar com `pip`.

Para conferir a versão do Python:

```bash
python3 --version
```

Para conferir se o tkinter está instalado (deve abrir uma janelinha de teste):

```bash
python3 -m tkinter
```

Se o tkinter faltar no Linux, instale pelo gerenciador de pacotes: `sudo apt install python3-tk`
(Ubuntu e Debian), `sudo dnf install python3-tkinter` (Fedora) ou `sudo pacman -S tk` (Arch). No
Windows ele já vem com o instalador do python.org.

**No Windows**, troque `python3` por `python` (ou `py`) em todos os comandos deste README.

Todos os comandos rodam de dentro da pasta do trabalho. Abra um terminal nela, por exemplo:

```bash
cd trabalho-ine5611
```

No Windows, também dá para abrir a pasta no Explorador de Arquivos, digitar `cmd` na barra de
endereço e apertar Enter.

## 2. Como executar

### Sistema completo

```bash
python3 main.py
```

Abrem 11 janelas: o Terminal, o Servidor, 3 Secretárias, 5 Front Ends de médico e o Front End
do plantonista. O terminal onde você rodou o comando mostra a lista dos processos.

Para fechar tudo, volte para esse terminal e aperte **Ctrl+C**. O servidor grava a agenda e
todas as janelas fecham. Fechar uma janela pelo X encerra só aquele programa, e os outros
ficam esperando por ele, então use sempre o Ctrl+C.

Opções:

| Opção | Padrão | O que faz |
|---|---|---|
| `--tique S` | 5 | quantos segundos reais vale 1 hora da clínica |
| `--n N` | 3 | quantos prioritários são chamados para cada comum |
| `--secretarias K` | 3 | quantas secretárias abrir (no mínimo 3) |

Por exemplo, para o tempo passar mais rápido e a proporção ser 2 para 1:

```bash
python3 main.py --tique 2 --n 2
```

Os outros parâmetros (médicos, data do dia, vagas por turno) ficam em `config.py`.

### Só o Terminal

```bash
python3 terminal.py
```

Abre só a janela do Terminal. No lugar do servidor entra um mock com as consultas de hoje, e os
médicos e o plantonista são simulados por threads. Serve para testar o Terminal sem as outras
janelas. Aceita as mesmas opções `--tique` e `--n`. Para fechar, feche a janela ou aperte
Ctrl+C no terminal.

### Testes automáticos

```bash
python3 -m unittest discover -s testes -v
```

São 33 testes e levam uns 2 segundos. No fim tem que aparecer `OK`.

### Voltar a agenda ao estado inicial

```bash
python3 gerar_agenda.py
```

Apaga os horários que as secretárias marcaram e gera de novo a agenda de `dados/agenda.txt`.

### Logs

Cada programa grava o que acontece em `logs/` (`terminal.log`, `servidor.log`,
`secretaria1.log`, `medico1.log`...). Os arquivos são recriados a cada execução.

## 3. Como usar

### Terminal

![Janela do Terminal](docs/imagens/terminal.png)

- **Topo:** o Contador de Tempo e o horário, a situação da clínica (manhã, almoço, tarde, fim do
  dia), as vagas do plantonista em cada turno e quantos prioritários ainda passam antes do
  próximo comum.
- **Pausar relógio / Continuar relógio:** congela e solta o tempo.
- **Avançar 1 hora:** passa uma hora na hora, mesmo com o relógio pausado.
- **Chegada de paciente (à esquerda):**
  1. Escolha "Consulta agendada" ou "Consulta não agendada".
  2. Digite o nome. A lista sugere quem tem consulta hoje (tabela abaixo).
  3. Se for não agendada, marque "Paciente prioritário" quando for o caso.
  4. Clique em **Iniciar** (ou aperte Enter). A resposta aparece em "Mensagens ao paciente".
- **Gerar 5 chegadas aleatórias:** faz 5 pacientes chegarem de uma vez, misturando agendados,
  comuns e prioritários.
- **Filas de espera:** a fila de cada médico, em ordem de horário, e as filas de prioritários e
  comuns. O primeiro de cada fila é o próximo.
- **Atendimentos em andamento:** quem cada médico e o plantonista estão atendendo.
- **Log das threads:** cada decisão, com a hora da clínica e o nome da thread que tomou.

Dica: o relógio começa às 08:00 e anda sozinho. Pause logo no começo, senão quem tem consulta de
manhã chega atrasado e é recusado.

### Secretária

![Janela da Secretária](docs/imagens/secretaria.png)

1. Digite o nome do paciente e escolha o médico.
2. Clique em **Solicitar horário**.
3. O servidor propõe o primeiro horário livre a partir de amanhã (04/11/2026) e segura esse
   horário enquanto você decide.
4. Clique em **Confirmar** para marcar ou em **Recusar** para liberar o horário.

**Gerar 5 pedidos automáticos** manda 5 pedidos que se confirmam sozinhos. Clicando nele nas 3
secretárias quase ao mesmo tempo, dá para ver o servidor atendendo vários pedidos juntos.

### Servidor

![Janela do Servidor](docs/imagens/servidor.png)

Mostra quantos pedidos já atendeu, quantas threads atendentes estão ativas agora e a hora da
última gravação do arquivo. Em "Agenda de:" escolha um médico para ver as consultas dele. O
servidor grava a agenda sozinho a cada 5 segundos quando algo muda; "Gravar agora" força a
gravação.

### Front Ends dos médicos e do plantonista

![Janela de um Front End](docs/imagens/medico.png)

Não precisam de clique: avisam o Terminal que estão livres, recebem o próximo paciente, atendem
por menos de 1 hora simulada e avisam que terminaram. A janela mostra se o profissional está
livre ou atendendo, e a lista de quem ele já atendeu.

### Pacientes com consulta hoje (03/11/2026)

| Médico | 08:00 | 09:00 | 10:00 | 11:00 | 14:00 | 15:00 | 16:00 | 17:00 |
|---|---|---|---|---|---|---|---|---|
| Dra. Ana | Alice | Bernardo | | Camila | | Daniel | | Eduarda |
| Dr. Bruno | Felipe | | Gabriela | | Heitor | | Isabela | |
| Dra. Carla | | João | Larissa | | | Marcos | | Natália |
| Dr. Davi | Otávio | | | Paula | Rafael | | Sofia | |
| Dra. Elisa | | Tiago | Valentina | | Vinícius | | | Yasmin |

Qualquer outro nome como consulta agendada recebe a resposta de que não tem consulta hoje. Os
horários que as secretárias marcam são a partir de amanhã, então não aparecem no Terminal: o
sistema simula um dia só, como diz o enunciado.

### Regras da clínica

- 08:00 às 12:00 e 14:00 às 18:00. No almoço ninguém entra e ninguém é chamado.
- A partir das 17:00 ninguém novo entra, mas quem já está nas filas é atendido.
- Não há tolerância de atraso, e cada agendado entra uma vez só por dia.
- O plantonista atende 4 pacientes sem agendamento por turno.
- A cada N prioritários vai 1 comum. Se só há comuns, eles vão um atrás do outro; se só há
  prioritários, eles vão sem pausa.
- Às 18:00 quem sobrou é dispensado e o dia seguinte já fica preparado. No tique seguinte o
  contador volta para 08:00.

## 4. Roteiro para a demonstração

Os cenários são os da Seção 8.8.6. Os passos de 1 a 8 funcionam com `main.py` ou com
`terminal.py`. Use "Pausar relógio" e "Avançar 1 hora" para chegar rápido em cada situação.

1. Às 08:00, faça chegar a Camila (agendada). Ela entra na fila da Dra. Ana, que tem consulta
   com ela às 11:00, e é chamada assim que a médica fica livre.
2. Avance para 09:00 e faça chegar a Alice, que tinha consulta às 08:00. Ela é recusada, porque
   não há tolerância de atraso.
3. Faça chegar "Fulano" como agendado. A resposta é que ele não tem consulta hoje.
4. Pause o relógio e faça 5 chegadas não agendadas no mesmo turno. A 5ª ouve que não há mais
   atendimentos de plantão no turno, e as vagas no topo ficam em 0/4.
5. Com o plantonista ocupado, faça chegar 2 comuns e depois 2 prioritários. Os prioritários são
   chamados antes, seguindo a regra N:1.
6. Avance até 12:00. As chegadas são recusadas, ninguém é chamado e os médicos ficam "Livre
   (aguardando paciente)" sem perder o aviso. Às 14:00 os atendimentos voltam e a tarde tem 4
   vagas novas.
7. Faça chegar a Eduarda antes das 17:00 e avance para 17:00. Ninguém novo entra, mas a Eduarda
   (consulta às 17:00) é atendida.
8. Às 18:00 quem ainda está nas filas é dispensado (aparece no log), e as vagas, o
   escalonamento e o número do expediente já mudam para o dia seguinte. No tique seguinte o
   contador volta a 0.
9. Com o `main.py`, clique em "Gerar 5 pedidos automáticos" nas três secretárias quase ao mesmo
   tempo. O log do servidor mostra várias threads atendentes e nenhum horário repetido, e a
   agenda é gravada em `dados/agenda.txt` em até 5 segundos.
10. Peça um horário numa secretária e clique em Recusar. O horário é liberado, e o próximo
    pedido para o mesmo médico recebe esse mesmo horário.

## 5. Problemas comuns

- **`No module named tkinter` ou `No module named _tkinter`:** falta instalar o tkinter (ver a
  seção 1).
- **`python3` não é reconhecido (Windows):** use `python` ou `py`.
- **As janelas ficam umas por cima das outras:** é só arrastar. Em gerenciadores de janela lado a
  lado (como i3 ou Hyprland), quem decide o tamanho e o lugar das janelas é o gerenciador.
- **Todo agendado da manhã é recusado:** o relógio já passou do horário deles. Pause o relógio
  logo no começo ou feche e rode de novo.
- **O horário marcado pela secretária não aparece no Terminal:** é o esperado, porque ela marca a
  partir de amanhã e o Terminal só trabalha com o dia de hoje.
- **Quer recomeçar do zero:** feche com Ctrl+C, rode `python3 gerar_agenda.py` e abra de novo.

## 6. Arquivos

```
main.py              cria os canais e inicia os 11 processos
terminal.py          programa Terminal: threads, filas e regras
terminal_janela.py   janela do Terminal
servidor.py          programa Servidor: threads, persistência e janela
agenda.py            multilista da agenda, com um mutex por médico
secretaria.py        programa Secretária
medico.py            Front End dos médicos (e o laço de atendimento)
plantonista.py       Front End do plantonista
servidor_mock.py     mock do servidor, para rodar o Terminal sozinho e nos testes
sincronizacao.py     FilaSincronizada, a nossa fila com mutex e semáforo
relogio.py           Contador de Tempo
escalonador.py       política de prioridade N:1
registro.py          log em arquivo e na janela
interface.py         partes de interface usadas por todas as janelas
config.py            parâmetros e horários
gerar_agenda.py      gera dados/agenda.txt com 3 meses de agenda
dados/agenda.txt     a agenda (médico;data;contador;paciente)
testes/              testes automáticos
docs/                imagens das janelas
```
