"""Store the personal API key in Windows Credential Manager, outside the app folder."""
import ctypes
import os
from ctypes import wintypes

TARGET = 'GroqAudio/GroqAPIKey'


class Credential(ctypes.Structure):
    _fields_ = [('Flags', wintypes.DWORD), ('Type', wintypes.DWORD),
                ('TargetName', wintypes.LPWSTR), ('Comment', wintypes.LPWSTR),
                ('LastWritten', wintypes.FILETIME), ('CredentialBlobSize', wintypes.DWORD),
                ('CredentialBlob', ctypes.POINTER(ctypes.c_ubyte)),
                ('Persist', wintypes.DWORD), ('AttributeCount', wintypes.DWORD),
                ('Attributes', ctypes.c_void_p), ('TargetAlias', wintypes.LPWSTR),
                ('UserName', wintypes.LPWSTR)]


def _api():
    if os.name != 'nt':
        raise OSError('此功能需要 Windows 認證管理員。')
    api = ctypes.WinDLL('Advapi32.dll', use_last_error=True)
    api.CredReadW.argtypes = [wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD,
                             ctypes.POINTER(ctypes.POINTER(Credential))]
    api.CredWriteW.argtypes = [ctypes.POINTER(Credential), wintypes.DWORD]
    api.CredDeleteW.argtypes = [wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD]
    api.CredFree.argtypes = [ctypes.c_void_p]
    api.CredFree.restype = None
    return api


def load_key():
    api = _api()
    pointer = ctypes.POINTER(Credential)()
    if not api.CredReadW(TARGET, 1, 0, ctypes.byref(pointer)):
        code = ctypes.get_last_error()
        if code == 1168:
            return ''
        raise ctypes.WinError(code)
    try:
        value = pointer.contents
        return ctypes.string_at(value.CredentialBlob, value.CredentialBlobSize).decode('utf-16-le')
    finally:
        api.CredFree(pointer)


def save_key(key):
    if not key.strip():
        raise ValueError('API Key 不可空白。')
    data = key.strip().encode('utf-16-le')
    buffer = (ctypes.c_ubyte * len(data)).from_buffer_copy(data)
    value = Credential(Type=1, TargetName=TARGET, CredentialBlobSize=len(data),
                       CredentialBlob=buffer, Persist=2, UserName='GroqAudio')
    if not _api().CredWriteW(ctypes.byref(value), 0):
        raise ctypes.WinError(ctypes.get_last_error())


def delete_key():
    if not _api().CredDeleteW(TARGET, 1, 0):
        code = ctypes.get_last_error()
        if code != 1168:
            raise ctypes.WinError(code)
