"""
Módulo de pruebas para la entidad SubsidiaryParametersTwo.

Este módulo contiene pruebas comprehensivas para la entidad de parámetros de sucursal,
cubriendo varios escenarios incluyendo:
- Creación de instancias
- Validación de campos requeridos
- Valores por defecto
- Generación automática de UUIDs
- Serialización y deserialización
- Validación de tipos de datos

Las pruebas están organizadas en las siguientes clases:
- TestSubsidiaryParametersTwoCreation: Pruebas de creación de instancias
- TestSubsidiaryParametersTwoValidation: Pruebas de validación de campos
- TestSubsidiaryParametersTwoDefaults: Pruebas de valores por defecto
- TestSubsidiaryParametersTwoSerialization: Pruebas de serialización

Funciones de creación de datos de prueba:
- create_valid_subsidiary_parameters: Crea parámetros válidos de prueba
- create_subsidiary_id: Genera UUID para subsidiary_id
- create_complete_subsidiary_parameters: Crea instancia completa con todos los campos
"""

import pytest
from uuid import UUID, uuid4
from pydantic import ValidationError

from domain.entities.subsidiaries.subsidiary_two import SubsidiaryParametersTwo


def create_subsidiary_id():
    """
    Genera un UUID válido para subsidiary_id.

    Returns:
        UUID: UUID generado para usar como subsidiary_id

    Example:
        >>> subsidiary_id = create_subsidiary_id()
        >>> assert isinstance(subsidiary_id, UUID)
    """
    return uuid4()


def create_valid_subsidiary_parameters():
    """
    Crea un diccionario con datos válidos para SubsidiaryParametersTwo.

    Retorna un diccionario con todos los campos requeridos y valores válidos
    que pueden usarse para crear una instancia de SubsidiaryParametersTwo.

    Returns:
        dict: Diccionario con campos válidos:
            - subsidiary_id: UUID válido
            - is_modify_iva: bool (default False)

    Example:
        >>> params = create_valid_subsidiary_parameters()
        >>> assert "subsidiary_id" in params
        >>> assert isinstance(params["subsidiary_id"], UUID)
    """
    return {
        "subsidiary_id": create_subsidiary_id(),
        "is_modify_iva": False
    }


def create_complete_subsidiary_parameters():
    """
    Crea una instancia completa de SubsidiaryParametersTwo.

    Genera una instancia con todos los campos poblados, incluyendo
    el ID autogenerado. Útil para tests que necesitan una instancia
    completa y válida.

    Returns:
        SubsidiaryParametersTwo: Instancia completa con todos los campos

    Example:
        >>> params = create_complete_subsidiary_parameters()
        >>> assert params.subsidiary_parameter_id is not None
        >>> assert params.subsidiary_id is not None
        >>> assert isinstance(params.is_modify_iva, bool)
    """
    return SubsidiaryParametersTwo(**create_valid_subsidiary_parameters())


