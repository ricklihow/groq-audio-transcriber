"""Local Chinese script conversion; never modifies the raw ASR/translation cache."""
import threading
from opencc import OpenCC

OUTPUT_FORMAT = 'traditional-tw-v1'
_local = threading.local()


def traditional(text):
    if not hasattr(_local, 'converter'):
        _local.converter = OpenCC('s2tw')
    return _local.converter.convert(text)
