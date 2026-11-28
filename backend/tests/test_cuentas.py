import re
import sqlite3

import pytest
from fastapi.testclient import TestClient


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setenv("DATA_DIR", str(tmp_path))
    monkeypatch.setenv("JWT_SECRET", "secreto-de-prueba-con-suficiente-longitud-123")
    monkeypatch.setenv("AI_PROVIDER", "none")
    from app.config import get_settings
    from app.limite import intentos_invitacion, intentos_login, intentos_recuperacion, intentos_registro

    for limite in (intentos_invitacion, intentos_login, intentos_recuperacion, intentos_registro):
        limite.limpiar_todo()
    get_settings.cache_clear()
    from app.main import app

    with TestClient(app) as cliente:
        yield cliente
    get_settings.cache_clear()


def cabecera(token):
    return {"Authorization": f"Bearer {token}"}


def registrar(client, usuario, correo=None, clave="clave-segura-1", nombre="Persona Ejemplo"):
    return client.post(
        "/auth/registro",
        json={
            "nombre_completo": nombre,
            "correo": correo or f"{usuario}@ejemplo.com",
            "username": usuario,
            "password": clave,
            "password_confirmacion": clave,
            "acepta_aviso": True,
        },
    )


def token_de(client, usuario, clave="clave-segura-1"):
    return client.post("/auth/login", json={"username": usuario, "password": clave}).json()["access_token"]


def grupo(client, token, nombre="2A", institucion_id=None):
    if institucion_id is None:
        institucion_id = client.get("/instituciones/espacios", headers=cabecera(token)).json()[0]["id"]
    return client.post(
        "/grupos",
        headers=cabecera(token),
        json={"nombre": nombre, "nivel": "secundaria", "institucion_id": institucion_id, "horario": "", "recursos": ""},
    )


# ---------- Registro público y sesión ----------

def test_cualquiera_se_registra_sin_aprobacion(client):
    r = registrar(client, "docente_uno")
    assert r.status_code == 201, r.text
    assert r.json()["usuario"]["role"] == "admin"  # primera cuenta del servidor
    otra = registrar(client, "docente_dos")
    assert otra.status_code == 201
    assert otra.json()["usuario"]["role"] == "docente"


def test_registro_valida_datos(client):
    assert registrar(client, "docente_uno").status_code == 201
    sin_aviso = client.post("/auth/registro", json={
        "nombre_completo": "Ana Ruiz", "correo": "ana@ejemplo.com", "username": "ana_ruiz",
        "password": "clave-segura-1", "password_confirmacion": "clave-segura-1", "acepta_aviso": False})
    assert sin_aviso.status_code == 422
    distinta = client.post("/auth/registro", json={
        "nombre_completo": "Ana Ruiz", "correo": "ana@ejemplo.com", "username": "ana_ruiz",
        "password": "clave-segura-1", "password_confirmacion": "otra-clave-2", "acepta_aviso": True})
    assert distinta.status_code == 422
    correo_malo = registrar(client, "ana_ruiz", correo="no-es-correo")
    assert correo_malo.status_code == 422


def test_usuario_y_correo_no_se_repiten(client):
    registrar(client, "docente_uno", correo="uno@ejemplo.com")
    assert registrar(client, "docente_uno", correo="otro@ejemplo.com").status_code == 409
    assert registrar(client, "docente_dos", correo="UNO@ejemplo.com").status_code == 409


def test_login_por_usuario_o_por_correo(client):
    registrar(client, "docente_uno", correo="Uno@Ejemplo.com")
    assert client.post("/auth/login", json={"username": "docente_uno", "password": "clave-segura-1"}).status_code == 200
    assert client.post("/auth/login", json={"username": "uno@ejemplo.com", "password": "clave-segura-1"}).status_code == 200
    assert client.post("/auth/login", json={"username": "uno@ejemplo.com", "password": "mala-clave-9"}).status_code == 401


def test_cada_cuenta_recibe_su_espacio_personal(client):
    registrar(client, "docente_uno")
    espacios = client.get("/instituciones/espacios", headers=cabecera(token_de(client, "docente_uno"))).json()
    assert len(espacios) == 1
    assert espacios[0]["tipo"] == "personal"
    assert espacios[0]["rol"] == "director"