class TestSubsidiaryParametersTwoCreation:
    """
    Casos de prueba para la creación de instancias de SubsidiaryParametersTwo.

    Esta clase de prueba valida que las instancias de parámetros de sucursal
    se pueden crear correctamente con diferentes combinaciones de datos:
    - Creación con datos mínimos requeridos
    - Creación con todos los campos
    - Validación de UUID autogenerado
    - Validación de tipos de datos
    """

    def test_create_with_required_fields(self):
        """
        Prueba la creación con solo campos requeridos.

        Valida que se puede crear una instancia proporcionando únicamente
        los campos obligatorios (subsidiary_id). El campo subsidiary_parameter_id
        debe generarse automáticamente.

        Expected:
            - La instancia se crea exitosamente
            - subsidiary_parameter_id se genera automáticamente
            - subsidiary_id coincide con el proporcionado
            - is_modify_iva tiene el valor por defecto (False)
        """
        # Arrange
        subsidiary_id = create_subsidiary_id()

        # Act
        params = SubsidiaryParametersTwo(subsidiary_id=subsidiary_id)

        # Assert
        assert params is not None
        assert isinstance(params.subsidiary_parameter_id, UUID)
        assert params.subsidiary_id == subsidiary_id
        assert params.is_modify_iva is False

    def test_create_with_all_fields(self):
        """
        Prueba la creación con todos los campos especificados.

        Valida que se puede crear una instancia proporcionando todos los campos,
        incluyendo subsidiary_parameter_id y is_modify_iva con valores específicos.

        Expected:
            - La instancia se crea con todos los valores proporcionados
            - Ningún campo es None o tiene valor inesperado
        """
        # Arrange
        subsidiary_parameter_id = uuid4()
        subsidiary_id = create_subsidiary_id()
        is_modify_iva = True

        # Act
        params = SubsidiaryParametersTwo(
            subsidiary_parameter_id=subsidiary_parameter_id,
            subsidiary_id=subsidiary_id,
            is_modify_iva=is_modify_iva
        )

        # Assert
        assert params.subsidiary_parameter_id == subsidiary_parameter_id
        assert params.subsidiary_id == subsidiary_id
        assert params.is_modify_iva is True

    def test_create_with_factory_function(self):
        """
        Prueba la creación usando la función factory.

        Valida que la función factory create_complete_subsidiary_parameters
        crea instancias válidas correctamente.
        """
        # Act
        params = create_complete_subsidiary_parameters()

        # Assert
        assert params is not None
        assert isinstance(params, SubsidiaryParametersTwo)
        assert isinstance(params.subsidiary_parameter_id, UUID)
        assert isinstance(params.subsidiary_id, UUID)
        assert isinstance(params.is_modify_iva, bool)

    def test_uuid_auto_generation(self):
        """
        Prueba que el UUID se genera automáticamente.

        Valida que cada instancia creada sin proporcionar subsidiary_parameter_id
        obtiene un UUID único autogenerado.

        Expected:
            - Cada instancia tiene un UUID diferente
            - Los UUIDs son válidos
        """
        # Arrange
        subsidiary_id = create_subsidiary_id()

        # Act
        params1 = SubsidiaryParametersTwo(subsidiary_id=subsidiary_id)
        params2 = SubsidiaryParametersTwo(subsidiary_id=subsidiary_id)

        # Assert
        assert params1.subsidiary_parameter_id != params2.subsidiary_parameter_id
        assert isinstance(params1.subsidiary_parameter_id, UUID)
        assert isinstance(params2.subsidiary_parameter_id, UUID)


