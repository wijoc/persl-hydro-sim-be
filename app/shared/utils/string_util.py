class StringUtil:
    
    # Utils to parse a comma-separated string into a list of valid enum values.
    @staticmethod
    def parse_comma_separated(value_str: str | None, enum_class) -> list[str] | None:
        
        if not value_str:
            return None
        allowed = {e.value for e in enum_class}
        parsed = [v.strip() for v in value_str.split(",") if v.strip() in allowed]
        return parsed if parsed else None

    # Utils to get valid enum values from a list of strings or comma-separated string
    @staticmethod
    def get_valid_enum_values(value: str | list[str] | None, enum_class) -> list[str] | None:
        if isinstance(value, list):
            allowed = {e.value for e in enum_class}
            valid = [v for v in value if v in allowed]
            return valid if valid else None
        return StringUtil.parse_comma_separated(value, enum_class)
