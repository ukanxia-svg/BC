# tests/test_get_customers_for_batch_joins.py
import re
import pytest
from sqlalchemy.dialects import postgresql
# :warning: Ajusta este import a tu clase/método real
# from src.domain.repositories.customer.customers import CustomerRepository
from src.domain.repositories.customer.customers import CustomerRepository  # <-- cambia si difiere
@pytest.fixture
def repo():
    # Crea la instancia real si tu método la necesita (no usa self-state, así que ok)
    return CustomerRepository()
def test_joins_sin_subsidiary_filters(repo):
    selectable = repo.get_customers_for_batch()  # devuelve un Subquery
    compiled = selectable.compile(
        dialect=postgresql.dialect(),
        compile_kwargs={"literal_binds": True}
    )
    sql = str(compiled)
    # 1) outerjoin CustomerAddressPreference SOLO por customer_address_id
    assert re.search(
        r"JOIN customer_address_preference .* ON .*customer_address_preference\.customer_address_id\s*=\s*customer_address\.customer_address_id",
        sql, flags=re.IGNORECASE | re.DOTALL
    ), f"Falta join por customer_address_id:\n{sql}"
    # No debe contener el filtro eliminado por subsidiary_id en ese join
    assert not re.search(
        r"customer_address_preference\.subsidiary_id\s*=\s*customer_address\.subsidiary_id",
        sql, flags=re.IGNORECASE
    ), f"Sigue apareciendo subsidiary_id en join de address_preference:\n{sql}"
    # 2) join(razon_social, ...) SOLO por customer_id (sin subsidiary_id)
    # Nota: 'razon_social' es el nombre del CTE; al generarse suele verse como 'razon_social'
    assert re.search(
        r"JOIN razon_social .* ON .*razon_social\.customer_id\s*=\s*customers\.customer_id",
        sql, flags=re.IGNORECASE | re.DOTALL
    ), f"Falta join razon_social por customer_id:\n{sql}"
    assert not re.search(
        r"razon_social\.subsidiary_id\s*=\s*shared_customers\.subsidiary_id",
        sql, flags=re.IGNORECASE
    ), f"Sigue apareciendo subsidiary_id en join de razon_social:\n{sql}"
    # 3) Se mantiene el filtro de NACIONAL en el WHERE
    assert re.search(
        r"shared_customers\.subsidiary_id\s*=\s*\(?\d+\)?",  # valor enum inlined
        sql, flags=re.IGNORECASE
    ), f"No se encontró filtro por subsidiary_id NACIONAL:\n{sql}"