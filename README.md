# Sticker Audio Maker — primera versión

## Qué hace
- Recibe un video subido desde el teléfono.
- Recibe un enlace de YouTube.
- Permite seleccionar el inicio y final de cada fragmento.
- Descarga/procesa el audio en el servidor y mezcla ambos fragmentos.
- Exporta un MP4 cuadrado de hasta 30 segundos.

## Limitación importante
Esta versión **no genera el Sound Sticker nativo de WhatsApp** (el sticker tradicional con el icono de audio). Exporta un MP4 con imagen y sonido para compartir. WhatsApp no ofrece una API pública documentada para que una web externa cree y envíe ese formato nativo.

## Requisitos para publicarla
Se necesita un servidor con Docker, FFmpeg y acceso saliente a YouTube. No funciona como una simple página estática de iPhone porque el procesamiento se hace en el servidor.

## Ejecutar localmente
```bash
docker build -t sticker-audio-maker .
docker run --rm -p 8000:8000 sticker-audio-maker
```
Abrir `http://localhost:8000`.

## Publicación
Subir esta carpeta a un proveedor que admita Docker y almacenamiento temporal. Configurar HTTPS, límites de tamaño, autenticación, borrado automático de archivos, cuotas y protección contra abuso antes de hacerla pública.

## Uso responsable
Descargá y reutilizá únicamente contenido que tengas derecho a usar y respetá las condiciones de YouTube. No publiques un servidor abierto sin límites de tamaño, autenticación y limpieza de archivos.
