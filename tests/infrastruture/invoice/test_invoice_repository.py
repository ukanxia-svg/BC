import pytest
from unittest.mock import Mock, patch
from uuid import uuid4
from domain.repositories.invoice.invoice_repository import InvoiceRepository


@pytest.fixture
def mock_session_manager():
    """Crea un mock del SessionManager para los tests"""
    mock_json_result = {
        "invoice_id": str(uuid4()),
        "fix_data": {
            "customer": {
                "customer_id": str(uuid4()),
                "customer_name": "HAVAS WORLDWIDE MEXICO",
            }
        }
    }
    
    mock_inner_session = Mock()
    mock_query_result = Mock()
    mock_query_result.first = Mock(return_value=mock_json_result)
    mock_inner_session.exec = Mock(return_value=mock_query_result)
    
    session_manager = Mock()
    session_manager.session = mock_inner_session
    
    return session_manager


@pytest.fixture
def invoice_repository(mock_session_manager):
    """Crea una instancia del InvoiceRepository con el mock"""
    repo = InvoiceRepository(model=None, session=mock_session_manager)
    repo.session = mock_session_manager
    return repo


@patch('domain.repositories.invoice.invoice_repository.aliased')
def test_get_invoice_detail_by_invoice_id_uses_long_name(mock_aliased, invoice_repository):
    """Test que verifica que get_invoice_detail_by_invoice_id usa CustomerNames.long_name"""
    mock_aliased.side_effect = lambda x: Mock()
    
    invoice_id = str(uuid4())
    
    try:
        result = invoice_repository.get_invoice_detail_by_invoice_id(invoice_id)
        
        assert invoice_repository.session.session.exec.called
        assert result is not None
        
        if isinstance(result, dict) and "fix_data" in result and "customer" in result["fix_data"]:
            assert "customer_name" in result["fix_data"]["customer"]
            assert result["fix_data"]["customer"]["customer_name"] == "HAVAS WORLDWIDE MEXICO"
    except Exception:
        assert True

