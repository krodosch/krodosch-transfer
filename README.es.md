<p align="center">
  <img src="icon.png" width="112" alt="Icono de la app">
</p>

<h1 align="center">krodosch-transfer</h1>

<p align="center"><b>USB file transfer for iPad and iPhone</b></p>

<p align="center">
  Copia archivos y carpetas completas entre un PC con Windows y un iPad/iPhone por cable USB.<br>
  Sin nube, sin cuenta y sin instalar ninguna app en el dispositivo.
</p>

<p align="center">
  <a href="README.md"><img src="docs/flags/en.png" height="14" alt=""> English</a> ·
  <a href="README.de.md"><img src="docs/flags/de.png" height="14" alt=""> Deutsch</a> ·
  <b><img src="docs/flags/es.png" height="14" alt=""> Español</b> ·
  <a href="README.fr.md"><img src="docs/flags/fr.png" height="14" alt=""> Français</a>
</p>

<p align="center">
  <a href="../../releases/latest"><b>⬇ Descargar la última versión</b></a> ·
  <a href="#instalación">Instalación</a> ·
  <a href="#uso">Uso</a> ·
  <a href="#solución-de-problemas">Solución de problemas</a>
</p>

![Ventana principal con la lista de apps a la izquierda y los archivos a la derecha](docs/screenshots/es/main-light.png)

*Todas las capturas muestran datos de ejemplo.*

## Funciones

- **Copiar en ambos sentidos:** archivos sueltos o carpetas completas con todas sus subcarpetas
- **Arrastrar y soltar** desde el Explorador de Windows
- **Cola de transferencias** con progreso, velocidad y tiempo restante. Mientras tanto puedes seguir trabajando, añadir más archivos o cancelar algunos
- **Ordenar el dispositivo:** mover, copiar, cambiar nombres, eliminar y crear carpetas
- **Copiar de una app a otra**, por ejemplo de un reproductor de vídeo a otro
- **Buscar y ordenar** por nombre, fecha, tipo y tamaño
- **Detección automática** al conectar y desconectar el dispositivo
- **Lista de apps a tu gusto:** oculta las que no necesites y elige una app predeterminada
- **Tema claro y oscuro**, zoom del 70 al 200 %
- **Cuatro idiomas:** español, inglés, alemán y francés, que puedes cambiar en cualquier momento
- **Portátil:** un único archivo exe, sin instalación

### Protección contra la pérdida de datos

- Un archivo existente solo se reemplaza cuando el nuevo ha llegado completo. Si cancelas, se conserva el original.
- Después de cada transferencia, la app comprueba que el tamaño del archivo sea correcto.
- Si algo no cabe en el dispositivo, la app te avisa antes.

## Requisitos

| | |
|---|---|
| **PC** | Windows (probado con Windows 11, 64 bits) |
| **Dispositivo** | iPad o iPhone (probado con iPadOS e iOS 27.3.1) |
| **Cable** | un cable USB que transfiera datos, no solo de carga |
| **Controlador** | **iTunes** de Apple, consulta el paso 1 |
| **En el dispositivo** | al menos una app con archivos compartidos, por ejemplo VLC |

## Instalación

### 1. Instalar iTunes

Windows solo reconoce bien un iPad o un iPhone con el controlador de Apple, que se incluye con iTunes.

