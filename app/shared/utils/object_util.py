class ObjectUtil:

    # Utils to get a value from a dictionary or an object attribute
    @staticmethod
    def get_field(data: object, field_name: str, default: object = None) -> object:
        if isinstance(data, dict):
            return data.get(field_name, default)
        return getattr(data, field_name, default)
