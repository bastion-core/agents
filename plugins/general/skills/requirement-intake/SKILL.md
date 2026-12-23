---
name: requirement-intake
description: "Analiza un pedido crudo (lista de tareas, ticket, mensaje) antes de especificarlo: lo parte en requisitos, verifica contra codigo, registry y datos que existe hoy, define que se hara en un one-pager que valida quien pide y solo entonces encadena product -> architect -> spec-reviewer y pide el GO antes del codigo."
library:
  id: 5997b89e-4c6c-4698-989a-f08dccb78d70
---

# Requirement Intake Skill

Convierte un pedido en lenguaje natural en un insumo verificado para el agente `product`. Existe porque los agentes de specs trabajan con lo que reciben: con una frase de ticket derivan supuestos que nadie valido; con un analisis verificado y decisiones cerradas producen la spec correcta a la primera.

Usarla cuando un pedido sin especificar tiene que llegar al registry SDD. No hace falta si ya hay un insumo completo y validado: entonces se invoca `product` directamente.

## Reglas

- **Dos puertas.** Ninguna spec antes de que quien pide valide el one-pager (Puerta 1). Ningun codigo antes del GO explicito sobre las specs ya validadas (Puerta 2).
- **Verificar, no recordar.** Cada afirmacion sobre el sistema sale del codigo, el registry o los datos, con `ruta:linea`. Lo que no se pudo verificar se marca como supuesto.
- **Preguntar solo lo que cambia dinero, alcance o el contrato entre servicios.** Para lo demas, elegir la opcion mas conservadora y declararla como supuesto, con lo que costaria cambiarla.
- **Lenguaje de negocio en el one-pager.** Rutas, clases y casos borde van al apendice tecnico, que es lo que leen los agentes.
- **Pasos como acciones.** "El backend cancela la reserva y avisa al conductor", no "la reserva queda cancelada". Un paso escrito como estado parece una consecuencia y nadie lo implementa.

## Procedimiento

### 1. Desglosar el pedido

Copiar el pedido literal y partirlo en requisitos atomicos (`R1`, `R2`, ...). Clasificar cada uno:

| Tipo | Que implica |
|------|-------------|
| Funcionalidad nueva | Probablemente `feature.yaml` nuevo |
| Cambio a algo existente | `change.yaml` bajo la feature que ya lo cubre |
| Investigacion o bug | Diagnosticar con datos antes de especificar: el arreglo depende de la causa |
| Regla transversal | Afecta a otros requisitos (p.ej. "notificar cuando..."); se especifica junto a los que la disparan |

Anotar las dependencias entre requisitos.

### 2. Investigar el estado actual

Por requisito, y en paralelo por repositorio (subagentes de solo lectura si hay varios repos):

- **Codigo**: que existe hoy (modelos, endpoints, pantallas, jobs, integraciones externas). Leer la rama de integracion del repo (`origin/staging` o la que corresponda), no una rama local vieja.
- **Registry**: features y changes que ya cubren o rozan el requisito, con su estado y tareas pendientes. Si ya existe, el trabajo es un change sobre esa feature, nunca una feature duplicada.
- **Datos**: para investigaciones y bugs, consultar los datos reales (BD, logs, analitica) para confirmar o descartar hipotesis.
- **Sistemas externos**: lo que se afirme de un tercero (API, SDK) se verifica en su documentacion o SDK.

Resultado por requisito: que existe, que falta y, si es un bug, la causa o las hipotesis que quedan.

### 3. Definir que se hara

Por requisito: interpretacion en una frase, comportamiento visible y quien lo usa, reglas de negocio, que queda fuera, repos afectados, riesgos. Clasificar cada decision como **cerrada**, **supuesto declarado** o **pregunta bloqueante**; las preguntas llevan opciones y una recomendacion.

### 4. Agrupar en specs

- Feature existente -> `change.yaml` nuevo en `features/<feature>/changes/v<n>-<slug>/`.
- Sin feature padre -> `feature.yaml` nuevo.
- Un change por entrega coherente: no meter todo en uno ni partir un mismo comportamiento en dos. Fijar el orden y las dependencias entre changes.

### 5. Escribir el one-pager

Con `references/one-pager.template.md`. Debe caber en una pagina sin el apendice y terminar en fases con tareas por repo. Si va a circular entre varias personas, publicarlo como documento compartible; si no, presentarlo en el chat.

### 6. Puerta 1: validar con quien pide

Resolver las preguntas bloqueantes y actualizar el one-pager con las respuestas. Sin esta validacion no se pasa al paso 7.

### 7. Encadenar los agentes

Siempre en secuencia, porque `architect` consume lo que produce `product`. Por cada spec, en orden de dependencias:

1. Guardar el `brief.md` del change en su directorio del registry: el tramo del one-pager que le toca, con las decisiones ya cerradas y el apendice tecnico verificado.
2. Invocar `general:product` con la **ruta exacta** de salida, si es feature o change (y su feature padre) y el brief como insumo unico. El agente asume `docs/features/` por defecto, asi que en un registry con `features/` en la raiz hay que darle la ruta. Con el insumo completo no pregunta.
3. Invocar `general:architect` con la spec resultante y el brief, para que derive el technical y las tasks con su `assigned_subagent`.
4. Validar con la skill `spec-reviewer` y, si el registry tiene validador propio (p.ej. `python3 scripts/validate.py`), tambien con el. Corregir hasta 0 errores.
5. Revisar a mano que la spec respeta las decisiones del one-pager. Si un agente contradice una decision, se corrige la spec, no la decision.

### 8. Puerta 2: pedir el GO

Resumir a quien pide las specs creadas (rutas), las tareas por repo y su orden, y los supuestos que quedaron. Proponer la rama y el commit del registry segun la skill `github-workflow`. Esperar el GO explicito antes de escribir codigo.
