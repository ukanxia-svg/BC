def validate_json(data):
    """
    Valida que todos los campos en el JSON que contienen datos no sean vacíos ni nulos.
    
    :param data: El JSON a validar.
    :return: Tuple (bool, list) donde el primer valor indica si la validación fue exitosa 
             y el segundo es una lista con los campos incorrectos si la validación falla.
    """
    errors = []
    _validate_fields(data, "", errors)
    return len(errors) == 0, errors

def _validate_fields(data, path, errors):
    """Valida campos recursivamente según el tipo de dato."""
    if isinstance(data, dict):
        _validate_dict(data, path, errors)
    elif isinstance(data, list):
        _validate_list(data, path, errors)


def _validate_dict(data, path, errors):
    """Valida un diccionario recursivamente."""
    for key, value in data.items():
        current_path = _build_path(path, key)
        
        if _is_container_type(value):
            _validate_fields(value, current_path + ".", errors)
        elif _should_validate_value(value):
            if _is_empty_string(value):
                errors.append(current_path)


def _validate_list(data, path, errors):
    """Valida una lista recursivamente."""
    for index, item in enumerate(data):
        index_path = path + f"{index}."
        _validate_fields(item, index_path, errors)


def _build_path(path, key):
    """Construye el path actual para el campo."""
    return f"{path}{key}"


def _is_container_type(value):
    """Determina si el valor es un contenedor (dict o list)."""
    return isinstance(value, (dict, list))


def _should_validate_value(value):
    """Determina si el valor debe ser validado."""
    return value is not None


def _is_empty_string(value):
    """Determina si el valor es una cadena vacía."""
    return isinstance(value, str) and value.strip() == ""