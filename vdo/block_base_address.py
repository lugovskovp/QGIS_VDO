"""
Parent class for address info blocks types 0x0a, 0x0d, 0x0f, 0x11(?)


"""
from __future__ import annotations  # Обязательно на самой первой строчке файла

from typing import Generator    # Iterator, TypeVar

from QGIS_VDO.vdo.block_base import block_base
from QGIS_VDO.vdo.datatypes import BYTESTRUCT, BLADDR, LIST, OFFSET_TOC   # VDO_FILE, FAR_LIST,
# from QGIS_VDO.vdo.geotypes import POI_CATEGORY
from QGIS_VDO.vdo.enums import en_CARINET_LANGUAGE      # , en_POI_CAT, en_TeleAtlasRegion
from QGIS_VDO.vdo.consts import struct_ADDR_BRIF


OFFSET_S1 = 0x0c

OFFSET_NEXT_BLADDR = 0x28
OFFSET_PREV_BLADDR = 0x2C


class ADDRESS(block_base):
    """
    Parent class for address info blocks types 0x0a, 0x0d, 0x0f, 0x10(?)
    """
    __slots__ = ("lis0_brif", "lis1_more")

    def __init__(self, bl_addr: BLADDR) -> None:
        super().__init__(bl_addr)
        self.lis0_brif = self.read_list(OFFSET_TOC)
        self.lis1_more = self.read_list(OFFSET_S1)

    def _make_brif(self, buffer: bytearray) -> BRIF_ADDR:
        """Фабричный метод: создаёт BRIF из буфера. Переопределяется в потомках."""
        return BRIF_ADDR(buffer, self)      # pragma: no cov   должен быть реализован в потомке

    def read_brif(self, ptr: int) -> BRIF_ADDR:
        """ return one BRIF from near offset ptr"""
        brif = self._make_brif(self.read(ptr, BRIF_ADDR.size))
        brif.name = self.read_str(brif._pstr_name)
        if brif._pstr_location:
            brif.location = self.read_str(brif._pstr_location)
        return brif

    def iter_brifs(self, li: LIST) -> Generator[BRIF_ADDR, None, None]:
        """ Итератор BRIF из li: ptr-cnt
        Args:
            li: LIST - ptr-cnt массива BRIF
        Yelds:
            array: of BRIF
        """
        offset = li.ptr
        for _ in range(li.cnt):
            yield self.read_brif(offset)
            offset += BRIF_ADDR.size

    def read_item(self, brif: BRIF_ADDR):
        """
        По BRIF отдает один полностью заполненный объект.
        должен быть реализован в потомке
        """
        return None                     # pragma: no cov   должен быть реализован в потомке

    #
    def get_all_brifs(self) -> Generator[BRIF_ADDR]:
        """
        0x00   2   NAME_PTR
        0x02   1    is_alias flag (0/1)
        0x03   1    en_CARINET_LANGUAGE.value
        0x04   2   LOCALITY_PTR  or 0; shown after the post-town initial ("S.-LOCALITY")
        0x06   2   DETAIL_PTR    byte offset of an S1 record
        """
        # ptr = self.lis0_brif.ptr
        for brif in self.iter_brifs(self.lis0_brif):
            yield brif


class MORE_INFO(BYTESTRUCT):
    """

    """
    __slots__ = ("parent")
    size = 0

    def __init__(self, buffer, parent, size=None):
        super().__init__(buffer, size)
        self.parent = parent