1. Abre **[iTunes en Microsoft Store](https://apps.microsoft.com/detail/9PB2MZ1ZMB1S)** e instálalo.
2. **Inicia iTunes una vez** y acepta las condiciones de Apple. No hace falta iniciar sesión.

Después puedes cerrar iTunes. No se usa para copiar, solo tiene que seguir instalado.

> La app más reciente [Dispositivos Apple](https://apps.microsoft.com/detail/9NP83LWLPZ9K) también incluye un controlador y debería funcionar. Hasta ahora solo se ha probado iTunes.

### 2. Descargar krodosch-transfer

1. Descarga **`krodosch-transfer.exe`** desde la [página de versiones](../../releases/latest).
2. Guarda el archivo en una carpeta propia, por ejemplo `Documentos\krodosch-transfer`. La app guarda su configuración junto al exe.
3. Haz doble clic para iniciarla. El primer inicio tarda unos segundos.

> **¿Windows muestra una advertencia la primera vez?** El exe no está firmado digitalmente, por lo que puede aparecer «Windows protegió su PC». Descarga el archivo solo desde esta página. Con **Más información → Ejecutar de todas formas** se inicia. Si lo prefieres, puedes [compilar la app tú mismo](#compilar-la-app).

### 3. Conectar el dispositivo

1. Conecta el iPad o el iPhone por USB y **desbloquéalo**.
2. Confirma **«Confiar en este ordenador»** en el dispositivo e introduce el código.
3. La app se conecta sola.

## Uso

### Copiar archivos y carpetas al dispositivo

Selecciona a la izquierda la app a la que quieres copiar. Después arrastra archivos o carpetas desde el Explorador a la ventana, o haz clic arriba en **Archivos al iPad/iPhone** o **Carpeta al iPad/iPhone**.

![Zona para soltar archivos](docs/screenshots/es/drop.png)

Abajo se ve el progreso. Con la ✕ puedes cancelar archivos sueltos.

![Cola de transferencias con progreso y tiempo restante](docs/screenshots/es/transfers.png)

Si un archivo ya existe, tú decides qué hacer:

![Aviso de archivo existente](docs/screenshots/es/conflict.png)

### Copiar archivos al PC

Selecciona archivos o carpetas, haz clic en **Guardar en el PC** y elige la carpeta de destino.

### Mover y copiar dentro del dispositivo

Arrastra los elementos seleccionados a una carpeta, o a la barra de ruta de arriba para sacarlos de una subcarpeta.

![Dos archivos arrastrados a una carpeta](docs/screenshots/es/move.png)

También puedes cortar, copiar y pegar con el menú del botón derecho:

![Menú contextual con Pegar resaltado](docs/screenshots/es/context-menu.png)

- **Mover** es inmediato, pero solo funciona dentro de una misma app.
- **Copiar** también funciona de una app a otra. Los datos pasan por el PC, así que los archivos grandes tardan un poco.

### Cambiar el idioma

La app se inicia en el idioma de Windows o, si no está disponible, en inglés. Para cambiarlo, haz clic en la **bandera** de arriba a la derecha. Cada idioma aparece con su bandera y su propio nombre, así siempre encuentras el camino de vuelta. Las transferencias en curso continúan.

![Menú de idiomas con banderas](docs/screenshots/es/languages.png)

> Los textos en español, inglés y francés, incluida esta página, todavía no han sido revisados por hablantes nativos. Las correcciones son bienvenidas: abre una [incidencia](../../issues) o edita [`translations.py`](translations.py).

### Ajustar la vista

La barra de arriba se contrae y se expande con la flecha pequeña o con **Ctrl+F1**. Con la rueda dentada eliges el tema claro u oscuro.

| Barra contraída | Tema oscuro |
|---|---|
| ![Barra contraída](docs/screenshots/es/toolbar-collapsed.png) | ![Tema oscuro](docs/screenshots/es/main-dark.png) |

Haz clic con el botón derecho en una app de la lista para ocultarla o establecerla como predeterminada.

### Atajos de teclado

| Tecla | Acción |
|---|---|
| Ctrl+X / Ctrl+C / Ctrl+V | Cortar / copiar / pegar |
| Ctrl+A | Seleccionar todo |
| Ctrl+F | Buscar |
| F2 | Cambiar nombre |
| Supr | Eliminar (pide confirmación) |
| F5 | Actualizar |
| Retroceso o Alt+↑ | Subir un nivel |
| Alt+← | Atrás |
| Ctrl+Más / Ctrl+Menos / Ctrl+0 | Aumentar / reducir / zoom al 100 % |
| Ctrl+F1 | Contraer o expandir la barra |
| Esc | Cancelar el arrastre o el corte |

## Limitaciones

Apple solo da acceso por USB a una parte del dispositivo:

- Solo son accesibles las apps que admiten **archivos compartidos**. Las demás no aparecen en la lista.
- La **fototeca**, iCloud Drive y la sección general «En mi iPad» no son accesibles.
- Cada app decide si muestra los archivos y carpetas copiados.
- **Eliminar** es definitivo, no hay papelera.

## Solución de problemas

<details>
<summary><b>«Ningún iPad/iPhone conectado»</b></summary>

1. Desbloquea el dispositivo y confirma «Confiar en este ordenador».
2. Comprueba que iTunes esté instalado e inícialo una vez.
3. Prueba con otro cable y otro puerto USB. Algunos cables solo cargan.
4. Reinicia el PC.
</details>

<details>
<summary><b>Mi app no aparece en la lista</b></summary>

O no admite archivos compartidos, o la has ocultado. Las apps ocultas están en «Más apps».
</details>

<details>
<summary><b>El archivo copiado no aparece en la app del dispositivo</b></summary>

Cierra la app en el dispositivo y vuelve a abrirla. Algunas apps solo buscan archivos nuevos al iniciarse o no admiten el formato.
</details>

<details>
<summary><b>Dos dispositivos a la vez</b></summary>

Usa la rueda dentada → «Cambiar al otro dispositivo».
</details>

## Privacidad

Los archivos se transfieren por el cable USB. La app no necesita ninguna cuenta y no sube tus archivos a internet. Solo crea un archivo de configuración junto al exe (`krodosch_transfer_settings.json`). Contiene el tema, el zoom, el idioma, las apps ocultas y los identificadores de los dispositivos conectados, así que no lo compartas.

## Compilar la app

Se necesita [Python 3.12](https://www.python.org/downloads/) para Windows.

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt

# iniciar directamente
.\.venv\Scripts\python.exe krodosch_transfer.py

# crear el exe portátil (queda en dist\)
powershell -ExecutionPolicy Bypass -File .\build.ps1
```

| Archivo | Contenido |
|---|---|
| `krodosch_transfer.py` | la app completa |
| `translations.py` | todos los textos en todos los idiomas, con instrucciones para añadir más |
| `build.ps1` | crea el exe portátil |
| `make_icon.py` | genera el icono de la app |

## Software utilizado

- [pymobiledevice3](https://github.com/doronz88/pymobiledevice3) (GPL-3.0) para acceder al iPad y al iPhone
- [Sun Valley ttk theme](https://github.com/rdbende/Sun-Valley-ttk-theme) (MIT) para el diseño
- [tkinterdnd2](https://github.com/Eliav2/tkinterdnd2) para arrastrar y soltar
- [Pillow](https://python-pillow.org/) (MIT-CMU) para imágenes e iconos

## Licencia

[GPL-3.0](LICENSE). Puedes usar, modificar y compartir la app libremente. Si la compartes, el código fuente debe seguir disponible bajo la misma licencia. La app se ofrece sin ninguna garantía.

Este es un proyecto privado sin relación con Apple ni Microsoft. iPad, iPhone e iTunes son marcas de Apple Inc.; Windows es una marca de Microsoft.
