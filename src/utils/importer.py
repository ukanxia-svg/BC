import importlib
import pkgutil
import pathlib
import fnmatch

def import_all_modules_in_path(path: str, package: str, filename_pattern: str = "*.py"):
    """
    Importa dinámicamente todos los módulos en un paquete que coincidan con el patrón.

    Args:
        path (str): Ruta física del paquete (ej: "domain/ports/repositories").
        package (str): Nombre del paquete Python (ej: "domain.ports.repositories").
        filename_pattern (str): Patrón de archivo a importar (ej: "*_port.py" o "*_repository.py").
    """
    package_dir = pathlib.Path(path)

    if not package_dir.exists():
        raise Exception(f"Path not found: {path}")

    for module_info in pkgutil.iter_modules([str(package_dir)]):
        # Saltamos carpetas
        if module_info.ispkg:
            continue

        # Filtramos por patrón de nombre
        filename = module_info.name + ".py"
        if not fnmatch.fnmatch(filename, filename_pattern):
            continue

        # Construimos el nombre completo del módulo
        full_module_name = f"{package}.{module_info.name}"

        try:
            importlib.import_module(full_module_name)
            print(f"✅ Importado dinámicamente: {full_module_name}")
        except Exception as e:
            print(f"⚠️ Error al importar {full_module_name}: {e}")
