from tests.test_instituciones import admin_y_dos_escuelas, cabecera, client, docente_en, grupo_en  # noqa: F401


def _datos(group_id, **extra):
    base = {
        "group_id": group_id,
        "asignatura": "Matemáticas",
        "titulo": "Fracciones equivalentes",
        "temas": ["Fracciones", " "],
        "fecha_inicio": "2026-09-07",
        "fecha_fin": "2026-09-18",
        "duracion_sesiones": 4,
        "proposito": "Reconocer fracciones equivalentes",
        "actividades": {"inicio": ["Pregunta detonadora"], "desarrollo": [], "cierre": ["Autoevaluación"]},
        "recursos": ["Tiras de papel"],
    }
    base.update(extra)
    return base


def _preparar(client):
    admin, escuela, _ = admin_y_dos_escuelas(client)
    docente = docente_en(client, admin, escuela, "docente01")
    otro = docente_en(client, admin, escuela, "docente02")
    grupo = grupo_en(client, docente, escuela).json()["id"]
    return admin, escuela, docente, otro, grupo


def test_crea_planeacion_con_institucion_del_grupo(client):
    _, escuela, docente, _, grupo = _preparar(client)
    r = client.post("/planeaciones", headers=cabecera(docente), json=_datos(grupo))
    assert r.status_code == 201, r.text
    p = r.json()
    assert p["institucion_id"] == escuela
    assert p["grupo_nombre"] == "2A"
    assert p["estado"] == "borrador"
    assert p["temas"] == ["Fracciones"]  # se descartan elementos vacíos
    assert p["actividades"] == {"inicio": ["Pregunta detonadora"], "desarrollo": [], "cierre": ["Autoevaluación"]}


def test_otro_docente_no_ve_ni_modifica(client):
    _, _, docente, otro, grupo = _preparar(client)
    pid = client.post("/planeaciones", headers=cabecera(docente), json=_datos(grupo)).json()["id"]
    assert client.get(f"/planeaciones/{pid}", headers=cabecera(otro)).status_code == 404
    assert client.put(f"/planeaciones/{pid}", headers=cabecera(otro), json=_datos(grupo)).status_code == 404
    assert client.delete(f"/planeaciones/{pid}", headers=cabecera(otro)).status_code == 404
    assert client.post(f"/planeaciones/{pid}/duplicar", headers=cabecera(otro)).status_code == 404
    assert client.get("/planeaciones", headers=cabecera(otro)).json() == []


def test_no_se_crea_en_grupo_ajeno(client):
    _, _, docente, otro, grupo = _preparar(client)
    r = client.post("/planeaciones", headers=cabecera(otro), json=_datos(grupo))
    assert r.status_code == 404


def test_fecha_fin_anterior_se_rechaza(client):
    _, _, docente, _, grupo = _preparar(client)
    r = client.post(
        "/planeaciones", headers=cabecera(docente),
        json=_datos(grupo, fecha_inicio="2026-09-10", fecha_fin="2026-09-01"),
    )
    assert r.status_code == 422
    pid = client.post("/planeaciones", headers=cabecera(docente), json=_datos(grupo)).json()["id"]
    r = client.put(
        f"/planeaciones/{pid}", headers=cabecera(docente),
        json=_datos(grupo, fecha_inicio="2026-10-10", fecha_fin="2026-10-01"),
    )
    assert r.status_code == 422


def test_asignatura_vacia_y_listas_excesivas_se_rechazan(client):
    _, _, docente, _, grupo = _preparar(client)
    assert client.post("/planeaciones", headers=cabecera(docente), json=_datos(grupo, asignatura="  ")).status_code == 422
    demasiados = [f"tema {i}" for i in range(31)]
    assert client.post("/planeaciones", headers=cabecera(docente), json=_datos(grupo, temas=demasiados)).status_code == 422


def test_actualiza_y_marca_terminada(client):
    _, _, docente, _, grupo = _preparar(client)
    pid = client.post("/planeaciones", headers=cabecera(docente), json=_datos(grupo)).json()["id"]
    r = client.put(
        f"/planeaciones/{pid}", headers=cabecera(docente),
        json=_datos(grupo, titulo="Fracciones en la recta", estado="terminada", observaciones="Ajustar tiempos"),
    )
    assert r.status_code == 200, r.text
    assert r.json()["titulo"] == "Fracciones en la recta"
    assert r.json()["estado"] == "terminada"
    assert client.get("/planeaciones", params={"estado": "terminada"}, headers=cabecera(docente)).json()[0]["id"] == pid


def test_duplicar_crea_copia_en_borrador(client):
    _, _, docente, _, grupo = _preparar(client)
    pid = client.post("/planeaciones", headers=cabecera(docente), json=_datos(grupo, estado="terminada")).json()["id"]
    r = client.post(f"/planeaciones/{pid}/duplicar", headers=cabecera(docente))
    assert r.status_code == 201
    copia = r.json()
    assert copia["id"] != pid
    assert copia["titulo"] == "Fracciones equivalentes (copia)"
    assert copia["estado"] == "borrador"
    assert copia["temas"] == ["Fracciones"]
    original = client.get(f"/planeaciones/{pid}", headers=cabecera(docente)).json()
    assert original["titulo"] == "Fracciones equivalentes"
    assert original["estado"] == "terminada"


def test_historial_filtra_por_grupo_y_asignatura(client):
    admin, escuela, docente, _, grupo = _preparar(client)
    otro_grupo = grupo_en(client, docente, escuela, nombre="3B").json()["id"]
    client.post("/planeaciones", headers=cabecera(docente), json=_datos(grupo, asignatura="Matemáticas"))
    client.post("/planeaciones", headers=cabecera(docente), json=_datos(otro_grupo, asignatura="Ciencias", titulo="Mezclas"))
    todas = client.get("/planeaciones", headers=cabecera(docente)).json()
    assert len(todas) == 2
    assert todas[0]["titulo"] == "Mezclas"  # la más reciente primero
    solo_grupo = client.get("/planeaciones", params={"grupo_id": grupo}, headers=cabecera(docente)).json()
    assert [p["asignatura"] for p in solo_grupo] == ["Matemáticas"]
    solo_ciencias = client.get("/planeaciones", params={"asignatura": "cien"}, headers=cabecera(docente)).json()
    assert [p["titulo"] for p in solo_ciencias] == ["Mezclas"]


def test_institucion_desactivada_bloquea_escritura(client):
    admin, escuela, docente, _, grupo = _preparar(client)
    pid = client.post("/planeaciones", headers=cabecera(docente), json=_datos(grupo)).json()["id"]
    r = client.put(f"/instituciones/{escuela}", headers=cabecera(admin), json={"nombre": "Escuela Alfa", "activa": False})
    assert r.status_code == 200, r.text
    assert client.put(f"/planeaciones/{pid}", headers=cabecera(docente), json=_datos(grupo)).status_code == 403
    assert client.post("/planeaciones", headers=cabecera(docente), json=_datos(grupo)).status_code == 403
    assert client.get(f"/planeaciones/{pid}", headers=cabecera(docente)).status_code == 200


def test_elimina_planeacion(client):
    _, _, docente, _, grupo = _preparar(client)
    pid = client.post("/planeaciones", headers=cabecera(docente), json=_datos(grupo)).json()["id"]
    assert client.delete(f"/planeaciones/{pid}", headers=cabecera(docente)).status_code == 204
    assert client.get(f"/planeaciones/{pid}", headers=cabecera(docente)).status_code == 404
