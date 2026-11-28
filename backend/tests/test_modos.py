import pytest
from fastapi.testclient import TestClient

SECRETO = "secreto-de-prueba-con-suficiente-longitud-123"


@pytest.fixture
def entorno(tmp_path, monkeypatch):
    """Prepara variables de entorno limpias y una carpeta dist/ falsa para el modo servidor."""
    from app.config import get_settings
    from app.limite import intentos_login

    dist = tmp_path / "dist"
    (dist / "assets").mkdir(parents=True)
    (dist / "index.html").write_text("<!doctype html><html><body>Copiloto</body></html>", encoding="utf-8")
    (dist / "assets" / "app.js").write_text("console.log('ok');", encoding="utf-8")

    monkeypatch.setenv("DATA_DIR", str(tmp_path / "datos"))
    monkeypatch.setenv("AI_PROVIDER", "none")
    monkeypatch.setenv("FRONTEND_DIR", str(dist))
    monkeypatch.setenv("JWT_SECRET", SECRETO)
    monkeypatch.setenv("MODO", "escritorio")
    get_settings.cache_clear()
    intentos_login.limpiar_todo()
    yield tmp_path
    get_settings.cache_clear()
    intentos_login.limpiar_todo()


def _crear_app_en_modo(monkeypatch, modo, **extra):
    from app.config import get_settings

    monkeypatch.setenv("MODO", modo)
    for clave, valor in extra.items():
        monkeypatch.setenv(clave, valor)
    get_settings.cache_clear()
    from app.main import crear_app

    return crear_app()


def test_servidor_exige_jwt_secret_fuerte(entorno, monkeypatch):
    monkeypatch.setenv("JWT_SECRET", "corto")
    with pytest.raises(RuntimeError, match="JWT_SECRET"):
        _crear_app_en_modo(monkeypatch, "servidor")


def test_servidor_exige_interfaz_compilada(entorno, monkeypatch):
    with pytest.raises(RuntimeError, match="npm run build"):
        _crear_app_en_modo(monkeypatch, "servidor", FRONTEND_DIR=str(entorno / "no-existe"))


def test_servidor_sirve_interfaz_api_y_encabezados(entorno, monkeypatch):
    app = _crear_app_en_modo(monkeypatch, "servidor")
    with TestClient(app) as cliente:
        pagina = cliente.get("/")
        assert pagina.status_code == 200
        assert "Copiloto" in pagina.text
        assert cliente.get("/assets/app.js").status_code == 200

        assert cliente.get("/salud").json() == {"ok": True}
        assert cliente.get("/grupos").status_code == 401

        cabeceras = pagina.headers
        assert "default-src 'self'" in cabeceras["Content-Security-Policy"]
        assert cabeceras["X-Frame-Options"] == "DENY"
        assert cabeceras["X-Content-Type-Options"] == "nosniff"


def test_escritorio_no_sirve_interfaz_ni_fuerza_encabezados(entorno, monkeypatch):
    from app.config import get_settings
    from app.main import crear_app

    get_settings.cache_clear()
    with TestClient(crear_app()) as cliente:
        assert cliente.get("/").status_code == 404
        assert "Content-Security-Policy" not in cliente.get("/salud").headers


def test_limite_de_intentos_de_inicio_de_sesion(entorno, monkeypatch):
    from app.config import get_settings
    from app.main import crear_app

    monkeypatch.setenv("LOGIN_MAX_INTENTOS", "3")
    get_settings.cache_clear()
    with TestClient(crear_app()) as cliente:
        cliente.post("/auth/registro-inicial", json={"username": "admin01", "password": "clave-segura-1"})
        for _ in range(3):
            r = cliente.post("/auth/login", json={"username": "admin01", "password": "incorrecta-999"})
            assert r.status_code == 401
        bloqueado = cliente.post("/auth/login", json={"username": "admin01", "password": "clave-segura-1"})
        assert bloqueado.status_code == 429
        assert "Demasiados intentos" in bloqueado.json()["detail"]


def test_exito_reinicia_el_contador(entorno, monkeypatch):
    from app.config import get_settings
    from app.main import crear_app

    monkeypatch.setenv("LOGIN_MAX_INTENTOS", "3")
    get_settings.cache_clear()
    with TestClient(crear_app()) as cliente:
        cliente.post("/auth/registro-inicial", json={"username": "admin01", "password": "clave-segura-1"})
        for _ in range(2):
            cliente.post("/auth/login", json={"username": "admin01", "password": "incorrecta-999"})
        ok = cliente.post("/auth/login", json={"username": "admin01", "password": "clave-segura-1"})
        assert ok.status_code == 200
        for _ in range(2):
            assert cliente.post("/auth/login", json={"username": "admin01", "password": "incorrecta-999"}).status_code == 401
