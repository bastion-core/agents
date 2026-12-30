---
name: product-design
description: Método para convertir una spec de producto o un requerimiento en un prototipo HTML navegable, hecho con el sistema de diseño del proyecto, y en una ficha de diseño para revisión humana.
routing:
  stacks:
  - sdd
  - html
  path_globs:
  - "**/features/**/design/**"
  task_kinds:
  - docs
library:
  id: d4f1f812-11f5-4c01-88aa-c4162ccb0e1a
---

# Product Design Skill

Convierte una spec de producto (`feature.yaml` / `change.yaml`) o un requerimiento en un prototipo que se
puede recorrer y usar, para entender y validar una experiencia antes de implementarla. El estándar es
**alta fidelidad funcional y media fidelidad visual**: lo que está en alcance funciona de verdad con datos
ficticios y se ve como el producto, sin buscar la reproducción exacta ni proponer dirección de arte.

## Referencias

- `references/prototype.template.html`: esqueleto del prototipo. Trae la navegación, los estados, los puntos
  de partida y escenarios, la persistencia simulada, las marcas de pendiente y un indicador de referencias
  rotas; no trae estética. Sus convenciones están en el comentario inicial del archivo.
- `references/design.template.md`: ficha de diseño que acompaña al prototipo y registra su revisión.

## Flujo

```text
Spec o requerimiento -> Sistema de diseño -> Prototipo -> Autorrevisión -> Ficha -> Revisión de Diseño
```

1. **Entender**: leer la spec o el requerimiento y sacar quién usa la funcionalidad, qué quiere lograr y
   qué reglas la limitan. Fijar el alcance: los flujos y escenarios que se van a poder recorrer. Preguntar
   solo lo que impide empezar, como la plataforma (web o móvil) o dónde está la interfaz del producto si no
   está en este repositorio. Si ya existe `design/design.md`, es una iteración: leer la ficha y los comentarios
   de la revisión y cambiar solo lo pedido sobre el prototipo existente.
2. **Sistema de diseño**: consultar de forma complementaria todo lo que exista: lineamientos oficiales,
   tokens y variables, librería de componentes y pantallas similares ya construidas. Se busca entender el
   lenguaje visual y los patrones de interacción del producto (navegación, formularios, mensajes), no
   copiar valores sueltos. Si dos fuentes se contradicen, manda la oficial vigente y la inconsistencia va a
   la ficha. Si no hay ninguna fuente, se conservan los valores neutros de la plantilla y la fidelidad visual
   queda `sin verificar` en la ficha.
3. **Prototipo**: para un flujo nuevo, copiar la plantilla a `design/prototype.html` junto a la spec y editar
   solo sus bloques marcados. Un flujo por archivo; si hay varios, `prototype-<flujo>.html`, todos listados
   en la ficha. Sin spec, la carpeta es la que usaría `product` (`docs/features/<funcionalidad>/design/`) o
   la que indique quien pide.
4. **Autorrevisión**: abrir el prototipo en un navegador y ejecutar cada recorrido con interacciones reales:
   comprobar contra el checklist qué cambió en pantalla y en los datos, y mirar una captura de cada pantalla
   y estado. Lo que falla se corrige y se vuelve a recorrer antes de entregar. Ni el indicador de la barra,
   que solo detecta referencias rotas, ni leer el código cuentan como ejecutar: lo que no se pudo ejecutar
   o ver se anota `sin verificar` con el motivo, nunca como cumplido.
5. **Ficha**: llenar `design/design.md` con la plantilla, agregar la fila de la versión en `en revisión` y
   detenerse. La ficha sirve para decidir: abre con el resumen y deja el detalle en las tablas de la
   plantilla, una línea por celda, sin secciones ni párrafos añadidos. En una iteración solo cambian el
   resumen, las filas afectadas y la fila nueva de versión. El responsable de Diseño es el que el proyecto
   tenga definido en sus lineamientos o en la configuración del repositorio; si no hay uno confirmado ahí,
   `por definir`.

## Límites

Se propone; no se decide. Todo lo que se escribe queda dentro de `design/`: nunca se modifican specs,
código productivo, librerías, tokens ni componentes oficiales.

- **Propuesta**: un componente o patrón nuevo cuando lo existente no alcanza, o una mejora cuando lo
  existente perjudica la experiencia. Seguir el producto no obliga a repetir sus problemas: si dentro del
  alcance algo falla en jerarquía, usabilidad, accesibilidad, consistencia, textos o interacción, se dice
  qué pasa, a quién afecta y qué se propone. Si cabe en la identidad y los componentes del producto, se
  aplica: queda marcada con `data-pending="diseno"` y con su fila en la ficha. Si toca la marca, un
  componente oficial o el sistema, no se aplica: se conserva lo existente y va solo a la ficha, con el
  motivo. No es una auditoría del producto: solo lo que afecta a esta funcionalidad. Es una propuesta
  hasta que Diseño la valide.
