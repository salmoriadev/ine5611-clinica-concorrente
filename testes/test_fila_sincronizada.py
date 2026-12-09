"""Testes da FilaSincronizada (mutex + semáforo)."""

import threading
import time
import unittest

import auxiliar  # ajusta o sys.path para achar os módulos
from sincronizacao import FilaSincronizada


class TesteFilaSincronizada(unittest.TestCase):

    def test_fifo(self):
        fila = FilaSincronizada()
        for i in range(5):
            fila.put(i)
        self.assertEqual([fila.get() for _ in range(5)], [0, 1, 2, 3, 4])

    def test_ordenada_com_empate_em_ordem_de_chegada(self):
        fila = FilaSincronizada(ordenar_por=lambda item: item[0])
        for item in [(7, "a"), (2, "b"), (9, "c"), (2, "d"), (0, "e")]:
            fila.put(item)
        self.assertEqual(fila.copiar_itens(), [(0, "e"), (2, "b"), (2, "d"), (7, "a"), (9, "c")])

    def test_get_bloqueia_ate_ter_item(self):
        fila = FilaSincronizada()
        recebido = []
        consumidor = threading.Thread(target=lambda: recebido.append(fila.get()))
        consumidor.start()
        time.sleep(0.2)
        self.assertEqual(recebido, [])  # ainda dormindo no semáforo
        fila.put("x")
        consumidor.join(1)
        self.assertEqual(recebido, ["x"])

    def test_get_sem_esperar_e_esvaziar(self):
        fila = FilaSincronizada()
        self.assertIsNone(fila.get_sem_esperar())
        for i in range(3):
            fila.put(i)
        self.assertEqual(fila.esvaziar(), [0, 1, 2])
        self.assertEqual(fila.tamanho(), 0)
        self.assertIsNone(fila.get_sem_esperar())

    def test_varios_produtores_e_consumidores(self):
        fila = FilaSincronizada()
        produtores, consumidores, itens_por_produtor = 4, 4, 2000
        total = produtores * itens_por_produtor
        recebidos = []
        mutex = threading.Lock()

        def produzir(produtor):
            for i in range(itens_por_produtor):
                fila.put((produtor, i))

        def consumir():
            for _ in range(total // consumidores):
                item = fila.get()
                with mutex:
                    recebidos.append(item)

        threads = [threading.Thread(target=consumir) for _ in range(consumidores)]
        threads += [threading.Thread(target=produzir, args=(p,)) for p in range(produtores)]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join(10)
        # nenhum item perdido nem repetido
        self.assertEqual(len(recebidos), total)
        self.assertEqual(len(set(recebidos)), total)
        self.assertEqual(fila.tamanho(), 0)


if __name__ == "__main__":
    unittest.main()
