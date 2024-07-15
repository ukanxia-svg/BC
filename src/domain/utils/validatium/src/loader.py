import yaml

class ConfigLoader:
    @staticmethod
    def load_from_yaml(file_path):
        with open(file_path, 'r') as file:
            return yaml.safe_load(file)

    @staticmethod
    def process_config(config, variables):
        config_str = yaml.dump(config)
        for key, value in variables.items():
            config_str = config_str.replace(f"{{{{ {key} }}}}", str(value))
        return yaml.safe_load(config_str)