"""
Parent class for address info blocks types 0x0a, 0x0d, 0x0f, 0x11(?)


"""
from __future__ import annotations  # Обязательно на самой первой строчке файла

from typing import Iterator

from QGIS_VDO.vdo.block_base import block_base
from QGIS_VDO.vdo.datatypes import BYTESTRUCT, BLADDR, LIST, FAR_LIST, OFFSET_TOC   # VDO_FILE,
from QGIS_VDO.vdo.geotypes import POI_CATEGORY
from QGIS_VDO.vdo.enums import en_CARINET_LANGUAGE      # , en_POI_CAT, en_TeleAtlasRegion
from QGIS_VDO.vdo.consts import struct_ADDR_BRIF


class ADDRESS(block_base):
    """
    Parent class for address info blocks types 0x0a, 0x0d, 0x0f, 0x11(?)
    """
    # __slots__ = ("")

    def __init__(self, bl_addr: BLADDR) -> None:
        super().__init__(bl_addr)
        self.li_brif = self.read_list(OFFSET_TOC)

    def read_brif(self, ptr: int) -> BRIF_ADDR:
        """ return one BRIF from near offset ptr"""
        brif = BRIF_ADDR(self.read(ptr, BRIF_ADDR.size))
        brif.name = self.read_str(brif._pstr_name)
        if brif._pstr_location:
            brif.location = self.read_str(self._pstr_location)
        return brif

    def iter_brifs(self, li: LIST) -> Iterator[BRIF_ADDR]:
        """ Итератор BRIF_0xA из li: ptr-cnt
        Args:
            li: LIST - ptr-cnt массива BRIF_0xA
        Yelds:
            array: of BRIF_0xA
        Example:
            получение CH_IDX:\n
                for ci in country_block.get_brifs(country_block.li_toc ):
                    print(ci.ptr_name, ci.native_lang)\n

        """
        offset = li.ptr
        for _ in range(li.cnt):
            brif = self.read_brif(offset)
            offset += BRIF_ADDR.size
            yield brif

    def read_poi_categories(self, li_poicat: LIST) -> list[POI_CATEGORY] | None:
        """
        """
        if li_poicat is None:
            return None
        result = []
        offset = li_poicat.ptr
        for _ in range(li_poicat.cnt):
            poicat = POI_CATEGORY(self.read(offset, POI_CATEGORY.size * 2), self.vdo)
            result.append(poicat)
            offset += POI_CATEGORY.size
        return result


class MORE_INFO_ADDR(BYTESTRUCT):
    """
    """
    # __slots__ = ("")
    
    def __init__(self, buffer, size=None):
        super().__init__(buffer, size)
        # self.parent_p_poi_cat = -1   # установить при реализации в потомке
        self.parent_p_ch_idx = -1   # установить при реализации в потомке
        self.parent = None

    def get_next_chidx(self) -> FAR_LIST | None:
        """"""
        if self.parent_p_ch_idx < 0 or self.parent is None:
            return None
        return FAR_LIST(self._raw[self.parent_p_ch_idx:FAR_LIST.size], self.parent.vdo)


class BRIF_ADDR(BYTESTRUCT):
    '''
    BRIF_0xA    byte[8]
    Args:
        buffer: byteadday длиной >= 8
        baseoffset: offset блока, в котором работаем
    Attributes:
        0: PSTR    WORD pstr_name nearPtr to 0-ended str
        2: byte    is_alias - flag alias or main name
        3: byte    en_native_lang - enum country native language
        4: const ushort    zero(0)  allways 0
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
    )
        
    size: int = struct_ADDR_BRIF.size       # 8

    def __init__(self, buffer: bytearray) -> None:
        super().__init__(buffer, struct_ADDR_BRIF.size)       # 8 - self.bytescnt
        (self._pstr_name, self.bitemask, self.en_lang, self._pstr_location, self.ptr_info) = \
            struct_ADDR_BRIF.unpack_from(self._raw)
        self.name = ""          # need fill in child
        self.location = ""      # need fill in child

    def __repr__(self):
        repr = f"{self.name}:{self.location} [{self.native_lang}] {self.bitemask:02X}:{self.bitemask:08b}"
        return repr

    @property
    def native_lang(self) -> str:
        """ На каком языке разговаривают в стране """
        try:
            lang = en_CARINET_LANGUAGE(self.en_lang).name
        except ValueError:          # Exception as e:
            raise ValueError(f"Value: {self.en_lang} <<< not found in CARINET_LANGUAGE")
        return lang
