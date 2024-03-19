# import pytest
# from unittest.mock import patch, Mock
# from src.application.actions import payments
# from application.events_manager import ACTION_PAYMENT
# from result import Ok, Err
# from src.domain.utils import constant
# from tests.fixtures.common import (
#     context_create,
#     payment_create,
#     bank_deposit_create,
#     list_payment,
#     update_customer_payment,
# )
# from src.application.actions import call


# def test_get_banking_institution():
#     mock_id = "Santander"
#     result = payments.get_cat_banking_institution(mock_id)
#     match result:
#         case Ok(result):
#             assert result.get("short_name") == mock_id
#         case Err(e):
#             assert False, e


# def test_create_payment():
#     context = context_create("billing-collect-payment-create-in")
#     payment = payment_create()
#     informacion = constant.Information(payment, context)

#     response = call(informacion)
#     match response:
#         case Ok(result):
#             assert result == "Payment created"
#         case Err(e):
#             assert False, e


# def test_get_payment_list():
#     context = context_create("billing-collect-get-payment-list")
#     filters = list_payment()
#     information = constant.Information(filters, context)

#     response = call(information)
#     match response:
#         case Ok(result):
#             assert result
#         case Err(e):
#             assert False, e


# def test_associate_customer():
#     context = context_create("billing-collect-payment-customer-add")
#     filter = update_customer_payment()
#     information = constant.Information(filter, context)
#     response = call(information)

#     match response:
#         case Ok(result):
#             assert result
#         case Err(e):
#             assert False, e