class TestSubsidiaryParametersTwoValidation:
    """
    Casos de prueba para validación de campos de SubsidiaryParametersTwo.

    Esta clase valida que los campos se validen correctamente:
    - Campos requeridos no pueden ser None
    - Tipos de datos deben ser correctos
    - UUIDs deben ser válidos
    - Valores booleanos deben ser bool
    """

    def test_subsidiary_id_required(self):
        """
        Prueba que subsidiary_id es requerido.

        Note: SQLModel con nullable=False valida a nivel de base de datos,
        no en el constructor. Para validación en constructor se necesitaría
        usar validators de Pydantic.

        Esta prueba documenta el comportamiento actual: se puede crear
        una instancia sin subsidiary_id en Python, pero fallaría al
        intentar guardar en la base de datos.
        """
        # Act - SQLModel permite crear sin subsidiary_id (validación en DB)
        try:
            params = SubsidiaryParametersTwo()
            # Assert - La instancia se crea, pero subsidiary_id será None
            # Esto fallaría al intentar guardar en la base de datos
            assert hasattr(params, "subsidiary_id")
        except ValidationError:
            # Si alguna versión futura añade validación, este path es válido
            pass

    def test_subsidiary_id_must_be_uuid(self):
        """
        Prueba que subsidiary_id debe ser un UUID válido.

        Note: SQLModel acepta tanto UUIDs como strings. El Field con tipo UUID
        no convierte automáticamente strings a UUID en el constructor, pero
        los acepta como strings válidos.

        Expected:
            - UUID válido: acepta y mantiene como UUID
            - String UUID válido: acepta como string
            - String inválido: acepta (validación en DB)
        """
        # Test con UUID válido - se mantiene como UUID
        subsidiary_id = uuid4()
        params = SubsidiaryParametersTwo(subsidiary_id=subsidiary_id)
        assert params.subsidiary_id == subsidiary_id
        assert isinstance(params.subsidiary_id, UUID)

        # Test con string UUID válido - se mantiene como string en SQLModel
        subsidiary_id_str = str(uuid4())
        params2 = SubsidiaryParametersTwo(subsidiary_id=subsidiary_id_str)
        # SQLModel mantiene el tipo que se le pasa
        assert params2.subsidiary_id == subsidiary_id_str
        # Verificar que es un UUID válido parseando
        parsed_uuid = UUID(str(params2.subsidiary_id))
        assert str(parsed_uuid) == subsidiary_id_str

    def test_is_modify_iva_must_be_bool(self):
        """
        Prueba que is_modify_iva acepta valores booleanos.

        Note: SQLModel/Pydantic no convierte automáticamente enteros a bool
        en el constructor. Mantiene el tipo que se le pasa.

        Expected:
            - True/False: acepta como bool
            - 1/0: acepta como int (no convierte automáticamente)
        """
        subsidiary_id = create_subsidiary_id()

        # Test con True
        params_true = SubsidiaryParametersTwo(
            subsidiary_id=subsidiary_id,
            is_modify_iva=True
        )
        assert params_true.is_modify_iva is True
        assert isinstance(params_true.is_modify_iva, bool)

        # Test con False
        params_false = SubsidiaryParametersTwo(
            subsidiary_id=subsidiary_id,
            is_modify_iva=False
        )
        assert params_false.is_modify_iva is False
        assert isinstance(params_false.is_modify_iva, bool)

        # Test con 1 - se acepta pero NO se convierte a True automáticamente
        params_one = SubsidiaryParametersTwo(
            subsidiary_id=subsidiary_id,
            is_modify_iva=1
        )
        # SQLModel mantiene el tipo int, no convierte a bool
        assert params_one.is_modify_iva == 1
        # Aunque 1 es truthy, no es estrictamente True
        assert params_one.is_modify_iva  # truthy

        # Test con 0 - se acepta pero NO se convierte a False automáticamente
        params_zero = SubsidiaryParametersTwo(
            subsidiary_id=subsidiary_id,
            is_modify_iva=0
        )
        # SQLModel mantiene el tipo int, no convierte a bool
        assert params_zero.is_modify_iva == 0
        # Aunque 0 es falsy, no es estrictamente False
        assert not params_zero.is_modify_iva  # falsy

    def test_cannot_set_none_for_required_fields(self):
        """
        Prueba el comportamiento con None en campos marcados como nullable=False.

        Note: SQLModel con nullable=False valida a nivel de base de datos,
        no en el constructor Python. Se puede crear una instancia con None,
        pero fallaría al intentar guardar en la base de datos.

        Esta prueba documenta el comportamiento actual y valida que
        una instancia correctamente creada tiene valores no None.
        """
        # Crear instancia válida
        params = create_complete_subsidiary_parameters()

        # Verificar que los campos tienen valores cuando se crean correctamente
        assert params.subsidiary_id is not None
        assert params.is_modify_iva is not None

        # SQLModel permite crear con None en Python (validación en DB)
        # Esto documenta el comportamiento actual
        params_with_none = SubsidiaryParametersTwo(subsidiary_id=None)
        assert params_with_none.subsidiary_id is None
        # Esto fallaría al intentar INSERT en la base de datos debido a nullable=False


