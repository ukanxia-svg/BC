from result import Ok, Err
from application.actions.promissory_note.promissory_note_action import (
    promissory_note_list,
)
from domain.entities.filter import FilterPromissoryNote
from tests.fixtures.common import Filter_Promissory_note, context_create


def test_promissory_note_list():
    filter_promissory = FilterPromissoryNote(**Filter_Promissory_note)
    context = context_create("list")

    response = promissory_note_list(filter_promissory, context)

    match result:
        case Ok(result):
            assert True
        case Err(e):
            assert False, e
