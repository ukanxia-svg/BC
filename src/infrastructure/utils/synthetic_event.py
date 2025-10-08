import json
import uuid

from typing import Optional

from ds_protobus.protobus_factory import ProtobusFactory
from ds_protobus.protos.common.communication_pb2 import Context
from application.business import business_logic

def invoke_business_event(
    event: str,
    payload: dict,
    tools: Optional[dict] = None,
):
    """
        Builds the proto for `event` and invokes application.business.business_logic directly.
        Bypasses Kafka, useful for local triggers or scheduled tasks.
    """

    factory = ProtobusFactory()
    data_proto = factory.build(event, payload)

    ctx = Context()
    ctx.event = event

    try:
        req_id = str(uuid.uuid4())
        ctx.request_id = req_id
    except Exception:
        pass

    return business_logic(data_proto, ctx, tools or {})
