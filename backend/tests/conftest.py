import os

# Las pruebas siempre corren en modo escritorio, sin importar el .env ni las variables
# de entorno del equipo. Debe fijarse antes de importar la aplicación.
os.environ["MODO"] = "escritorio"
