
"""
BIBLIOGR = 0x13

    0:  BL_HEAD head; // заголовок
    8:  LIST info;
    0c: LIST coord;
    10: short const 0001
    12: short DB-REL            (30/34) ex unkn_1Eh_or_22h"
    14: li_str_label
    18: li_str_description
    1c: QWORD const area
        // CONST_I c1(0x69f6bc7); CONST_I c2(0xd3ed78e); //DWORD   dec111111111, dec222222222
        // CONST_I c3(0x13de4355); CONST_I c4(0x1a7daf1c); //DWORD   dec333333333, dec444444444
    2c: DWORD const 0001 0001
    30: short DB-REL
    32: li_full_info
    36: short zero_const
    38: ....... str_data

"""

from QGIS_VDO.vdo.block_base import block_base
from QGIS_VDO.vdo.datatypes import BLADDR
from QGIS_VDO.vdo.geotypes import MAP_AREA

OFFSET_LIST_STR_LABEL = 0x14
OFFSET_LIST_STR_DESCRIPTION = 0x18
OFFSET_LIST_STR_INFORMATION = 0x32
OFFSET_MAP_AREA = 0x1c


class block_0x13(block_base):
    '''
    class BlockType(enum.Enum):    BIBLIOGR = 0x13
    '''
    __slots__ = ('lis0_info', 'lis1_area', 'str_label', 'str_description', 'str_information', 'coverage')
                 
    def __init__(self, bl_addr: BLADDR) -> None:
        super().__init__(bl_addr)
        self.lis0_info = self.toc_li(0)     # list to overall info: DB-REL, li_label, li_description
        self.lis1_area = self.toc_li(1)     # list to coverage area

        self.str_label = self.read_li_str(OFFSET_LIST_STR_LABEL)
        self.str_description = self.read_li_str(OFFSET_LIST_STR_DESCRIPTION)
        self.str_information = self.read_li_str(OFFSET_LIST_STR_INFORMATION)
        self.coverage = MAP_AREA(self.read(OFFSET_MAP_AREA, MAP_AREA.size))
        pass


# -------------------------------------------------------------------------

if __name__ == '__main__':  # pragma: no cover
    # Весь этот блок теперь официально игнорируется тестами
    
    from QGIS_VDO.vdo.datatypes import VDO_FILE, BYTESTRUCT
    from QGIS_VDO.vdo.blocks import block_0x12

    fpath30 = 'c:\\DIY\\VDO\\db_src\\NAV_DB\\carindb'
    vdo30 = VDO_FILE(fpath30)

    fpath34 = 'c:\\DIY\\VDO\\db_src\\1. BNL_13_14\\carindb'
    vdo34 = VDO_FILE(fpath34)
    
    fpathbmw = 'c:\\DIY\\VDO\\db_src\\bmw34-2010\\DB\\DB_0'
    vdobmv = VDO_FILE(fpathbmw)

    fpathRu = 'c:\\DIY\\VDO\\db_src\\ru_2013\\ru\\carindb'
    vdoRu = VDO_FILE(fpathRu)

    vdo = vdobmv
    vdo = vdo34
    vdo = vdoRu
    vdo = vdo30

    bla = BLADDR(b'\x00\x00\x01\x01', vdo)
    inf = block_0x13(bla)

    vdo = VDO_FILE()
    bla = BLADDR(b'\x00\x00\x01\x01', vdo)
    inf = block_0x13(bla)
    inf.write_raw()

    vdo = VDO_FILE("tests/fixtures/carindb30_0h_9000h.bin")
    vdo_bl = VDO_FILE("tests/fixtures/block_0x13_v30.bin")
    #
    tos = block_0x12(vdo)
    inf = block_0x13(tos.bladdr_bibliogr)

    la = inf.read_str(OFFSET_LIST_STR_LABEL)

    #   c1(0x69f6bc7 0xd3ed78e)   dec111111111 dec222222222
    c1 = inf.coord(0x1c)        # 40.000004N 9.999998W
    #   c3(0x13de4355 0x1a7daf1c)  dec333333333  dec444444444
    c2 = inf.coord(0x24)        # 80.000008N 30.000006E

    interest = BYTESTRUCT(inf.read(0x2c, 0x10))
    
    print()
    print(inf.str_information)
    # bnl : 1.  name:                     bnl_nok_nok_12q4_20130128p.
    #       2.  content:                  benelux (benelux)
    #       3.  oem:                      nok
    # old : 1.  name:                     bal_ad_nod_45051_20050210k.
    #       2.  content:                  baltics (europe)
    #       3.  oem:                      aftersales
    # bmw : 1.  name:                     rus_hw_ntq_opel_09q4_20100305p21.
    #       2.  content:                  russia (russia)
    #       3.  oem:                      opel
    # rus : 1.  name:                     rus_hw_ntq_opel_11q4_20120416p23.
    #       2.  content:                  russia (russia)
    #       3.  oem:                      opel

    pass