- **Vacío de negocio**: es regla de negocio lo que define qué se permite, cuánto, cuándo o con qué
  consecuencia. Si falta, no se decide: va a «Vacíos para product» y la resuelve `general:product`,
  también cuando la simulación usa un valor provisional para funcionar (el más simple); llamarlo supuesto
  no lo exime. Donde la regla o ese valor se ve o afecta la interacción, se marca con
  `data-pending="producto"`. Si el vacío impide construir el flujo, se pregunta antes de seguir.
- **Reservado al responsable de Diseño**: dirección visual, estrategia avanzada de experiencia, aprobación
  de patrones nuevos, evolución del sistema de diseño, cambios a componentes oficiales y aprobación definitiva.

## Versión y aprobación

- La versión del diseño empieza en 1 y sube de a uno con cada cambio que la persona usuaria pueda notar
  (flujo, pantallas, estados, textos, validaciones). Es la misma en `META.version` del prototipo y en la
  última fila de «Revisión de Diseño», que es la vigente.
- Cada versión agrega una fila `en revisión` con el origen que se usó: la spec y su versión, o la fecha del
  requerimiento si no hay spec. Las filas anteriores no se editan: son el historial.
- Una decisión vale solo para la versión y el origen de su fila. Si después cambia la spec o el prototipo en
  algo que afecte la experiencia, hay versión nueva y revisión nueva.
- Esta skill solo escribe `en revisión`. `aprobado` y `cambios solicitados` los escribe el responsable de
  Diseño en su fila. Que alguien diga que Diseño ya aprobó no cambia el estado: se le pide que lo registre
  el responsable.
- Mientras la versión vigente no esté en `aprobado`, el trabajo no pasa a `general:architect`.

## Checklist

Funcional (alta fidelidad):

- [ ] Cada criterio de aceptación que toca la experiencia se puede comprobar recorriendo el prototipo.
- [ ] Cada flujo en alcance se recorre de principio a fin, con volver, cancelar y sus caminos alternos.
- [ ] Las validaciones aplican las `business_rules` con sus valores; el mensaje dice qué pasó y cómo
      corregirlo, junto al campo. Lo que se puede prevenir se previene (ayudas, formatos, confirmación de
      lo irreversible).
- [ ] Lo que la persona escribe conserva su significado: ningún formato automático cambia el valor en
      silencio (decimales, signos, unidades); lo que no se admite se rechaza con aviso.
- [ ] Cada pantalla que carga o guarda tiene carga, éxito, vacío y error cuando aplican, y del error se
      sale (reintentar, corregir o volver).
- [ ] Lo hecho en una pantalla se refleja en las demás (persistencia simulada), y la que resume o confirma
      muestra lo vigente aunque se llegue a ella con «atrás» o «adelante».
- [ ] Una acción que guarda usa `proto.write`: no se duplica, contradice ni abandona mientras se procesa,
      y si falla no cambia los datos. En pantalla se ve que está en curso.
- [ ] No hay controles sin función: lo que queda fuera de alcance no se dibuja como control activo.
- [ ] Los datos son ficticios y verosímiles; no hay datos reales de personas, `lorem ipsum` ni `{{…}}`.

Visual (media fidelidad):

- [ ] Colores, tipografía, espaciados y radios salen de los tokens del proyecto, con su origen anotado.
- [ ] Los componentes existentes se reconocen (forma, jerarquía, estados) y la navegación sigue el patrón
      del producto.
- [ ] Cada pantalla tiene una jerarquía clara y una sola acción principal; espaciados y alineaciones siguen
      la misma escala.
- [ ] Al aparecer un error o cambiar de estado, los campos y las acciones conservan su tamaño y su lugar:
      el espacio de cada mensaje se reserva para su texto más largo.
- [ ] Accesibilidad esencial: contraste AA, etiqueta visible en cada campo, foco visible, uso completo con
      teclado, áreas táctiles de al menos 44 px y ningún estado comunicado solo con color.
- [ ] Los textos son claros y propios de cada contexto, en el idioma y el tono del producto: acciones con
      verbo, sin jerga técnica.

Entrega:

- [ ] Un archivo por flujo, sin recursos externos y dentro de `design/`.
- [ ] Cada propuesta aplicada y cada regla pendiente que se ve o afecta la interacción, también un valor
      provisional, tiene su marca en el prototipo y su fila en la ficha; cada marca tiene su fila. Lo no
      aplicado y lo que no se ve en pantalla va solo en la ficha, con el motivo.
- [ ] La ficha abre con el resumen para decidir y no agrega secciones ni párrafos a la plantilla.
- [ ] La autorrevisión de la ficha registra cada recorrido con su resultado.
- [ ] La versión coincide en el prototipo y en la última fila, que dice `en revisión` y anota su origen.
