import os
import json
from sqlmodel import Session, create_engine
from ds_security_validation.utils import Utils
CONNECTION_STRING = None
class SessionManager:
    def __init__(self) -> None:
        global CONNECTION_STRING
        if CONNECTION_STRING is None:
<<<<<<< HEAD
            # utils = Utils("secretsmanager", "us-east-1")
            # DB_SECRET = json.loads(utils.get_secret(os.environ["DB_SECRET_NAME"]))
            # CONNECTION_STRING = DB_SECRET["connection_string"]  
            CONNECTION_STRING = "postgresql://dbbilling:<}8,!0Czu=1TiX>%@localhost:1053/postgres" 

=======
            utils = Utils("secretsmanager", "us-east-1")
            DB_SECRET = json.loads(utils.get_secret(os.environ["DB_SECRET_NAME"]))
            CONNECTION_STRING = DB_SECRET["connection_string"]  
            
>>>>>>> dev
        self.engine = create_engine(
            CONNECTION_STRING,
            pool_size=5,  # Número máximo de conexiones que se pueden mantener en el pool.
            max_overflow=5,  # Número máximo de conexiones adicionales si el pool está lleno.
            pool_timeout=30,  # Tiempo máximo de espera para obtener una conexión (en segundos).
            pool_recycle=1800,  # Tiempo de reciclado para evitar problemas de desconexión.
        )
        self.session = Session(self.engine)
    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc_value, traceback):
        if exc_type is not None:
            self.session.rollback()
        else:
            try:
                self.session.commit()
            except Exception as ex:
                self.session.rollback()
                raise ex
            finally:
                self.session.close()