def test_trabajo_sin_institucion_con_grupo_propio(client):
    registrar(client, "docente_uno")
    registrar(client, "docente_dos")
    t1 = token_de(client, "docente_uno")
    assert client.get("/instituciones/mias", headers=cabecera(t1)).json() == []
    assert grupo(client, t1).status_code == 201


# ---------- Aislamiento de datos privados ----------

def test_otra_cuenta_no_lee_ni_modifica_ni_borra_grupos(client):
    registrar(client, "docente_uno")
    registrar(client, "docente_dos")
    t1, t2 = token_de(client, "docente_uno"), token_de(client, "docente_dos")
    gid = grupo(client, t1).json()["id"]
    assert client.get(f"/grupos/{gid}", headers=cabecera(t2)).status_code == 404
    assert client.put(f"/grupos/{gid}", headers=cabecera(t2), json={"nombre": "X", "nivel": "secundaria"}).status_code == 404
    assert client.delete(f"/grupos/{gid}", headers=cabecera(t2)).status_code == 404
    assert client.get("/grupos", headers=cabecera(t2)).json() == []
    assert client.get(f"/grupos/{gid}", headers=cabecera(t1)).status_code == 200


def test_otra_cuenta_no_crea_grupos_en_espacio_ajeno(client):
    registrar(client, "docente_uno")
    registrar(client, "docente_dos")
    t1, t2 = token_de(client, "docente_uno"), token_de(client, "docente_dos")
    espacio_de_uno = client.get("/instituciones/espacios", headers=cabecera(t1)).json()[0]["id"]
    r = grupo(client, t2, institucion_id=espacio_de_uno)
    assert r.status_code == 403


def test_otra_cuenta_no_lee_planeaciones_ni_alumnos(client):
    registrar(client, "docente_uno")
    registrar(client, "docente_dos")
    t1, t2 = token_de(client, "docente_uno"), token_de(client, "docente_dos")
    gid = grupo(client, t1).json()["id"]
    plan = client.post(
        "/planeaciones",
        headers=cabecera(t1),
        json={"asignatura": "Matemáticas", "titulo": "Plan privado", "group_id": gid},
    )
    assert plan.status_code == 201, plan.text
    pid = plan.json()["id"]
    assert client.get(f"/planeaciones/{pid}", headers=cabecera(t2)).status_code == 404
    assert client.get(f"/planeaciones/{pid}/documento", headers=cabecera(t2)).status_code == 404
    assert client.get("/planeaciones", headers=cabecera(t2)).json() == []
    alumno = client.post(f"/grupos/{gid}/alumnos", headers=cabecera(t1), json={"nombre": "Ana", "apellidos": "Pérez"})
    assert alumno.status_code == 201
    assert client.get(f"/grupos/{gid}/alumnos", headers=cabecera(t2)).status_code == 404


# ---------- Administrador técnico sin acceso al contenido ----------

def test_administrador_no_ve_contenido_ni_datos_personales(client):
    admin = registrar(client, "admin_tecnico").json()["usuario"]
    registrar(client, "docente_uno", correo="uno@ejemplo.com")
    ta = token_de(client, "admin_tecnico")
    t1 = token_de(client, "docente_uno")
    gid = grupo(client, t1).json()["id"]
    assert client.get(f"/grupos/{gid}", headers=cabecera(ta)).status_code == 404
    assert client.get("/grupos", headers=cabecera(ta)).json() == []
    usuarios = client.get("/auth/usuarios", headers=cabecera(ta)).json()
    assert all(set(u) == {"id", "username", "role"} for u in usuarios)
    assert admin["id"] in [u["id"] for u in usuarios]


def test_administrador_no_ve_espacios_personales_como_instituciones(client):
    registrar(client, "admin_tecnico")
    registrar(client, "docente_uno")
    ta = token_de(client, "admin_tecnico")
    assert client.get("/instituciones", headers=cabecera(ta)).json() == []
    t1 = token_de(client, "docente_uno")
    espacio = client.get("/instituciones/espacios", headers=cabecera(t1)).json()[0]["id"]
    assert client.put(f"/instituciones/{espacio}", headers=cabecera(ta), json={"nombre": "Otro", "activa": False}).status_code == 404
    assert client.get(f"/instituciones/{espacio}/miembros", headers=cabecera(ta)).status_code == 404


