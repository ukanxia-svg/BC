from result import Ok, Err
from application.actions import load_actions_from_directory
from application.actions.promissory_note.promissory_note_action import (
    promissory_note_list,
)
from domain.entities.filter import FilterPromissoryNote
from tests.fixtures.common import Filter_Promissory_note, context_create

# load_actions_from_directory(directory="actions")


def test_promissory_note_list():

    filter_promissory = Filter_Promissory_note()
    context = context_create("list")

    result = promissory_note_list(filter_promissory, context)

    match result:
        case Ok(result):
            assert True
        case Err(e):
            assert False, e
