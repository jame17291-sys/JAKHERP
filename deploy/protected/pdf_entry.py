"""Load the standalone JAKH PDF worker from an already verified ERP vault."""
import importlib.util
import sys

from .erp_vault import Refused


def load_worker(vault):
    """Use the standalone PDF modules without importing the ERP package."""
    siblings = ('browser_launch', 'pdf_browser')
    if any(name in sys.modules for name in siblings):
        raise Refused('protected_pdf_requires_a_fresh_process')

    def load(name):
        spec = vault.find_spec('jakh_operations.' + name)
        if spec is None:
            raise Refused('protected_pdf_modules_not_present')
        module = importlib.util.module_from_spec(spec)
        vault.exec_module(module)
        return module

    try:
        # Bind the standalone sibling imports to verified objects so neither
        # public stubs nor another installed module supplies executable code.
        for name in siblings:
            sys.modules[name] = load(name)
        return load('pdf_service')
    finally:
        for name in siblings:
            sys.modules.pop(name, None)