def test_auditoria_no_guarda_titulos_ni_nombres(client):
    registrar(client, "docente_uno")
    t1 = token_de(client, "docente_uno")
    gid = grupo(client, t1, nombre="Grupo Secreto").json()["id"]
    client.post("/planeaciones", headers=cabecera(t1), json={"asignatura": "Historia", "titulo": "Titulo Secreto", "group_id": gid})
    from app.db import get_db

    sesion = next(get_db())
    from app.models import AuditLog

    texto = " ".join(f"{a.accion} {a.detalle}" for a in sesion.query(AuditLog).all())
    sesion.close()
    assert "Titulo Secreto" not in texto
    assert "Grupo Secreto" not in texto


# ---------- Instituciones opcionales, invitaciones y roles ----------

def test_cualquiera_crea_institucion_y_queda_como_director(client):
    registrar(client, "docente_uno")
    t1 = token_de(client, "docente_uno")
    r = client.post("/instituciones/nueva", headers=cabecera(t1), json={"nombre": "Escuela Norte"})
    assert r.status_code == 201
    assert r.json()["rol"] == "director"
    assert [i["nombre"] for i in client.get("/instituciones/mias", headers=cabecera(t1)).json()] == ["Escuela Norte"]


def test_invitacion_une_a_otra_cuenta(client):
    registrar(client, "director_uno")
    registrar(client, "docente_dos")
    td, t2 = token_de(client, "director_uno"), token_de(client, "docente_dos")
    inst = client.post("/instituciones/nueva", headers=cabecera(td), json={"nombre": "Escuela Norte"}).json()["id"]
    inv = client.post(f"/instituciones/{inst}/invitaciones", headers=cabecera(td), json={"rol": "docente"})
    assert inv.status_code == 201, inv.text
    codigo = inv.json()["codigo"]
    r = client.post("/instituciones/unirse", headers=cabecera(t2), json={"codigo": codigo.lower()})
    assert r.status_code == 200, r.text
    assert r.json()["rol"] == "docente"
    assert client.post("/instituciones/unirse", headers=cabecera(t2), json={"codigo": codigo}).status_code == 409


def test_invitacion_invalida_revocada_y_con_limite(client):
    registrar(client, "director_uno")
    registrar(client, "docente_dos")
    registrar(client, "docente_tres")
    td = token_de(client, "director_uno")
    t2, t3 = token_de(client, "docente_dos"), token_de(client, "docente_tres")
    inst = client.post("/instituciones/nueva", headers=cabecera(td), json={"nombre": "Escuela Norte"}).json()["id"]
    assert client.post("/instituciones/unirse", headers=cabecera(t2), json={"codigo": "NOEXISTE12"}).status_code == 404

    una_vez = client.post(f"/instituciones/{inst}/invitaciones", headers=cabecera(td), json={"usos_max": 1}).json()
    assert client.post("/instituciones/unirse", headers=cabecera(t2), json={"codigo": una_vez["codigo"]}).status_code == 200
    assert client.post("/instituciones/unirse", headers=cabecera(t3), json={"codigo": una_vez["codigo"]}).status_code == 404

    revocada = client.post(f"/instituciones/{inst}/invitaciones", headers=cabecera(td), json={}).json()
    assert client.delete(f"/instituciones/{inst}/invitaciones/{revocada['id']}", headers=cabecera(td)).status_code == 204
    assert client.post("/instituciones/unirse", headers=cabecera(t3), json={"codigo": revocada["codigo"]}).status_code == 404


def test_invitacion_vencida_no_sirve(client, tmp_path):
    registrar(client, "director_uno")
    registrar(client, "docente_dos")
    td, t2 = token_de(client, "director_uno"), token_de(client, "docente_dos")
    inst = client.post("/instituciones/nueva", headers=cabecera(td), json={"nombre": "Escuela Norte"}).json()["id"]
    codigo = client.post(f"/instituciones/{inst}/invitaciones", headers=cabecera(td), json={}).json()["codigo"]
    conexion = sqlite3.connect(tmp_path / "copiloto.db")
    conexion.execute("UPDATE invitaciones SET expira_en = '2000-01-01 00:00:00'")
    conexion.commit()
    conexion.close()
    assert client.post("/instituciones/unirse", headers=cabecera(t2), json={"codigo": codigo}).status_code == 404


