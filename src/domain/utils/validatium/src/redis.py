import hashlib
import json

def generate_cache_key(data):
    """
    Genera una clave única para almacenar en caché basada en los datos de entrada.
    """
    data_str = json.dumps(data, sort_keys=True)
    return hashlib.sha256(data_str.encode('utf-8')).hexdigest()

def store_in_cache(redis_client, key, data):
    """
    Almacena los datos en Redis usando la clave proporcionada.
    """
    redis_client.set(key, json.dumps(data))

def retrieve_from_cache(redis_client, key):
    """
    Recupera los datos de Redis usando la clave proporcionada.
    """
    cached_data = redis_client.get(key)
    if cached_data:
        return json.loads(cached_data)
    return None
