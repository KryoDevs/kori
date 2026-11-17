import base64
import io
import json
import os
import socket
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
import zipfile
from pathlib import Path
from unittest.mock import patch

import documentos
import kori
import seguridad
import taller


class PruebasAisladas(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(prefix='kori_audit_')
        self.dir = Path(self.tmp.name)
        self.datos = patch.object(kori, 'DATA', self.dir / 'data')
        self.datos.start()
        kori.preparar_datos()
        kori.guardar_json('config.json', json.loads(json.dumps(kori.CONFIG_BASE)))
        kori.guardar_json('proyectos.json', [])

    def tearDown(self):
        self.datos.stop()
        self.tmp.cleanup()

    def config(self, **datos):
        kori.guardar_json('config.json', {**kori.config(), **datos})


class TestRegresiones(PruebasAisladas):
    def test_sensible_todos_los_escritores(self):
        for nombre in ('.env', 'private.key', 'credentials.txt'):
            with self.subTest(nombre=nombre):
                f = self.dir / nombre
                ok, _ = kori.ejecutar_herramienta('escribir_archivo', {'ruta': str(f), 'contenido': 'no'})
                self.assertFalse(ok)
                self.assertFalse(f.exists())

    def test_sensible_symlink(self):
        if os.name == 'nt':
            self.skipTest('Crear symlinks en Windows puede requerir privilegios.')
        sensible = self.dir / '.env'
        sensible.write_text('original')
        enlace = self.dir / 'normal.txt'
        enlace.symlink_to(sensible)
        self.assertFalse(kori.ejecutar_herramienta('escribir_archivo', {'ruta': str(enlace), 'contenido': 'no'})[0])
        self.assertEqual(sensible.read_text(), 'original')

    def test_xml_codificaciones(self):
        xml = '<?xml version="1.0"?><!DOCTYPE a [<!ENTITY e "expandida">]><a>&e;</a>'
        for encoding in ('utf-8', 'utf-16', 'utf-16-le', 'utf-16-be'):
            with self.subTest(encoding=encoding), self.assertRaises(ValueError):
                documentos.xml_seguro(xml.encode(encoding))
        with self.assertRaises(ValueError):
            documentos.xml_seguro(b'<a>')

    def test_namespaces_word_y_campos_vacios(self):
        b = io.BytesIO()
        with zipfile.ZipFile(b, 'w') as z:
            z.writestr('word/document.xml', f'<w:document xmlns:w="{documentos.W}" xmlns:q="urn:1"><w:body><w:p><w:r><w:t>{{{{titulo}}}}</w:t></w:r></w:p><w:p xmlns:q="urn:2"><w:r><w:t>Otro</w:t></w:r></w:p></w:body></w:document>')
        salida = documentos.rellenar_docx(b.getvalue(), {'titulo': 'Informe'})
        self.assertEqual(documentos.leer_docx(salida), 'Informe\nOtro')
        for valor in ('', '   '):
            with self.assertRaises(ValueError):
                documentos.rellenar_docx(b.getvalue(), {'titulo': valor})

    def test_macros_y_relaciones_bloqueadas(self):
        for nombre, datos in [('word/vbaProject.bin', b'ejemplo'), ('word/_rels/document.xml.rels', b'<Relationships><Relationship TargetMode="External" Type="imagen" Target="https://ejemplo.invalid/a.png"/></Relationships>')]:
            b = io.BytesIO()
            with zipfile.ZipFile(b, 'w') as z:
                z.writestr('word/document.xml', f'<w:document xmlns:w="{documentos.W}"/>')
                z.writestr(nombre, datos)
            with self.assertRaises(ValueError):
                documentos.leer_docx(b.getvalue())

    def test_todo_castellano(self):
        self.assertEqual(documentos.revisar('Todo el informe analiza todo.', [])['marcadores_pendientes'], [])
        self.assertTrue(documentos.revisar('TODO: verificar [PENDIENTE: dato]', [])['marcadores_pendientes'])

    def test_exit_error_aunque_stderr_vacio(self):
        ok, salida = kori.ejecutar_herramienta('ejecutar_comando', {'comando': 'exit 7'})
        self.assertFalse(ok)
        self.assertIn('7', salida)

    def test_cambio_durante_aprobacion_no_se_escribe(self):
        f = self.dir / 'borrador.txt'
        f.write_text('original')
        conv = kori.Conversacion()
        llamada = {'id': 'prueba', 'name': 'escribir_archivo', 'args': {'ruta': str(f), 'contenido': 'no debe guardarse'}}
        def aprobar(*_):
            f.write_text('cambio externo')
            return 'si'
        with patch('kori.modelo_local', side_effect=[('', [llamada]), ('Revisa de nuevo', [])]), patch.object(conv, '_esperar_confirmacion', side_effect=aprobar):
            conv.conversar('Actualiza mi borrador', 'local', lambda _: None)
        self.assertEqual(f.read_text(), 'cambio externo')
        salidas = [m for m in conv.mensajes if m['role'] == 'tool']
        self.assertFalse(salidas[-1]['ok'])
        self.assertIn('cambió', salidas[-1]['content'])

    def test_lectura_de_datos_internos_bloqueada(self):
        kori.guardar_json('proyectos.json', [{'id': 'interno', 'nombre': 'Datos', 'ruta': str(kori.DATA)}])
        ok, _ = kori.ejecutar_herramienta('leer_archivo', {'proyecto': 'interno', 'ruta': 'config.json'})
        self.assertFalse(ok)

    def test_sello_cambia_y_destino_ausente(self):
        f = self.dir / 'informe.md'
        a = {'ruta': str(f), 'contenido': 'nuevo'}
        inicial = kori.sello_aprobacion('escribir_archivo', a)
        f.write_text('externo')
        self.assertNotEqual(inicial, kori.sello_aprobacion('escribir_archivo', a))
        otro = kori.sello_aprobacion('escribir_archivo', a)
        f.write_text('externo modificado')
        self.assertNotEqual(otro, kori.sello_aprobacion('escribir_archivo', a))

    def test_atomico_no_destruye_original_si_falla_replace(self):
        f = self.dir / 'texto.txt'
        f.write_bytes(b'original')
        with patch('seguridad.os.replace', side_effect=OSError('simulado')), self.assertRaises(OSError):
            seguridad.atomico(f, b'nuevo')
        self.assertEqual(f.read_bytes(), b'original')
        self.assertFalse(list(self.dir.glob('.kori-*')))

    def test_perfiles_y_offline(self):
        self.config(permisos='lectura')
        for n, a in [('escribir_archivo', {}), ('ejecutar_comando', {}), ('taller_informes', {'accion': 'crear'}), ('probar_http', {'metodo': 'POST'})]:
            self.assertFalse(kori.ejecutar_herramienta(n, a)[0])
        self.config(permisos='documentos')
        self.assertFalse(kori.ejecutar_herramienta('ejecutar_comando', {'comando': 'echo no'})[0])
        self.config(permisos='desarrollo', sin_internet=True)
        for n in ('probar_http', 'ejecutar_comando', 'abrir', 'diagnosticar_red'):
            self.assertFalse(kori.ejecutar_herramienta(n, {})[0])
        with self.assertRaises(kori.ErrorModelo):
            kori.modelo_nube('', [], lambda _: None, lambda: False)
        with self.assertRaises(kori.ErrorHerramienta):
            kori.descargar_modelo_nuevo('ejemplo')

    def test_calculadora_no_admite_pow_desmedido(self):
        for expresion in ('pow(9,999999999)', '9**999999999', '10**1000 * 10**1000'):
            with self.subTest(expresion=expresion), self.assertRaises(kori.ErrorHerramienta):
                kori._eval_seguro(expresion)
        self.assertEqual(kori._eval_seguro('pow(2,10)+24'), 1048)

    def test_contexto_guardia_y_presupuesto(self):
        a = {'messages': [{'role': 'system', 'content': 's'}, {'role': 'user', 'content': 'x' * 100000}], 'tools': [], 'options': {'num_ctx': 2048}}
        with self.assertRaises(kori.ErrorModelo):
            kori.ajustar_contexto_local(a)
        self.config(local={**kori.CONFIG_BASE['local'], 'contexto': 2048})
        self.assertLess(kori.presupuesto_chars('local'), 8000)
        a = {'messages': [{'role': 'system', 'content': 's'}, {'role': 'user', 'content': 'viejo' * 10000}, {'role': 'assistant', 'content': 'respuesta'}, {'role': 'user', 'content': 'actual'}], 'tools': [], 'options': {'num_ctx': 4096}}
        self.assertEqual(kori.ajustar_contexto_local(a)['messages'][-1]['content'], 'actual')
        self.assertEqual(len(a['messages']), 2)

    def test_retencion_respaldos_y_restauracion_reversible(self):
        f = self.dir / 'version.txt'
        f.write_text('uno')
        r1, _ = kori.registrar_respaldo(f, 'test')
        f.write_text('dos')
        kori.registrar_respaldo(f, 'test')
        f.write_text('tres')
        kori.restaurar_respaldo_por_id(r1['id'])
        self.assertEqual(f.read_text(), 'uno')
        self.assertEqual(kori._indice_respaldos()[-1]['accion'], 'antes_de_restaurar')
        res = kori.limpiar_respaldos(1)
        self.assertEqual(res['conservados'], 1)
        self.assertEqual(f.read_text(), 'uno')
        self.assertEqual(len(list((kori.DATA / 'respaldos').glob('*version.txt'))), 1)

    def test_redes_y_redirecciones(self):
        with self.assertRaises(ValueError):
            seguridad.validar_url('file:///etc/passwd')
        for url in ('http://169.254.169.254/', 'http://127.0.0.1:8765/', 'http://127.0.0.1:9999/'):
            with self.subTest(url=url), self.assertRaises(ValueError):
                seguridad.validar_url(url)
        self.assertEqual(seguridad.validar_url('http://127.0.0.1:9999/', True), 'http://127.0.0.1:9999/')
        redirect = seguridad.RedireccionesSeguras(lambda url: seguridad.validar_url(url))
        req = urllib.request.Request('https://github.com/')
        with self.assertRaises(ValueError):
            redirect.redirect_request(req, None, 302, '', {}, 'http://169.254.169.254/')


class TestTaller(PruebasAisladas):
    def setUp(self):
        super().setUp()
        self.t = taller.Taller(kori.DATA)
        self.id = self.t.accion({'accion': 'crear', 'nombre': 'Redes', 'tema': 'OSPF'})['id']

    def accion(self, operacion, **datos):
        return self.t.accion({'accion': operacion, 'trabajo': self.id, **datos})

    def test_expediente_persistencia_y_origen(self):
        self.accion('importar', nombre='medicion.txt', datos=base64.b64encode('Introducción\nOSPF tiene dos vecinos'.encode()).decode())
        r = self.accion('buscar', consulta='OSPF')['resultados'][0]
        self.assertEqual(r['archivo'], 'medicion.txt')
        self.assertEqual(r['linea'], 2)
        self.assertIn('dos vecinos', r['extracto'])
        otro = self.t.accion({'accion': 'crear', 'nombre': 'Otro'})['id']
        self.assertEqual(self.t.accion({'accion': 'buscar', 'trabajo': otro, 'consulta': 'OSPF'})['resultados'], [])
        self.assertEqual(taller.Taller(kori.DATA).accion({'accion': 'abrir', 'trabajo': self.id})['nombre'], 'Redes')

    def test_busqueda_lexica_mantiene_acento_y_origen(self):
        self.accion('importar', nombre='presupuesto.txt', datos=base64.b64encode(
            'Resumen\nLa pérdida de señal medida fue de 3 dB en la fibra óptica.'.encode()).decode())
        resultado = self.accion('buscar', consulta='perdida senal')['resultados'][0]
        self.assertEqual(resultado['archivo'], 'presupuesto.txt')
        self.assertEqual(resultado['linea'], 2)
        self.assertIn('3 dB', resultado['extracto'])
        self.assertIsNone(resultado['pagina'])

    def test_versiones_descargas_y_diff(self):
        v1 = self.accion('versionar', contenido='# Informe\nOriginal')['id']
        v2 = self.accion('versionar', contenido='# Informe\nCorregido')['id']
        self.assertIn('+Corregido', self.accion('comparar', anterior=v1, version=v2)['diff'])
        self.assertIn('Original', documentos.leer_docx(self.t.descargar(self.id, v1, 'docx')))
        self.assertIn('Corregido', self.t.descargar(self.id, v2, 'html').decode())
        self.assertEqual(len(self.accion('abrir')['versiones']), 2)
        with self.assertRaises(ValueError):
            self.t.descargar(self.id, v1, '../exe')

    def test_plantilla_y_revision_vinculada(self):
        p = self.t.accion({'accion': 'plantilla', 'nombre': 'Lab', 'datos': base64.b64encode(documentos.crear_docx('{{titulo}}')).decode()})['id']
        with self.assertRaises(ValueError):
            self.accion('versionar', contenido='algo', plantilla=p, campos={})
        v = self.accion('versionar', contenido='borrador', plantilla=p, campos={'titulo': 'OSPF'})['id']
        self.assertEqual(documentos.leer_docx(self.t.descargar(self.id, v, 'docx')), 'OSPF')
        r = self.accion('revision', version=v, criterios=[{'criterio': 'Evidencias', 'estado': 'parcial', 'evidencia': 'Falta captura de vecinos'}])
        self.assertEqual(r['version'], v)
        self.assertIn('validación humana', r['aviso'])
        self.assertEqual(self.accion('contenido', version=v)['plantilla'], p)

    def test_importaciones_invalidas_y_limites(self):
        for a in ({'nombre': 'fuente.exe', 'datos': base64.b64encode(b'no').decode()}, {'nombre': 'fuente.txt', 'datos': '!!!'}, {'nombre': 'fuente.pdf', 'datos': base64.b64encode(b'no pdf').decode()}):
            with self.assertRaises(ValueError):
                self.accion('importar', **a)
        with self.assertRaises(ValueError):
            taller.extraer('f.txt', b'x' * 1000001)


class TestHTTP(PruebasAisladas):
    def setUp(self):
        super().setUp()
        self.conv = patch.object(kori, 'CONV', kori.Conversacion())
        self.conv.start()
        self.srv = kori.ServidorKori(('127.0.0.1', 0), kori.Manejador)
        threading.Thread(target=self.srv.serve_forever, daemon=True).start()
        self.url = f'http://127.0.0.1:{self.srv.server_port}'

    def tearDown(self):
        self.srv.shutdown()
        self.srv.server_close()
        self.conv.stop()
        super().tearDown()

    def req(self, ruta, datos=None, headers=None):
        hdr = {'X-Kori-Token': kori.TOKEN, **(headers or {})}
        payload = json.dumps(datos).encode() if datos is not None else None
        return urllib.request.urlopen(urllib.request.Request(self.url + ruta, data=payload, headers=hdr), timeout=5)

    def test_remoto_exige_clave_antes_de_entregar_token(self):
        with patch.object(kori, 'PERMITIR_REMOTO', True), patch.dict(os.environ, {'KORI_CLAVE_REMOTA': 'una-clave-larga-de-prueba'}):
            with self.assertRaises(urllib.error.HTTPError) as e:
                self.req('/')
            self.assertEqual(e.exception.code, 401)
            auth = 'Basic ' + base64.b64encode(b'kori:una-clave-larga-de-prueba').decode()
            with self.req('/', headers={'Authorization': auth}) as r:
                self.assertIn(kori.TOKEN, r.read().decode())
        with patch.object(kori, 'PERMITIR_REMOTO', True), patch.dict(os.environ, {'KORI_CLAVE_REMOTA': ''}):
            with self.assertRaises(urllib.error.HTTPError) as e:
                self.req('/')
            self.assertEqual(e.exception.code, 401)

    def test_conexion_fija_ip_validada(self):
        real = socket.create_connection
        with patch('seguridad.socket.create_connection', wraps=real) as conectar:
            opener = seguridad.abridor_seguro(permitir_local=True, puerto_kori=1)
            with opener.open(f'http://localhost:{self.srv.server_port}/', timeout=5) as r:
                self.assertEqual(r.status, 200)
                self.assertIn(b'kori-token', r.read())
            self.assertIn(conectar.call_args.args[0][0], {'127.0.0.1', '::1'})

    def test_payload_grande_y_json_invalido(self):
        for payload, codigo in [(b'x' * 2000001, 413), (b'no json', 400)]:
            req = urllib.request.Request(self.url + '/api/tareas', data=payload, headers={'X-Kori-Token': kori.TOKEN})
            with self.assertRaises(urllib.error.HTTPError) as e:
                urllib.request.urlopen(req, timeout=5)
            self.assertEqual(e.exception.code, codigo)

    def test_estado_y_config_claude_code_sin_arrancar_ollama(self):
        with patch.object(kori.claude_code, 'ejecutable', return_value='/usr/bin/claude'):
            with self.req('/api/estado') as r:
                self.assertTrue(json.load(r)['claude_code']['instalado'])
            with patch.object(kori, 'precalentar') as precalentar:
                with self.req('/api/config', {'cerebro': 'claude_code'}) as r:
                    self.assertTrue(json.load(r)['ok'])
                precalentar.assert_not_called()
            self.assertEqual(kori.config()['cerebro'], 'claude_code')
            with self.assertRaises(urllib.error.HTTPError) as e:
                self.req('/api/chat', {'texto': 'Revisa el proyecto', 'cerebro': 'claude_code'})
            self.assertEqual(e.exception.code, 400)
            self.assertIn('proyecto', e.exception.read().decode('utf-8').lower())

    def test_json_mal_tipos_y_origen(self):
        for ruta, datos in [('/api/chat', {'texto': 123}), ('/api/proyectos', {'nombre': []}), ('/api/confirmar', {'aprobado': 'false'})]:
            with self.subTest(ruta=ruta), self.assertRaises(urllib.error.HTTPError) as e:
                self.req(ruta, datos)
            self.assertEqual(e.exception.code, 400)
        with self.assertRaises(urllib.error.HTTPError) as e:
            self.req('/api/config', {}, {'Origin': 'https://otro.example'})
        self.assertEqual(e.exception.code, 403)

    def test_taller_api_y_descarga(self):
        with self.req('/api/taller', {'accion': 'crear', 'nombre': 'Prueba API'}) as r:
            id_ = json.load(r)['id']
        with self.req('/api/taller', {'accion': 'versionar', 'trabajo': id_, 'contenido': '# Informe'}) as r:
            version = json.load(r)['id']
        with self.req('/api/taller', {'accion': 'descargar', 'trabajo': id_, 'version': version, 'formato': 'docx'}) as r:
            self.assertIn('Informe', documentos.leer_docx(r.read()))
        self.config(permisos='lectura')
        with self.assertRaises(urllib.error.HTTPError) as e:
            self.req('/api/taller', {'accion': 'crear', 'nombre': 'Bloqueado'})
        self.assertEqual(e.exception.code, 400)
        with self.req('/api/taller', {'accion': 'descargar', 'trabajo': id_, 'version': version, 'formato': 'md'}) as r:
            self.assertIn(b'Informe', r.read())


if __name__ == '__main__':
    unittest.main()