class BRIF_ADDR(BYTESTRUCT):
    '''
    BRIF_0xA    byte[8]
    Args:
        buffer: byteadday длиной >= 8
        baseoffset: offset блока, в котором работаем
    Attributes:
        0: PSTR    WORD pstr_name nearPtr to 0-ended str
        2: ubyte    is_alias - flag alias or main name
        3: ubyte    en_native_lang - enum country native language
        4: PSTR     pstr_locality, may be 0 -> empty
        6: WORD      p_moreinfo near ptr to item of MORE_INFO_0xA
        tst = BRIF_0xA(b'\x00\x10\x01\x07\x00\x00\x01\x00')
    '''
    __slots__ = (
        '_pstr_name',
        'bitemask',
        'en_lang',
        '_pstr_location',
        'ptr_info',
        'name',
        'location',
        "parent"
    )
    size: int = struct_ADDR_BRIF.size       # 8

    def __init__(self, buffer: bytearray, parent) -> None:
        super().__init__(buffer, struct_ADDR_BRIF.size)       # 8 - self.bytescnt
        (self._pstr_name, self.bitemask, int_en_lang, self._pstr_location, self.ptr_info) = \
            struct_ADDR_BRIF.unpack_from(self._raw)
        self.parent = parent
        self.en_lang = en_CARINET_LANGUAGE(int_en_lang)
        self.name = ""          # need fill in child
        self.location = ""      # need fill in child
        # find another unknown variants bitemask:
        # UPD: in unpack use only bits 0, 1, 4, remove onload check
        # if self.bitemask not in [0, 1, 2, 3, 0x10, 0x11, 0x12]:
        #     raise ValueError(f"bitemask 0x{self.bitemask:02X} not in [0, 1, 2, 3, 16, 17, 18]")
    
        """
        0 отмечает вариант орфографии без диакритики (ü → ue) pure-ascii
        1 — написание с заменой диакритики, синонимическое, языковой дубль топонима (FR↔NL), non-pure-ascii
        2 — вариант названия в другом официальном языке страны:
        -     itter : waals brabant : 2 — Itter, нидерландская форма
        -     ittre : brabant wallon : 0 - франкоязычная строка
        16 — составное название, требующее инверсии, имя содержит служебный элемент
        -     (артикль, предлог, saint/sint), поэтому в указателе оно записано в инвертированном виде
        -     : разрез ставится после первого «служебного» токена — артикля, Saint/Sint,
        -      частицы sous/sur/in/à/aan/op, прилагательных haut/bas, притяжательных mon/ma
        """
    @property
    def name_geographic(self) -> str:
        """
        Recover name by bitmask - words in more right order
        """
        if not self.is_shifted_name:        # bitemask & 16 == 0
            return self.name
        # bitemask & 16 — составное название, инвертировать: первое слово → в конец
        # if self.is_shifted_name:        # bitemask & 16:
        parts = self.name.split()
        return " ".join(parts[1:] + [parts[0]])

    @property
    def is_non_askii_alias(self) -> bool:
        """ Is brif alias (oesterreich is alias for österreich) """
        return self.bitemask & 1 != 0

    @property
    def is_another_lang_synonim(self) -> bool:
        """ 2 — вариант названия в другом официальном языке страны: """
        return self.bitemask & 2 != 0

    @property
    def is_shifted_name(self) -> bool:
        """ 16 — составное название, требующее ротации name"""
        return self.bitemask & 16 != 0

    def __repr__(self):
        repr = f"{self.name}:{self.location} [{self.native_lang}] {self.bitemask:02X}:{self.bitemask:08b}"
        return repr

    @property
    def native_lang(self) -> str:
        """ На каком языке разговаривают в стране """
        try:
            # lang = en_CARINET_LANGUAGE(self.en_lang).name
            lang = self.en_lang.name
        except ValueError:          # pragma: no cov     Exception as e:
            raise ValueError(f"Value: {self.en_lang} <<< not found in CARINET_LANGUAGE")
        return lang

# class ITEM_ADDR(BRIF_ADDR):
#     """
#     """
#     __slots__ = ()
#     size = 0

#     def __init__(self, buffer, size=None):
#         if isinstance(buffer, bytes):
#             super().__init__(buffer, size)
#         elif isinstance(buffer, BRIF_ADDR):
#             super().__init__(buffer._raw, size)
