import sys
import types
from typing import ForwardRef, get_type_hints as original_get_type_hints

def get_type_hints(obj, globalns=None, localns=None, include_extras=False):
    """Return type hints for an object, excluding SQLAlchemy Relationship fields."""
    if getattr(obj, '__no_type_check__', None):
        return {}

    def _eval_type(t, globalns, localns):
        # Copied from typing.get_type_hints to avoid dependency
        if isinstance(t, str):
            t = ForwardRef(t, is_argument=False)
        if isinstance(t, ForwardRef):
            return t._evaluate(globalns, localns)
        return t

    def _strip_annotations(t):
        # Function to strip annotations
        if hasattr(t, '__origin__') and t.__origin__ is Annotated:
            return t.__args__[0]
        return t

    # Classes require a special treatment.
    if isinstance(obj, type):
        hints = {}
        for base in reversed(obj.__mro__):
            if globalns is None:
                base_globals = getattr(sys.modules.get(base.__module__, None), '__dict__', {})
            else:
                base_globals = globalns
            ann = base.__dict__.get('__annotations__', {})
            if isinstance(ann, types.GetSetDescriptorType):
                ann = {}
            base_locals = dict(vars(base)) if localns is None else localns
            if localns is None and globalns is None:
                base_globals, base_locals = base_locals, base_globals
            for name, value in ann.items():
                if value is None:
                    value = type(None)
                if isinstance(value, str):
                    value = ForwardRef(value, is_argument=False, is_class=True)
                value = _eval_type(value, base_globals, base_locals)
                if not (hasattr(value, '__origin__') and value.__origin__ is Relationship):
                    hints[name] = value
        return hints if include_extras else {k: _strip_annotations(t) for k, t in hints.items()}

    if globalns is None:
        if isinstance(obj, types.ModuleType):
            globalns = obj.__dict__
        else:
            nsobj = obj
            while hasattr(nsobj, '__wrapped__'):
                nsobj = nsobj.__wrapped__
            globalns = getattr(nsobj, '__globals__', {})
        if localns is None:
            localns = globalns
    elif localns is None:
        localns = globalns
    hints = getattr(obj, '__annotations__', None)
    if hints is None:
        if isinstance(obj, _allowed_types):
            return {}
        else:
            raise TypeError('{!r} is not a module, class, method, or function.'.format(obj))
    hints = dict(hints)
    for name, value in hints.items():
        if value is None:
            value = type(None)
        if isinstance(value, str):
            value = ForwardRef(value, is_argument=not isinstance(obj, types.ModuleType), is_class=False)
        value = _eval_type(value, globalns, localns)
        if not (hasattr(value, '__origin__') and value.__origin__ is Relationship):
            hints[name] = value
    return hints if include_extras else {k: _strip_annotations(t) for k, t in hints.items()}
