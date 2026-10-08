# Archivo de fixtures

Se conservan dos copias completas; no se depende de que los cambios locales estuvieran en Git.

- `2026-09-14-original-fixtures.tar.gz`: 288 archivos originales. El inventario `2026-09-14-original-inventory.json` documenta la recuperación del catálogo anterior y conserva las posiciones y respuestas de contexto modificadas localmente.
- `2026-09-14-recovery/fixtures.tar.gz`: 291 archivos tal como estaban al iniciar esta corrección, incluida la primera migración incompleta y los cambios sin commit. Inventario en `2026-09-14-recovery/inventory.json`.

Ambos inventarios incluyen tamaño y SHA-256 por archivo, además del hash del archivo comprimido. Se comprueba también el contenido de cada miembro del archivo. El inventario anterior tenía un error de transcripción en el hash de `11_associations.json`; la corrección está documentada sin alterar aquel inventario.

Cada archivo comprimido ocupa aproximadamente 211 MiB. Antes de publicarlos en un repositorio remoto será necesario decidir almacenamiento de archivos grandes (por ejemplo, LFS o almacenamiento de artefactos). Esta entrega los conserva localmente; no configura ni sube datos a un servicio externo.

El importador ordinario solo lee los nombres explícitos de `content/fixtures/`. No carga este directorio ni busca JSON recursivamente.

Validación local: `uv run --directory backend python scripts/validate_connected_release.py --archives`.
