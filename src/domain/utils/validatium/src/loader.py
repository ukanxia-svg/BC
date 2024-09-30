import yaml

class ConfigLoader:
    @staticmethod
    def load_from_yaml(file_path):
        with open(file_path, 'r') as file:
            return yaml.safe_load(file)

    @staticmethod
    def process_config(config, variables, selected_validations=None):
        config_str = yaml.dump(config)
        for key, value in variables.items():
            config_str = config_str.replace(f"{{{{ {key} }}}}", str(value))
        config = yaml.safe_load(config_str)

        if selected_validations is None or not selected_validations:
            config['validations'] = {}
        else:
            config['validations'] = {k: v for k, v in config['validations'].items() if k in selected_validations}

        return config