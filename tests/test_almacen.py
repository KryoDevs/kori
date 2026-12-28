"""Pruebas de la capa única de datos JSON (almacen)."""
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import almacen
import espacio  # módulo migrado: la misma API pública debe funcionar
import kori


class PruebasAlmacen(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="kori_almacen_"))

    def tearDown(self):
        import shutil
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_guardar_y_leer_revisita(self):
        ruta = self.tmp / "datos" / "cosa.json"
        almacen.guardar_json(ruta, {"nombre": "Kori", "listado": [1, 2, 3], "es": "español ✔"})
        self.assertEqual(almacen.leer_json(ruta, None), {"nombre": "Kori", "listado": [1, 2, 3], "es": "español ✔"})
        restantes = [p.name for p in ruta.parent.iterdir() if p.name != "cosa.json"]
        self.assertEqual(restantes, [], "no deben quedar archivos temporales")

    def test_corrupto_devuelve_defecto(self):
        ruta = self.tmp / "roto.json"
        ruta.write_text("{esto no es json", encoding="utf-8")
        self.assertEqual(almacen.leer_json(ruta, {"ok": False}), {"ok": False})
        self.assertEqual(almacen.leer_json(self.tmp / "ausente.json", "vacío"), "vacío")

    def test_reintenta_ante_bloqueo_de_archivo(self):
        ruta = self.tmp / "bloqueo.json"
        intentos = []
        original = almacen.seguridad.atomico
        def caprichoso(ruta_destino, datos):
            intentos.append(1)
            if len(intentos) < 3:
                raise PermissionError("abierto por otro proceso")
            original(ruta_destino, datos)
        with patch.object(almacen.seguridad, "atomico", caprichoso), \
             patch.object(almacen, "PAUSA_S", 0):
            almacen.guardar_json(ruta, {"fin": True})
        self.assertEqual(len(intentos), 3)
        self.assertEqual(almacen.leer_json(ruta, None), {"fin": True})

    def test_agota_reintentos_y_propaga(self):
        with patch.object(almacen.seguridad, "atomico", side_effect=PermissionError("siempre")), \
             patch.object(almacen, "PAUSA_S", 0):
            with self.assertRaises(PermissionError):
                almacen.guardar_json(self.tmp / "nunca.json", {})


class PruebasMigracionAlmacen(unittest.TestCase):
    """Los módulos migrados conservan su API y su semántica (dato corrupto → recuperado)."""

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="kori_migra_"))

    def tearDown(self):
        import shutil
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_espacio_leer_corrupto_se_recupera(self):
        (self.tmp / "espacios.json").write_text("{roto", encoding="utf-8")
        with patch.object(kori, "DATA", self.tmp):
            lista, activo = espacio.listar(self.tmp)
        self.assertEqual(lista, [])
        self.assertEqual(activo, "")

    def test_espacio_guardar_usa_atomico_con_fsync(self):
        llamado = []
        with patch.object(almacen.seguridad, "atomico",
                          side_effect=lambda ruta, datos: llamado.append(Path(ruta).name)), \
             patch.object(kori, "DATA", self.tmp):
            espacio.crear(self.tmp, "Prueba")
        self.assertIn("espacios.json", llamado)

    def test_kori_guardar_json_delega_a_almacen(self):
        con_fsync = []
        original = almacen.seguridad.atomico
        def espiando(ruta, datos):
            con_fsync.append(Path(ruta).name)
            return original(ruta, datos)
        with patch.object(almacen.seguridad, "atomico", side_effect=espiando), \
             patch.object(kori, "DATA", self.tmp):
            kori.guardar_json("config.json", {"cerebro": "local"})
            self.assertEqual(kori.leer_json("config.json", {}), {"cerebro": "local"})
        self.assertIn("config.json", con_fsync)


if __name__ == "__main__":
    unittest.main()
