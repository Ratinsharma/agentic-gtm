"""Integrations package — bridges to sequencer/CRM import formats (A32)."""

_EXPORTS = {
    "SequencerError": ("integrations.sequencer", "SequencerError"),
    "SequencerExporter": ("integrations.sequencer", "SequencerExporter"),
    "load_deals": ("integrations.sequencer", "load_deals"),
}


def __getattr__(name: str):
    if name in _EXPORTS:
        from importlib import import_module

        module_name, attr = _EXPORTS[name]
        return getattr(import_module(module_name), attr)
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")


def __dir__() -> list:
    return sorted(list(globals()) + list(_EXPORTS))
