---
name: executive-summary
description: "Genera un resumen ejecutivo HTML de una iniciativa en varias entregas (problema, qué ve el usuario, qué se hará y orden) para confirmarlo en la daily antes de escribir las specs SDD."
library:
  id: f9965760-f383-40f7-b64d-13f09f1b2e6c
---

# Executive Summary Skill

Convierte un plan validado (one-pager, plan por fases o análisis de `requirement-intake`) en una página HTML de una sola lectura que cualquier persona del equipo entiende sin conocer el código. Sirve para presentar la iniciativa en la daily, discutir el orden de las entregas y confirmar el alcance **antes** de escribir specs.

Plantilla: `references/template.html`.

## Cuándo usarla

- La iniciativa se publica en **dos o más entregas** (releases o changes) y el equipo tiene que estar de acuerdo con el orden.
- Hay que justificar el trabajo ante el equipo o un líder: por qué se hace, en qué orden y qué depende de otros.

No hace falta para un cambio de una sola entrega que ya está claro: ahí se pasa directo a la spec.

## Dónde encaja en el flujo SDD

1. Análisis del pedido y plan por fases validado con quien pide (`requirement-intake`, Puerta 1).
2. **Resumen ejecutivo (esta skill)** → se presenta en la daily → el equipo confirma o pide cambios.
3. `general:product` escribe `feature.yaml` y los `change.yaml`.
4. `general:architect` deriva `technical.yaml` y las tareas.

Ninguna spec se escribe antes de que el equipo confirme el resumen. Si en la daily cambia algo (alcance, orden, una cifra), se corrige primero el plan y el resumen, y solo después se escriben las specs.

## Reglas de redacción

El resumen lo leen personas que no conocen el código. Es la regla que más se rompe.

- **Lenguaje de negocio.** Nada de `endpoint`, `token`, `hash`, `flag`, `CSPRNG`, `IDOR`, nombres de tablas o de clases en las frases. Se dice qué pasa: «el servidor no entrega los datos de un conductor a quien no es el dueño de la cuenta», no «se protege `/users/find`». La única excepción es la línea de código del ejemplo (ver abajo).
- **Cada paso dice qué y para qué.** «Limitar los intentos de entrar o de pedir un código: máximo 5 por minuto por número, para frenar a quien prueba códigos al azar», no «Crear la tabla del límite de intentos».
- **Ejemplos reales y verificados.** El ejemplo de «El problema hoy» sale del código, de los datos o de los logs, nunca de memoria. Si no se pudo verificar, se escribe solo lo verificado o se omite. Un ejemplo inventado que alguien desmiente en la daily invalida el resumen entero.
- **Lo que se promete al usuario tiene que estar en el plan.** No escribir «se llena solo» si el plan solo cubre copiar y pegar. Releer cada punto de «Qué cambia para el usuario» contra las tareas.
- **Corto.** Una frase por problema, una línea por «Por qué va aquí», de 4 a 7 pasos por entrega.
- **«New»** marca lo que no existe hoy en el producto. Lo que mejora algo existente va sin etiqueta.
- **TODO.** Una entrega que queda pendiente sin fecha (p. ej. depende de un proveedor sin configurar) lleva la etiqueta `TODO` en su título y una nota que dice qué la destraba.
- **Cifras con su unidad**: «5 intentos por minuto», «vence tras 7 días sin uso», nunca «límite configurable» a secas.

## Estructura de la página

Se rellena `references/template.html` en este orden; los comentarios de la plantilla marcan qué va en cada bloque.

1. **Encabezado**: el cambio en una frase y en cuántas entregas sale.
2. **Qué cambia**: tabla «Hoy → Después», de 4 a 7 temas.
3. **Por qué este orden**: 3 o 4 principios que explican la secuencia (p. ej. «primero los riesgos de hoy», «primero el servidor, después la app»).
4. **Las entregas**, una tarjeta por release con:
   - **El problema hoy**: una frase y un ejemplo real. Opcionalmente una línea de código o log que lo pruebe.
   - **Qué cambia para el usuario**: lo que la persona nota al final, con `New` donde corresponda.
   - **Qué vamos a hacer**: los pasos en orden de ejecución, con estado (`done` ✓, `prog` ◐, `todo` vacío).
   - **Por qué va aquí**: una línea.
   - **Depende de** y **Bloqueos externos**.
   - Nivel de riesgo (`low`, `mid`, `high`) y la entrega más grande resaltada con `card big`.
5. **Riesgos que se cierran** (opcional), en lenguaje simple.
6. **Qué necesitamos de otros equipos**: qué, quién y para qué entrega.
7. **Decisiones tomadas**: lo que se apartó del diseño o del pedido original.

## Procedimiento

1. Leer el plan validado y, si existe, el análisis del estado actual. Si falta el plan por fases, detenerse: esta skill no reemplaza el análisis.
2. Verificar en el código, los datos o los logs cada ejemplo de «El problema hoy». Guardar la ruta o la consulta de donde sale.
3. Copiar `references/template.html` a la ruta de salida y rellenarlo. Mantener los tokens de color de `:root` y su versión oscura; para otra marca, cambiar solo `--accent` y su par oscuro.
4. Revisar cada frase contra las reglas de redacción. Abrirlo en el navegador y comprobar que se lee bien en escritorio y en el celular, en modo claro y oscuro.
5. Entregarlo a quien pidió para la daily, con la ruta del archivo y, si la sesión permite publicar páginas, también un enlace.
6. Con los cambios que pida el equipo, actualizar primero el plan y después el resumen. Cuando el equipo confirme, pasar a `general:product`.

**Ruta de salida**: junto al plan de la feature, `features/<feature>/executive-summary.html` en un registry SDD (o `docs/features/<feature>/executive-summary.html` si el proyecto usa esa raíz). Es un único archivo autocontenido: se abre con doble clic y se comparte tal cual. Solo carga la tipografía de Google Fonts y tiene fuentes de respaldo si no hay conexión.

## Mantenerlo vivo

Durante la ejecución, el resumen sirve como tablero para la daily: al cerrar cada tarea se actualiza su paso en «Qué vamos a hacer» (◐ en curso, ✓ hecho, con el número del PR si ayuda). Cualquier decisión nueva del equipo se refleja también en «Decisiones tomadas» y en las specs.
