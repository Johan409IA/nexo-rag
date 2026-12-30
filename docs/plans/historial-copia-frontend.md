# Historial local y copia de respuestas

El frontend conserva los turnos en `localStorage`, con sus preguntas, respuestas y fuentes, para recuperarlos en el mismo navegador y dispositivo. La interfaz permite borrarlos tras una confirmación y avisa si el almacenamiento falla. Una consulta pendiente al recargar se presenta como interrumpida y puede reintentarse.

Cada respuesta se puede copiar como texto Markdown junto con curso, documento y página de sus fuentes. El usuario recibe confirmación o un aviso si falla el acceso al portapapeles.

El historial es local y no se envía a la API: cada pregunta sigue siendo independiente. No se añaden dependencias ni se modifica el contrato del backend.
