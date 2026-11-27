"""Read an optional Windows-user-bound OpenRouter credential.

Cross-platform deployments should use the configured environment variable.
The encrypted local file is never served or included in source control.
"""
from pathlib import Path
import ctypes
from ctypes import wintypes
import os
from .config import ROOT


def openrouter_key():
    path = ROOT / '.runtime/credentials/openrouter.dpapi'
    if os.name != 'nt' or not path.is_file():
        return ''

    class Blob(ctypes.Structure):
        _fields_ = [('size', wintypes.DWORD), ('data', ctypes.POINTER(ctypes.c_ubyte))]

    encrypted = bytes.fromhex(path.read_text(encoding='utf-8').strip())
    buffer = (ctypes.c_ubyte * len(encrypted)).from_buffer_copy(encrypted)
    incoming = Blob(len(encrypted), ctypes.cast(buffer, ctypes.POINTER(ctypes.c_ubyte)))
    outgoing = Blob()
    crypt = ctypes.WinDLL('crypt32', use_last_error=True)
    crypt.CryptUnprotectData.argtypes = [ctypes.POINTER(Blob), ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p, wintypes.DWORD, ctypes.POINTER(Blob)]
    crypt.CryptUnprotectData.restype = wintypes.BOOL
    if not crypt.CryptUnprotectData(ctypes.byref(incoming), None, None, None, None, 0, ctypes.byref(outgoing)):
        raise RuntimeError('The encrypted OpenRouter credential cannot be opened by this Windows account. Configure the key again.')
    try:
        return ctypes.string_at(outgoing.data, outgoing.size).decode('utf-16-le')
    finally:
        kernel = ctypes.WinDLL('kernel32', use_last_error=True)
        kernel.LocalFree.argtypes = [ctypes.c_void_p]
        kernel.LocalFree.restype = ctypes.c_void_p
        kernel.LocalFree(outgoing.data)
