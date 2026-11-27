# Tienda Yiyo

Aplicación de escritorio para registrar clientes, fiados y abonos, consultar saldos y respaldar la información. Utiliza Python, Tkinter y SQLite. La primera ejecución crea datos ficticios de demostración.

## Ejecutar en Windows

Instala Python 3.12 con Tcl/Tk. Abre una terminal en esta carpeta y ejecuta:

    py -3.12 app.py

## Pruebas

    py -3.12 -m unittest test_core test_ui

## Distribución portátil

Con Python 3.12 de 64 bits y el compilador de .NET Framework de Windows, ejecuta:

    py -3.12 build_portable.py

Consulta LEEME.txt para usar la versión portátil y trasladar los datos.
