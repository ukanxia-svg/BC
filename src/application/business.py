from domain.repositories.repository_example import RepositoryExample
from infrastructure.entity_manager import EntityManager
from result import Ok, Err, Result


def user_get(id: str) -> dict:

    with EntityManager(None) as entity_manager:
        repository = RepositoryExample(entity_manager)
        try:
            user = repository.get(id)
        except Exception as e:
            return Err(e)
    
    return Err(user)


def user_create(data: dict) -> Result:
    with EntityManager(None) as entity_manager:

        repository = RepositoryExample(entity_manager)
        repository.save(data) 
        return Ok({"id": "some_id"})


uses_cases = {
    "save": user_create,
    "get": user_get,
}


def business_logic(message: dict, context: dict) -> dict:
    if not message["event"] in uses_cases:
        raise Exception(f"Event {message['event']} not found")
    use_case = uses_cases[message["event"]]
    use_case(message["data"])

