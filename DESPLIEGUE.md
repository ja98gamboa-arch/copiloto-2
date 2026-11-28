# Despliegue de Copiloto Pedagógico

El proyecto tiene dos modos. Cada uno se configura aparte:

| Modo | Para qué | Datos | Cómo corre |
|---|---|---|---|
| **servidor** | Navegadores y app de Windows | Una base de datos central, con varias instituciones | Docker en un servidor con HTTPS |
| **escritorio** | Solo pruebas en una computadora | Base de datos local | Backend en la misma PC |

La app de Windows (Electron) ya no guarda datos en la computadora: se conecta al servidor central. Para indicar la dirección del servidor, copie `servidor.json.example` como `servidor.json` en la raíz del proyecto y ponga la dirección real.

---

## A. Probar el modo web en su computadora (sin servidor)

Sirve para comprobar que la versión web funciona antes de publicarla.

1. Compile la interfaz en la raíz del proyecto:

   ```powershell
   npm run build
   ```

2. En la carpeta `backend`, con el entorno virtual activo, inicie el backend en modo servidor. Genere primero una clave:

   ```powershell
   python -c "import secrets; print(secrets.token_urlsafe(48))"
   ```

   Copie la clave generada y úsela en el siguiente comando (reemplace `CLAVE_GENERADA`):

   ```powershell
   $env:MODO="servidor"
   $env:JWT_SECRET="CLAVE_GENERADA"
   python -m uvicorn app.main:app --host 127.0.0.1 --port 8765
   ```

3. Abra `http://127.0.0.1:8765` en Chrome, Edge o Firefox y cree el administrador.

Esta prueba no necesita Electron. Para detenerla, presione Ctrl+C.

---

## B. Requisitos del servidor

- Un servidor con Linux (Ubuntu 22.04 o 24.04 recomendado) y acceso SSH.
- Docker y Docker Compose instalados.
- Un dominio o subdominio (por ejemplo `copiloto.su-escuela.edu.mx`) con un registro DNS tipo A que apunte a la IP del servidor.
- Los puertos 80 y 443 abiertos en el servidor y en el firewall.

Sin HTTPS, las contraseñas viajarían sin cifrar por la red. Por eso el despliegue incluye Caddy, que obtiene y renueva el certificado solo.

---

## C. Primer despliegue

1. Copie la carpeta del proyecto al servidor, por ejemplo en `/opt/copiloto`.

2. Dentro de la carpeta, cree el archivo de configuración:

   ```bash
   cd /opt/copiloto
   cp .env.servidor.example .env
   nano .env
   ```

   Complete `DOMINIO` y `JWT_SECRET`. Genere la clave en el servidor:

   ```bash
   python3 -c "import secrets; print(secrets.token_urlsafe(48))"
   ```

3. Levante los servicios:

   ```bash
   docker compose up -d --build
   ```

4. Revise que estén corriendo:

   ```bash
   docker compose ps
   docker compose logs app --tail 30
   ```

5. Abra `https://SU-DOMINIO` en el navegador y **cree el administrador de inmediato**. Mientras no exista ningún usuario, cualquiera que llegue a la página puede crearlo.

---

## D. Actualizar la aplicación

Con la carpeta actualizada en el servidor:

```bash
cd /opt/copiloto
docker compose up -d --build
```

Los datos están en el volumen `datos`, así que una actualización no los borra.

---

## E. Respaldos

El script `scripts/respaldar.py` crea una copia consistente de la base de datos y conserva las 14 más recientes.

Respaldo manual:

```bash
docker compose exec app python scripts/respaldar.py
```

Respaldo diario automático, con `crontab -e` en el servidor:

```bash
15 2 * * * cd /opt/copiloto && docker compose exec -T app python scripts/respaldar.py >> /var/log/copiloto-respaldo.log 2>&1
```

Los respaldos quedan dentro del servidor. Para tener una copia fuera del servidor, cópielos periódicamente a otro equipo:

```bash
docker compose cp app:/app/data/respaldos ./respaldos-copia
```

Un respaldo que solo vive en el mismo servidor no protege contra la pérdida del servidor.

---

## F. Seguridad incluida

- HTTPS obligatorio, con redirección automática desde HTTP.
- Encabezados del navegador: política de contenido que bloquea scripts externos, protección contra incrustación en otros sitios y HSTS.
- Límite de 5 intentos fallidos de inicio de sesión por usuario y dirección IP, durante 15 minutos.
- El backend no se publica directamente: solo Caddy llega a él.
- El arranque se detiene si `JWT_SECRET` es corto o si falta la interfaz compilada.
- La clave de la IA (`ANTHROPIC_API_KEY`) solo existe en el servidor. Ningún navegador la recibe.

Pendientes para una etapa posterior: recuperación de contraseña, cambio de contraseña desde la propia cuenta y autenticación de dos pasos.