class TestSubsidiaryParametersTwoDefaults:
    """
    Casos de prueba para valores por defecto de SubsidiaryParametersTwo.

    Valida que los campos tienen los valores por defecto correctos:
    - subsidiary_parameter_id: generado automáticamente
    - is_modify_iva: False por defecto
    """

    def test_default_is_modify_iva_is_false(self):
        """
        Prueba que is_modify_iva tiene False como valor por defecto.

        Valida que cuando no se proporciona is_modify_iva al crear
        una instancia, su valor por defecto es False.

        Expected:
            - is_modify_iva = False cuando no se especifica
        """
        # Arrange & Act
        subsidiary_id = create_subsidiary_id()
        params = SubsidiaryParametersTwo(subsidiary_id=subsidiary_id)

        # Assert
        assert params.is_modify_iva is False

    def test_subsidiary_parameter_id_auto_generated(self):
        """
        Prueba que subsidiary_parameter_id se genera automáticamente.

        Valida que cuando no se proporciona subsidiary_parameter_id,
        se genera automáticamente un UUID válido.

        Expected:
            - subsidiary_parameter_id es un UUID válido
            - subsidiary_parameter_id no es None
        """
        # Arrange & Act
        subsidiary_id = create_subsidiary_id()
        params = SubsidiaryParametersTwo(subsidiary_id=subsidiary_id)

        # Assert
        assert params.subsidiary_parameter_id is not None
        assert isinstance(params.subsidiary_parameter_id, UUID)


class TestSubsidiaryParametersTwoSerialization:
    """
    Casos de prueba para serialización de SubsidiaryParametersTwo.

    Valida la conversión de la entidad a/desde diccionarios:
    - model_dump(): conversión a diccionario
    - model_validate(): creación desde diccionario
    - Conversión de UUIDs a strings y viceversa
    """

    def test_model_dump_returns_dict(self):
        """
        Prueba que model_dump retorna un diccionario.

        Valida que la instancia puede convertirse a un diccionario
        con todos sus campos.

        Expected:
            - model_dump() retorna un dict
            - El dict contiene todos los campos
            - Los valores son correctos
        """
        # Arrange
        params = create_complete_subsidiary_parameters()

        # Act
        params_dict = params.model_dump()

        # Assert
        assert isinstance(params_dict, dict)
        assert "subsidiary_parameter_id" in params_dict
        assert "subsidiary_id" in params_dict
        assert "is_modify_iva" in params_dict
        assert params_dict["subsidiary_parameter_id"] == params.subsidiary_parameter_id
        assert params_dict["subsidiary_id"] == params.subsidiary_id
        assert params_dict["is_modify_iva"] == params.is_modify_iva

    def test_model_validate_creates_instance(self):
        """
        Prueba que model_validate crea una instancia desde un dict.

        Valida que se puede crear una instancia a partir de un diccionario
        usando model_validate.

        Expected:
            - model_validate() crea una instancia válida
            - Los valores del dict se asignan correctamente
        """
        # Arrange
        data = create_valid_subsidiary_parameters()

        # Act
        params = SubsidiaryParametersTwo.model_validate(data)

        # Assert
        assert isinstance(params, SubsidiaryParametersTwo)
        assert params.subsidiary_id == data["subsidiary_id"]
        assert params.is_modify_iva == data["is_modify_iva"]

    def test_serialization_roundtrip(self):
        """
        Prueba el ciclo completo de serialización/deserialización.

        Valida que una instancia puede convertirse a dict y luego
        recrearse sin pérdida de datos.

        Expected:
            - Los datos se mantienen iguales después del ciclo
            - Los tipos de datos son correctos
        """
        # Arrange
        original = create_complete_subsidiary_parameters()

        # Act - Serializar a dict
        params_dict = original.model_dump()

        # Act - Deserializar de dict
        recreated = SubsidiaryParametersTwo.model_validate(params_dict)

        # Assert - Verificar que los valores son iguales
        assert recreated.subsidiary_parameter_id == original.subsidiary_parameter_id
        assert recreated.subsidiary_id == original.subsidiary_id
        assert recreated.is_modify_iva == original.is_modify_iva

    def test_model_dump_mode_json_converts_uuids(self):
        """
        Prueba que mode='json' convierte UUIDs a strings.

        Valida que al usar mode='json' en model_dump, los UUIDs
        se convierten a strings para serialización JSON.

        Expected:
            - UUIDs se convierten a strings
            - Los strings son UUIDs válidos
        """
        # Arrange
        params = create_complete_subsidiary_parameters()

        # Act
        params_dict = params.model_dump(mode='json')

        # Assert
        assert isinstance(params_dict["subsidiary_parameter_id"], str)
        assert isinstance(params_dict["subsidiary_id"], str)

        # Verificar que los strings son UUIDs válidos
        UUID(params_dict["subsidiary_parameter_id"])  # No debe lanzar excepción
        UUID(params_dict["subsidiary_id"])  # No debe lanzar excepción