def test_solo_director_invita_y_no_se_invita_al_espacio_personal(client):
    registrar(client, "director_uno")
    registrar(client, "docente_dos")
    td, t2 = token_de(client, "director_uno"), token_de(client, "docente_dos")
    inst = client.post("/instituciones/nueva", headers=cabecera(td), json={"nombre": "Escuela Norte"}).json()["id"]
    client.post("/instituciones/unirse", headers=cabecera(t2), json={"codigo": client.post(f"/instituciones/{inst}/invitaciones", headers=cabecera(td), json={}).json()["codigo"]})
    # Un docente de la institución no puede crear invitaciones
    assert client.post(f"/instituciones/{inst}/invitaciones", headers=cabecera(t2), json={}).status_code == 403
    # Ningún usuario invita al espacio personal de otra cuenta
    espacio = client.get("/instituciones/espacios", headers=cabecera(t2)).json()[0]["id"]
    assert client.post(f"/instituciones/{espacio}/invitaciones", headers=cabecera(td), json={}).status_code == 404


def test_institucion_no_da_acceso_a_datos_de_otros_docentes(client):
    registrar(client, "director_uno")
    registrar(client, "docente_dos")
    td, t2 = token_de(client, "director_uno"), token_de(client, "docente_dos")
    inst = client.post("/instituciones/nueva", headers=cabecera(td), json={"nombre": "Escuela Norte"}).json()["id"]
    codigo = client.post(f"/instituciones/{inst}/invitaciones", headers=cabecera(td), json={}).json()["codigo"]
    client.post("/instituciones/unirse", headers=cabecera(t2), json={"codigo": codigo})
    gid = grupo(client, t2, institucion_id=inst).json()["id"]
    # El director de la misma institución no puede leer el grupo del docente
    assert client.get(f"/grupos/{gid}", headers=cabecera(td)).status_code == 404
    assert client.get("/grupos", headers=cabecera(td)).json() == []


# ---------- Perfil, seguridad y preferencias ----------

def test_perfil_y_cambio_de_clave(client):
    registrar(client, "docente_uno", correo="uno@ejemplo.com")
    t1 = token_de(client, "docente_uno")
    perfil = client.put("/auth/perfil", headers=cabecera(t1), json={"nombre_completo": "Javier Pérez", "correo": "nuevo@ejemplo.com"})
    assert perfil.status_code == 200
    assert perfil.json()["correo_verificado"] is False
    mala = client.post("/auth/cambiar-clave", headers=cabecera(t1), json={"clave_actual": "otra-clave-x", "clave_nueva": "clave-nueva-22", "confirmacion": "clave-nueva-22"})
    assert mala.status_code == 422
    ok = client.post("/auth/cambiar-clave", headers=cabecera(t1), json={"clave_actual": "clave-segura-1", "clave_nueva": "clave-nueva-22", "confirmacion": "clave-nueva-22"})
    assert ok.status_code == 200
    assert client.post("/auth/login", json={"username": "docente_uno", "password": "clave-nueva-22"}).status_code == 200


def test_preferencias_se_guardan_por_cuenta(client):
    registrar(client, "docente_uno")
    registrar(client, "docente_dos")
    t1 = token_de(client, "docente_uno")
    assert client.get("/auth/preferencias", headers=cabecera(t1)).json()["plantilla_predeterminada"] == "institucional"
    client.put("/auth/preferencias", headers=cabecera(t1), json={"plantilla_predeterminada": "moderno"})
    assert client.get("/auth/preferencias", headers=cabecera(t1)).json()["plantilla_predeterminada"] == "moderno"
    t2 = token_de(client, "docente_dos")
    assert client.get("/auth/preferencias", headers=cabecera(t2)).json()["plantilla_predeterminada"] == "institucional"


def test_correo_sin_servidor_configurado_no_bloquea_la_cuenta(client):
    registrar(client, "docente_uno")
    t1 = token_de(client, "docente_uno")
    assert client.post("/auth/verificar-correo/solicitar", headers=cabecera(t1)).status_code == 503
    assert client.post("/auth/recuperar/solicitar", json={"correo": "docente_uno@ejemplo.com"}).status_code == 503
    assert client.get("/grupos", headers=cabecera(t1)).status_code == 200


