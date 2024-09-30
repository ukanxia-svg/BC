import os
from domain.utils.validatium.src.loader import ConfigLoader

class ValidationConfig:
    _instance = None

    def __new__(cls):
        if cls._instance is None:
            cls._instance = super(ValidationConfig, cls).__new__(cls)
            cls._instance.config = cls._load_config()
        return cls._instance

    @staticmethod
    def _load_config():
        current_dir = os.path.dirname(os.path.abspath(__file__))
        yaml_path = os.path.join(current_dir, '../config/validations.yaml')
        return ConfigLoader.load_from_yaml(yaml_path)

    @property
    def config(self):
        return self._config

    @config.setter
    def config(self, value):
        self._config = value