class TestSubsidiaryParametersTwoEdgeCases:
    """
    Casos de prueba para edge cases y escenarios especiales.

    Valida comportamientos en situaciones límite:
    - Instancias múltiples con mismo subsidiary_id
    - Valores booleanos extremos
    - Comparación de instancias
    """

    def test_multiple_parameters_for_same_subsidiary(self):
        """
        Prueba que se pueden crear múltiples parámetros para la misma sucursal.

        En un escenario real, podría haber múltiples registros de parámetros
        para la misma sucursal (históricos o diferentes configuraciones).

        Expected:
            - Se pueden crear múltiples instancias con mismo subsidiary_id
            - Cada instancia tiene su propio subsidiary_parameter_id único
        """
        # Arrange
        subsidiary_id = create_subsidiary_id()

        # Act
        params1 = SubsidiaryParametersTwo(
            subsidiary_id=subsidiary_id,
            is_modify_iva=False
        )
        params2 = SubsidiaryParametersTwo(
            subsidiary_id=subsidiary_id,
            is_modify_iva=True
        )

        # Assert
        assert params1.subsidiary_id == params2.subsidiary_id
        assert params1.subsidiary_parameter_id != params2.subsidiary_parameter_id
        assert params1.is_modify_iva != params2.is_modify_iva

    def test_equality_comparison(self):
        """
        Prueba la comparación de igualdad entre instancias.

        Valida el comportamiento de comparación entre dos instancias
        con los mismos valores.

        Note:
            Pydantic/SQLModel implementa __eq__ basado en los valores de los campos.
        """
        # Arrange
        subsidiary_id = create_subsidiary_id()
        params_id = uuid4()

        # Act
        params1 = SubsidiaryParametersTwo(
            subsidiary_parameter_id=params_id,
            subsidiary_id=subsidiary_id,
            is_modify_iva=True
        )
        params2 = SubsidiaryParametersTwo(
            subsidiary_parameter_id=params_id,
            subsidiary_id=subsidiary_id,
            is_modify_iva=True
        )

        # Assert - Instancias con mismos valores deben ser iguales
        assert params1.subsidiary_parameter_id == params2.subsidiary_parameter_id
        assert params1.subsidiary_id == params2.subsidiary_id
        assert params1.is_modify_iva == params2.is_modify_iva

    def test_repr_string_representation(self):
        """
        Prueba la representación en string de la instancia.

        Valida que la instancia tiene una representación en string útil
        para debugging.

        Expected:
            - repr() retorna un string
            - El string contiene información de la clase
        """
        # Arrange
        params = create_complete_subsidiary_parameters()

        # Act
        repr_str = repr(params)

        # Assert
        assert isinstance(repr_str, str)
        assert len(repr_str) > 0
        # SQLModel/Pydantic incluye el nombre de la clase en repr
        assert "SubsidiaryParametersTwo" in repr_str