@pytest.fixture
def correo_simulado(monkeypatch):
    from app.routers import auth as modulo

    enviados = []
    monkeypatch.setattr(modulo, "correo_configurado", lambda: True)
    monkeypatch.setattr(modulo, "enviar_correo", lambda destino, asunto, texto: enviados.append((destino, texto)))
    return enviados


def _codigo(texto):
    return re.search(r"\n\n(\S+)\n\n", texto).group(1)


def test_recuperar_clave_con_codigo_de_un_solo_uso(client, correo_simulado):
    registrar(client, "docente_uno", correo="uno@ejemplo.com")
    r = client.post("/auth/recuperar/solicitar", json={"correo": "uno@ejemplo.com"})
    assert r.status_code == 200
    assert client.post("/auth/recuperar/solicitar", json={"correo": "nadie@ejemplo.com"}).status_code == 200
    assert len(correo_simulado) == 1
    codigo = _codigo(correo_simulado[0][1])
    ok = client.post("/auth/recuperar/confirmar", json={"codigo": codigo, "clave_nueva": "clave-recuperada-3", "confirmacion": "clave-recuperada-3"})
    assert ok.status_code == 200
    assert client.post("/auth/recuperar/confirmar", json={"codigo": codigo, "clave_nueva": "otra-clave-44", "confirmacion": "otra-clave-44"}).status_code == 422
    assert client.post("/auth/login", json={"username": "docente_uno", "password": "clave-recuperada-3"}).status_code == 200


def test_verificar_correo_con_codigo(client, correo_simulado):
    registrar(client, "docente_uno", correo="uno@ejemplo.com")
    t1 = token_de(client, "docente_uno")
    assert client.post("/auth/verificar-correo/solicitar", headers=cabecera(t1)).status_code == 200
    codigo = _codigo(correo_simulado[-1][1])
    r = client.post("/auth/verificar-correo/confirmar", headers=cabecera(t1), json={"codigo": codigo})
    assert r.status_code == 200
    assert r.json()["correo_verificado"] is True


# ---------- Migración de una base de datos anterior ----------

def test_migracion_conserva_datos_y_respalda(tmp_path, monkeypatch):
    from app.config import get_settings
    from app.security import hash_password

    datos = tmp_path
    conexion = sqlite3.connect(datos / "copiloto.db")
    conexion.executescript(
        """
        CREATE TABLE users (id INTEGER PRIMARY KEY, username VARCHAR(50) UNIQUE NOT NULL,
            password_hash VARCHAR(255) NOT NULL, role VARCHAR(20), creado_en DATETIME);
        CREATE TABLE instituciones (id INTEGER PRIMARY KEY, nombre VARCHAR(120) UNIQUE NOT NULL,
            activa BOOLEAN, creado_en DATETIME);
        """
    )
    conexion.execute(
        "INSERT INTO users (id, username, password_hash, role) VALUES (1, 'docente_antiguo', ?, 'docente')",
        (hash_password("clave-antigua-1"),),
    )
    conexion.execute("INSERT INTO instituciones (id, nombre, activa) VALUES (1, 'Escuela Vieja', 1)")
    conexion.commit()
    conexion.close()

    monkeypatch.setenv("DATA_DIR", str(datos))
    monkeypatch.setenv("JWT_SECRET", "secreto-de-prueba-con-suficiente-longitud-123")
    get_settings.cache_clear()
    from app.main import app

    with TestClient(app) as cliente:
        r = cliente.post("/auth/login", json={"username": "docente_antiguo", "password": "clave-antigua-1"})
        assert r.status_code == 200, r.text
        espacios = cliente.get("/instituciones/espacios", headers=cabecera(r.json()["access_token"])).json()
        assert espacios and espacios[0]["tipo"] == "personal"
    get_settings.cache_clear()

    respaldos = list((datos / "respaldos").glob("copiloto-antes-de-cuentas-*.db"))
    assert len(respaldos) == 1
    copia = sqlite3.connect(respaldos[0])
    assert copia.execute("SELECT COUNT(*) FROM users").fetchone()[0] == 1
    copia.close()
    actual = sqlite3.connect(datos / "copiloto.db")
    assert actual.execute("SELECT nombre FROM instituciones WHERE id = 1").fetchone()[0] == "Escuela Vieja"
    columnas = {fila[1] for fila in actual.execute("PRAGMA table_info(users)")}
    assert {"nombre_completo", "correo", "correo_verificado", "preferencias"} <= columnas
    actual.close()
