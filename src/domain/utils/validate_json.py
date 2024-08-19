def validate_json(data):
    """
    Valida que todos los campos en el JSON que contienen datos no sean vacíos ni nulos.
    :param data: El JSON a validar.
    :return: Tuple (bool, list) donde el primer valor indica si la validación fue exitosa y el segundo es una lista
             con los campos incorrectos si la validación falla.
    """
    errors = []

    def validate_fields(data, path=""):
        if isinstance(data, dict):
            for key, value in data.items():
                current_path = f"{path}{key}"
                if isinstance(value, (dict, list)):
                    validate_fields(value, current_path + ".")
                elif value is not None:
                    if isinstance(value, str) and value.strip() == "":
                        errors.append(current_path)
        elif isinstance(data, list):
            for index, item in enumerate(data):
                validate_fields(item, path + f"{index}.")

    # Iniciar la validación
    validate_fields(data)

    # Retornar True si no hay errores, False y la lista de errores si hay problemas
    return (len(errors) == 0), errors
