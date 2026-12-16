"""Herramientas de prueba de los kits de INGOL, para proyectos en Python.

Las instrucciones (qué buscar, cuándo, cómo reportar) están en
`kits/skills/` y valen para cualquier lenguaje. Esto es sólo la parte que
ahorra escribir las pruebas desde cero en Python:

- `fallas`: cortar una operación en cada frontera de escritura;
- `intercalar`: forzar dos operaciones a intercalarse en cada orden;
- `variantes`: formas equivalentes y entradas hostiles;
- `resultado`: controles mecánicos del resultado de una app de IA y corpus;
- `vueltas`: la regla seguir / preguntar / parar del afinado por vueltas, su registro y su página;
- `marcas`: la marca naranja «elemento a confirmar» y la revisión de las páginas.

Sin dependencias fuera de la biblioteca estándar. Python 3.11 o más nuevo.
"""

__all__ = ["fallas", "intercalar", "variantes", "resultado", "vueltas", "marcas"]
