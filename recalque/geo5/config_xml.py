"""Bloco CalculationParameters do GEO5 XML (o quadro Settings): lê e troca o método de recalque e a zona de influência.

O bloco é base64 de: 5 bytes fixos, CRC32 do conteúdo, 01, tamanho do trecho comprimido, zlib do XML <GEO5Params>, 4 zeros."""
from __future__ import annotations

import base64
import re
import struct
import zlib

METODOS = {"eoed": "OedometricModule", "C": "CompressionConstant", "Cc": "CompressionIndex", "nen": "NEN",
           "soft": "SoftSoil", "janbu": "Janbu", "dmt": "DMT"}
ZONAS = {"estrutural": "StructuralStrength", "percentual": "SigmaOrPercent"}


def abrir(texto):
    b = base64.b64decode("".join(texto.split()))
    n = struct.unpack("<I", b[10:14])[0]
    xml = zlib.decompress(b[14:14 + n])
    if struct.unpack("<I", b[5:9])[0] != zlib.crc32(xml):
        raise ValueError("bloco de configurações do GEO5 com CRC diferente")
    return b[:5], xml.decode("utf-8-sig"), b[14 + n:]


def fechar(cab, xml, fim):
    o = b"\xef\xbb\xbf" + xml.encode("utf-8")
    z = zlib.compress(o, 1)
    return base64.b64encode(cab + struct.pack("<I", zlib.crc32(o)) + b"\x01" + struct.pack("<I", len(z)) + z + fim).decode()


def ajustar(texto, metodo, zona, percentual):
    """Troca só o quadro Settlement da configuração; o resto (Brasil) fica como está."""
    cab, xml, fim = abrir(texto)
    novo = (f'<Settlement>\r\n<CalculationMethod Value="{METODOS[metodo]}" />\r\n<DefZoneLimitType Value="{ZONAS[zona]}" />\r\n'
            f'<DefZonePercentLimit Value="{percentual:.1f}" />\r\n</Settlement>').replace(f'{percentual:.1f}', f'{percentual:.1f}'.replace(".", ","))
    xml, k = re.subn(r"<Settlement>.*?</Settlement>", lambda _: novo, xml, count=1, flags=re.S)
    if k != 1:
        raise ValueError("a configuração do GEO5 não tem o quadro Settlement")
    return fechar(cab, xml, fim)
