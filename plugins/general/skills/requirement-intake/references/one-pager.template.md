# <Titulo del pedido>

Pedido por: <persona o area> · Fecha: <AAAA-MM-DD> · Repos: <repos afectados>

## En una frase

<Que problema se resuelve y para quien.>

## Que se pide

| ID | Pedido (literal) | Tipo |
|----|------------------|------|
| R1 | ... | Funcionalidad nueva / Cambio / Investigacion / Regla transversal |

## Como esta hoy

Por requisito, dos a cuatro lineas: que existe, que falta y, si es un bug, la causa encontrada.

## Que se hara

Por requisito: quien lo usa, que ve o que hace, y las reglas de negocio.

## Que no se hara en esta entrega

- ...

## Decisiones

| Tema | Decision | Estado | Coste de cambiarla |
|------|----------|--------|--------------------|
| ... | ... | Cerrada / Supuesto / Pregunta | ... |

## Preguntas abiertas

Solo las que cambian dinero, alcance o el contrato entre servicios. Cada una con opciones y una recomendacion.

## Specs propuestas

| Spec | Ruta en el registry | Cubre | Depende de |
|------|---------------------|-------|------------|
| change | `features/<feature>/changes/v<n>-<slug>/` | R1, R3 | - |

## Fases y tareas

**Fase 1 - <nombre>**
- [ ] `<repo>` - <tarea>

## Apendice tecnico

Hechos verificados para los agentes, con `ruta:linea`: modelos, endpoints, pantallas, integraciones, consultas de datos usadas en el diagnostico.
