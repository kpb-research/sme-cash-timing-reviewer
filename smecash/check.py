"""Original error and check primitives, isolated."""

class FieldError(ValueError):
    def __init__(self, field, message):
        super().__init__(message)
        self.field=field


def check(ok, field, message):
    if not ok:
        raise FieldError(field, message)

