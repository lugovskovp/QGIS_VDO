"""
bitstream - class wrapper for bitarray

# from bitarray import bitarray   # https://pypi.org/project/bitarray/
# # https://github.com/ilanschnell/bitarray/blob/master/doc/buffer.rst
# from bitarray.util import ba2int
"""

from __future__ import annotations

from QGIS_VDO.vdo.datatypes import LIST

from QGIS_VDO.vdo.geotypes import (
    GEO_CATEGORY,
    GEO_SHAPE,
    GEO_LINE,
    VERTEX,
    TSTR,
    # BYTESTRUCT,
)

from QGIS_VDO.vdo.consts import (
    struct_WORD,
    struct_4WORD,
    struct_WORD_TWICE,
    BITS_IN_ASCII,
    BITS_IN_BYTE,
    BITS_IN_WORD,
    BITS_IN_UINT,
    LOOKUP_CHAR_BYTES,
)

from QGIS_VDO.vdo.block_base import block_base


BITS_IN_CATEGORY_TYPE = BITS_IN_BYTE - 1   # packed cat type len = 7 bit

# ТИПЫ БЛОКОВ archived type_1_vdo_pack
# bmw ee bnl:  00 14 15 16 1c 1d 1e # noqa: 00 +sc4-11
# в них незапакованы первые 0х34 # noqa: E116


DEBUG_MODE = False    # посмотреть, что за биты на подходе

# --------- bitstream - Class wrapper for bitarray

"""
https://github.com/fdemusso/OpenCarin/blob/main/docs/carindb/04-cf1-codec.md

9.11.2 Primitives (offsets in CC-93 pbp)
0x3660  uncompressed_sectors(hdr)   bit 0 of hdr[6] -> hdr[7] otherwise blockid&0xff
0x3698  dispatch: if hdr[6]&1 -> init + switch on BLOCK_TYPE:
        - 0x00:                 branch 0x36b4 -> bsr 0x3ea0 (decode_type00)
        - 0x0E:                 branch 0x36be -> bsr 0x4320 (decode_type0E)
        - 0x14, 0x15, 0x16:     branch 0x36c8 -> bsr 0x46aa
        - others > 0x0E (0x10, 0x12, etc.): branch 0x36d2 -> pass length*2048, bsr 0x6a06
            (memset 0 — buffer zeroed because non-rendered)
        otherwise (CF=0): branch 0x3726 (memcpy raw sectors)
0x4798  init(src)        PTRBITS = bits_needed(usize * SECTOR)   [CC-93: SECTOR=2048]
0x47da  copy_raw(dst,n)  memcpy from raw cursor, cursor += n
0x4800  copy_section(base, entry, recsize, plus1)
0x49a8  bits_init()      base = current cursor, bitpos = 0
0x49bc  getbits(n)       BFEXTU (a0){bitpos:n}  -> MSB-first
0x4a68  bits_needed(n)   bits to represent 0..n-1, 16-bit arithmetic
"""


class bitstream():
    '''
    Распаковщик geo-блоков: @ 070EFB07 0014 01 09 [14:MAP__05k200]
    '''
    # __slots__ = ('vdo', 'is_unpacked', '_head_cached', 'type', 'type_name')
    # __slots__ = ('res', 'buffer', 'head', 'map', 'shift_scale', 'li_cat',
    #  'li_shp', 'li_lin', 'li_vrtx', 'li_poi', 'li_tstr')

    def __init__(self, archived_bock: block_base):
        # забираем данные для распаковки
        self.head = archived_bock.head
        self.dbrev = archived_bock.dbrev
        self.subrel = archived_bock.vdo.subrel

        # Максимальная длинна указателя в битах (по размеру распакованного блока, если на 1 меньше - word wrap align)
        # self._const_segsize * self.unarc_segcn Максимально возможное значение адреса; 2 -> 0x800 * 2-1 = 0xfff
        self.max_bits_in_ptr = archived_bock.ptr_bits_needed()      # max possible bits in near offset

        # 0x00, 0x0e и (0x14, 0x15, 0x16, 0x1c, 0x1d, 0x1e) упакованы по-разному
        # ===============================================================================================
        if archived_bock.type in [0x14, 0x15, 0x16, 0x1c, 0x1d, 0x1e]:
            OFFSET_PACKED_DATA = 0x34

            # забираем данные block_basegeo для распаковки
            self.map = archived_bock.map

            # на сколько сдвинуть единицу координат в карте влево, чтобы получить порядок значений COORD
            self.shift_scale = archived_bock.shift_scale

            # упакованы НОМЕРА вертексов, а не offs на них
            self.max_bits_in_vrtxnum = len(f"{(archived_bock.li_vrtx.cnt):b}")

            # константы распаковки
            (
                self.max_bits_id_line_if_0,    # noqa id line, сколько бит читать, если флаг показывает отсутствие - 1-32, 0-this
                self.max_bits_id_shape_if_0,   # noqa для id shape (+line?) - сколько бит читать, если флаг показывает отсутствие - 1-32, 0-this
                self.max_bits_in_vertex_delta, # noqa столько бит в дельте XY (8, 9, a)
                unkn_zero
            ) = archived_bock._raw[OFFSET_PACKED_DATA:OFFSET_PACKED_DATA + 4]

            # таблица содержания
            self.li_cat = archived_bock.li_cat  # категории
            self.li_shp = archived_bock.li_shp     # полигоны
            self.li_lin = archived_bock.li_lin      # полилинии
            self.li_vrtx = archived_bock.li_vrtx     # x, y точек
            self.li_poi = archived_bock.li_poi          # хз, что это, но это не POI
            self.li_tstr = archived_bock.li_tstr        # наименования на разных языках

            self._buf_bytes = bytes(archived_bock._raw[OFFSET_PACKED_DATA + 4:])
            self._buf_idx = 0
            
            # ----------------------------------------- 070CF805 0014 01 07 [14:MAP__05k200] id_line_if_0 = 0???
            # debug raises - временно для отладки, потом вообще закомментировать эти проверки
            # if self.max_bits_id_line_if_0 not in [0, 5, 0xa, 0xb, 0xc, 0xd, 0xe, 0xf, 0x10, 0x11, 0x12, 0x13, 0x14, 0x15]:   # noqa
            #     raise ValueError(self.max_bits_id_line_if_0, f"0x{self.max_bits_id_line_if_0:X} .max_bits_id_line_if_0")  # noqa 19/0x13 ?
            # if self.max_bits_in_vertex_delta not in [0, 7, 8, 9, 0x0a, 0xb, 0xc]:
            #     raise ValueError(self.max_bits_in_vertex_delta, f"0x{self.max_bits_in_vertex_delta:X} .max_bits_in_vertex_delta")  # noqa
            #     # bmw 07157901 001E 01 02 [1E:MAP__11k_11] = 0!! bits
            if unkn_zero not in [0]:        # no cov unk_0 = 60 in _0x1d_0x07151504
                raise ValueError(unkn_zero, f"0x{unkn_zero} .unkn_zero")
            pass

            if DEBUG_MODE:  # no cov
                # в буффер - запакованную часть блока, далее self.unpack полностью распакует
                from bitarray import bitarray
                # запакованное тело
                arc = archived_bock._raw[OFFSET_PACKED_DATA + 4:]
                self._bitarray_view = bitarray(buffer=arc, endian='big')
        
            # оставляем незапакованное начало
            self.unpacked = bytearray(archived_bock._raw[:OFFSET_PACKED_DATA])
            # чтобы после распаковки нормально работал блок - добиваем размер нулями 10110001
            self.unpacked += b'\x00' * (self.head.sizeofblock - len(self.unpacked))
            
            self._unpack_14()
        # ===============================================================================================
        elif archived_bock.type == 0x00:
            raise NotImplementedError(f"Распаковка блоков типа {archived_bock.head.bltype} не реализована")
        # ===============================================================================================
        elif archived_bock.type == 0x0E:
            OFFSET_PACKED_DATA = 0x30
            #
            self.lis0_brif = archived_bock.lis0_brif
            self.lis1_more = archived_bock.lis1_more
            self.lis2_addinfo = archived_bock.lis2_addinfo
            self.bladdr_0e_next = archived_bock.bladdr_0e_next
            self.bladdr_0e_prev = archived_bock.bladdr_0e_prev
            #
            self.unpacked = bytearray(self.head.sizeofblock)
            self.unpacked[:OFFSET_PACKED_DATA] = archived_bock._raw[:OFFSET_PACKED_DATA]
            self.packed = archived_bock._raw[OFFSET_PACKED_DATA:]

            self._unpack_0E()

        else:       # no coverage : FW не работает с иными блоками
            raise TypeError(f"Block type {archived_bock.head.bltype} cant be packed CF=1")

    @property
    def ba_(self):      # no cov ba_current
        """
        В режиме отладки смотреть, какие биты следующие ДОЛЖНЫ быть
        """
        if not DEBUG_MODE:      # no cov
            return "Should DEBUG_MODE on"
        return self._bitarray_view[self._buf_idx:self._buf_idx + 20]

    def decode(self):
        return self.unpacked

    # -------------------------------------------------------------------------------

    def _unpack_0E(self) -> bytes:
        """
        функция, возвращает распакованный _raw
        для блоков типов 0e в архивах CF=1
        fdemusso (c) decoder_0e
        """
        # init values
        prev = 0
        next = 2
        # qty S2 addinfo COORD and FAR_LIST elements
        count_N = struct_WORD.unpack(self.packed[prev:next])[0]
        prev = next
        next += count_N * 12    # 12 = len(COORD+BLADDR)
        # anchor table S2: COORD and BLADDR for FAR_LIST
        raw_12 = self.packed[prev:next]    # anchor table S2
        prev = next
        next += 2
        # M_hi <- bits_if0_houseno, M_lo <- bits_LIST_cnt
        mhi_mlo = self.packed[prev:next]
        M_hi, M_lo = mhi_mlo[0], mhi_mlo[1]

        # packed data
        self._buf_bytes = bytes(self.packed[next:])
        self._buf_idx = 0

        """
        _dec_0e_s0(ctx, e1, e2)
        _dec_0e_s1(ctx, e2)
        _dec_0e_s2(ctx, count_N, raw_12, M_hi, M_lo)

        s2_rec = ctx.T(T_REC_S2_0E)
        dec_text(ctx, floor=e2.off + e2.count * s2_rec)
        """
        #
        self._S0_0E_unpack_brifs()     # _dec_0e_s0(ctx, e1, e2)
        self._S1_0E_unpack_more()      # _dec_0e_s1(ctx, e2)
        # _dec_0e_s2(ctx, count_N, raw_12, M_hi, M_lo)
        self._S2_0E_unpack_addinfo(count_N, raw_12, M_hi, M_lo)

        """
        s2_rec = ctx.T(T_REC_S2_0E)
        dec_text(ctx, floor=e2.off + e2.count * s2_rec)
        """
        s2_rec = 24         # ADDITIONAL_INFO_0E.size
        # dec_text(ctx, floor=e2.off + e2.count * s2_rec)
        floor = self.lis2_addinfo.ptr + self.lis2_addinfo.cnt * s2_rec
        self.__unpack_text(floor)

    def _S2_0E_unpack_addinfo(self, count_N: int, raw_12: bytes, M_hi: int, M_lo: int) -> None:
        """
        _dec_0e_s2(ctx, count_N, raw_12, M_hi, M_lo) (c) fdemusso

            Output per record 24 byte (✅ VERIFIED 2026-09-19, oracle: pbp m68k write trace):
            +0   i32 longtitude x_anc        (anchor[idx_N] bytes 0-3, raw copy — memmove pbp+0x41d4)
            +4   i32 latitude y_anc        (anchor[idx_N] bytes 4-7, raw copy — memmove pbp+0x41d4)
            +8   u16 houseno_even_from raw_delta[0] (getbits(1)→is_16; getbits(16 if is_16 else M_hi))
            +10  u16 houseno_even_to raw_delta[1]
            +12  u16 houseno_odd_from raw_delta[2]
            +14  u16 houseno_odd_to raw_delta[3]
            +16  i32 FAR_LIST tile_0x00 anchor_f2   (anchor[idx_N] bytes 8-11, raw copy — memmove pbp+0x41ee)
            +20  u16 val1 = getbits(s2_offset_bits(subrel)) << 1   (13 or 15 bits)
            +22  u16 val2 = getbits(M_lo)
        """
        # self.lis2_addinfo    e2 = ctx.entry(2)
        idx_N_bits = bits_needed(count_N)
        s2_rec = 24         # ctx.T(T_REC_S2_0E)   T_REC_S2_0E=66

        for i in range(self.lis2_addinfo.cnt):
            base = self.lis2_addinfo.ptr + i * s2_rec
            idx_N = self.pop(idx_N_bits)
            
            if idx_N < count_N:
                anc = idx_N * 12
                self.unpacked[base:base + 8] = raw_12[anc:anc + 8]              # COORD
                self.unpacked[base + 16:base + 20] = raw_12[anc + 8:anc + 12]   # FAR_LIST

            # house numbers, even-odd from-to
            if self.pop(1):  # has_deltas
                raw_d = []
                for _ in range(4):
                    is_16 = self.pop(1)
                    w = 16 if is_16 else M_hi
                    raw_d.append(self.pop(w))
            else:
                raw_d = [0x7FFF] * 4
            # struct.pack_into(">HHHH", ctx.dst, base + 8, *raw_d)
            struct_4WORD.pack_into(self.unpacked, base + 8, *raw_d)

            # LIST for FAR_LIST
            val1 = self.pop(s2_offset_bits(self.subrel)) << 1   # LIST.ptr
            val2 = self.pop(M_lo)                                   # LIST.cnt
            struct_WORD_TWICE.pack_into(self.unpacked, base + 20, val1 & 0xFFFF, val2 & 0xFFFF)
        return

    def _S0_0E_unpack_brifs(self) -> None:
        """
        block 0x0E cf=1 unpacker
        S0 brifs unpack
        """
        pb = self.max_bits_in_ptr               # pb = ctx.ptrbits
        pb_s1 = bits_needed(self.lis1_more.cnt)     # pb_s1 = bits_needed(e1.count)
        s1_rec = 6 if self.dbrev == 34 else 4   # 6 or 4  s1_rec = ctx.T(T_REC_S1_0E) 65

        for cur, prev, _first in _walk(self.lis0_brif, 8):       # T(T_REC_S0_0E) - brif size
            self._unpack_write_short(pb, offset=cur)
            # flags_lo = self.pop(2)
            # flags_hi = self.pop(1) << 4
            flags = self.pop(2) | (self.pop(1) << 4)
            self.unpacked[cur + 2] = flags
            if self.pop(1):
                self._unpack_write_byte(3, offset=cur + 3)
                self._unpack_write_short(pb, offset=cur + 4)
            elif prev >= 0:
                self.unpacked[cur + 3] = self.unpacked[prev + 3]
                self.unpacked[cur + 4:cur + 6] = self.unpacked[prev + 4:prev + 6]
            more_idx = self.pop(pb_s1)
            self.unpacked[cur + 6:cur + 8] = struct_WORD.pack(more_idx * s1_rec + self.lis1_more.ptr)

    def _S1_0E_unpack_more(self) -> None:
        """
        block 0x0E cf=1 unpacker
        S1 more unpack
            pb_s2 = bits_needed(e2.count)
            s1_rec = ctx.T(T_REC_S1_0E)
            s2_rec = ctx.T(T_REC_S2_0E)

            for cur, _prev, _first in _walk(ctx, 1, s1_rec):
                s2_idx = ctx.g(pb_s2)
                ctx.w(cur + 0, e2.off + s2_idx * s2_rec)          # ptr -> sezione 2
                cnt = ctx.g(pb_s2) + 2 if ctx.g(1) else 1
                ctx.b(cur + 2, cnt)                                # count
                ctx.b(cur + 3, ctx.g(1))                           # flag
        """
        pb_s2 = bits_needed(self.lis2_addinfo.cnt)
        s1_rec = 6 if self.dbrev == 34 else 4          # s1_rec = ctx.T(T_REC_S1_0E) 65, MORE_INFO_0x0E.size
        s2_rec = 0x18       # ctx.T(T_REC_S2_0E) 66, ADDITIONAL_INFO_0E.size

        for cur, _prev, _first in _walk(self.lis1_more, s1_rec):
            s2_idx = self.pop(pb_s2)            # ptr -> sezione 2
            self.unpacked[cur + 0:cur + 2] = struct_WORD.pack(s2_idx * s2_rec + self.lis2_addinfo.ptr)
            if self.pop(1):                     # count
                cnt = self.pop(pb_s2) + 2
            else:
                cnt = 1
            self.unpacked[cur + 2] = cnt
            self._unpack_write_byte(1, offset=cur + 3)          # flag
                        
    # -------------------------------------------------------------------------------

    def _unpack_14(self) -> bytes:      # noqa 'bit_stream.unpack' is too complex (23)Flake8(C901)
        """
        функция, возвращает распакованный _raw
        для блоков типов 14 15 16 1c 1d 1e в архивах CF=1
        """
        # from FW
        floor = self._sections_end()
        
        # <<<<<<<<<< 1 GEO_CATEGORY     # S0 (T[0x3b]=4)
        # cat = self.__S0_unpack_categories()
        # h = cat.hex()
        self.__S0_unpack_categories()
        
        # <<<<<<<<<< 2 GEO_SHAPE    # S1 (T[0x3a]=20)
        # shp = self.__S1_unpack_shapes()
        # h = shp.hex()
        self.__S1_unpack_shapes()

        # <<<<<<<<<< 3 GEO_LINE     # S2 (T[0x3c]=16)
        self.__S2_unpack_lines()

        # <<<<<<<<<< 4 VERTEX, дальше запакованы вертексы, delta-coding
        self.__S3_unpack_vertexes()        # S3
        
        # <<<<<<<<<< 5 ZERO ENDED STRINGS unpack, but add to self.res only after TSTRrs e4 (T[0x15]=6)
        # floor = sections_end(ctx)
        self.__unpack_text(floor)
        # self.__unpack_all_strings()

        if self.dbrev < 0x14:   # no cov from FW
            return
        
        #  w5 = bytes(ctx.g(8) for _ in range(5))
        # Параметры распаковки from FW
        # w5 = self.pop(8 * 5).tobytes()
        w5 = self.pop(BITS_IN_BYTE * 5).to_bytes(5, 'big')
        if DEBUG_MODE:
            print(w5.hex())
        
        # >>>>>>>>>>>>>>>> PASS_20 fill shp and lin values and remove_zeroes
        
        #     _section(ctx, 4, t[T_REC_E4_141516], KIND_E4, PASS_20, st)
        # 4th entry of header (passata DB-REL>=20) item? li_poi?
        self.__KIND_E4_PASS_20_poi(w5)
        
        # fill   ZeroWord align??????
        # _section(ctx, 1, t[T_REC_S1_141516], KIND_S1, PASS_20, st)  #
        self.__fill_shp_PASS_20(w5)
        
        #
        # _section(ctx, 2, t[T_REC_S2_141516], KIND_S2, PASS_20, st)
        self.__fill_lin_PASS_20(w5)

        if self.dbrev < 0x17:                                      # no cov FW +0x4f00
            return
        
        # <<<<<<<<<< TSTRs  - # далее в архиве запакованы собственно TSTR
        # _section(ctx, 5, t[T_REC_E5_141516], KIND_E5, PASS_23, st)
        self.__S5_unpack_tstrs()

        # >>>>>>>>>>>>>>>> PASS_23 fill shp and lin values
        
        # Fill shapes TSTR values
        # _section(ctx, 1, t[T_REC_S1_141516], KIND_S1, PASS_23, st)
        self.__fill_shp_PASS_23()

        # Fill lines - 2 last fields^ p_tstr and (in sc=5) country code
        self.__fill_lin_PASS_23()
        
        # >>>>>>>>>>>>>>>>
        if self.pop(1):
            self.__unpack_text(floor)
        # что? второй вызов? ДА! from FW
        if self.pop(1):
            self.__unpack_text(floor)

        # >>>>>>>>>>>>>>>>
        if self.dbrev > 0x17:        # seen on DB-REL 34; not read by RR 0101 (see _s2_tail)
            self.__S2_tail()

        return

    #

    def __S2_tail(self) -> None:
        """
        
        """
        if not self.li_lin.cnt:
            return
        
        offset = self.li_lin.ptr + 0x0E
        prev = None
        for k in range(self.li_lin.cnt + 1):
            if self.pop(1):
                self._unpack_write_short(BITS_IN_WORD, offset=offset)
                prev = offset
            elif prev is None:  # no cov
                raise ValueError(f"S2 GEO_LINE record at {offset - 0x0E}: first record inherits +0x0e")
            offset += GEO_LINE.size
            
        return

    def __KIND_E4_PASS_20_poi(self, w5: bytes) -> None:
        """
        wtf? 1to1 from fw
        _section(ctx, 4, t[T_REC_E4_141516], KIND_E4, PASS_20, st)
         4th entry of
        T_REC_E4_141516 = 0x15   sezione 4 (passata DB-REL>=20) item?
        bmw t[0x15] = 6
        # w5'70 d0 40 00 00'
        ...
        def _flag_or(ctx: Cf1Context, width: int) -> int:
            # getbits(1) ? getbits(16) : getbits(width) — used by passes 0x14 (RR +0x46ec, +0x4880)
            return ctx.g(16) if ctx.g(1) else ctx.g(width)
            ...
        elif kind == KIND_E4 and pas == PASS_20:      # +0x4914
            for f in range(3):
                ctx.w(cur + 2 * f, _flag_or(ctx, st.w5[2 + f]))
        """
        if not self.li_poi.cnt:
            return

        offset = self.li_poi.ptr
        for _ in range(self.li_poi.cnt):
            # from fw
            for f in range(3):
                if self.pop(1):
                    width = BITS_IN_WORD
                else:
                    width = w5[2 + f]
                self._unpack_write_short(width, offset=offset + 2 * f)
            offset += 6     # size of 'POI'
        #
        return

    def __fill_shp_PASS_20(self, w5: bytes) -> None:
        """
        ...
        0x10: WORD ZeroWord
        
        _section(ctx, 1, t[T_REC_S1_141516], KIND_S1, PASS_20, st)

                ctx.w(cur + 0x10, ctx.g(pb - 1) << 1)
                _flag_or(ctx, st.w5[0])               # read, not stored
        """
        if not self.li_shp.cnt:
            return
        
        offset = self.li_shp.ptr + 0x10     # ZeroWord align
        for _ in range(self.li_shp.cnt + 1):
            self._unpack_write_short(self.max_bits_in_ptr - 1, 1, offset=offset)
            self._flag_or(w5[0])    # w5[0] read, not stored
            # debug = self._flag_or(w5[0])    # w5[0] read, not stored
            offset += GEO_SHAPE.size
        return

    def __fill_lin_PASS_20(self, w5: bytes) -> None:
        """
        _section(ctx, 2, t[T_REC_S2_141516], KIND_S2, PASS_20, st)
        ...
        elif pas == PASS_20:                      # +0x483c
            ctx.w(cur + 8, ctx.g(pb - 1) << 1)
            ctx.w(cur + 0x0A, _flag_or(ctx, st.w5[1]))
        """
        if not self.li_lin.cnt:
            return

        offset = self.li_lin.ptr + 8        # ptr_linesign
        for _ in range(self.li_lin.cnt + 1):
            self._unpack_write_short(self.max_bits_in_ptr - 1, 1, offset=offset)
            if self.pop(1):
                self._unpack_write_short(BITS_IN_WORD, offset=offset + 2)
            else:
                self._unpack_write_short(w5[1], offset=offset + 2)
            offset += GEO_LINE.size

        return

    def __fill_shp_PASS_23(self) -> None:
        """
        ...
        0x0c: WORD ptr_to_table_to_strings
        ctx.w(cur + 0x12, ctx.g(pb - 1) << 1)
        """
        if not self.li_shp.cnt:
            return

        offset = self.li_shp.ptr + 0x12
        for _ in range(self.li_shp.cnt + 1):
            self._unpack_write_short(self.max_bits_in_ptr - 1, 1, offset=offset)
            offset += GEO_SHAPE.size
        
        return

    def __fill_lin_PASS_23(self) -> None:
        """
        ...
        12: WORD - PTR ptr2tstr на TSTR на p_str_name, наименование линии (мультиязычность?)
        14: WORD  in sc=5 this country code
        ctx.w(cur + 0x0C, ctx.g(pb - 1) << 1)
        """
        if not self.li_lin.cnt:
            return
        offset = self.li_lin.ptr + 0x0c
        for _ in range(self.li_lin.cnt + 1):
            self._unpack_write_short(self.max_bits_in_ptr - 1, 1, offset=offset)
            offset += GEO_LINE.size
            
        return

    def _sections_end(self) -> int:
        """
        """
        """First byte past the last non-empty record section (where the text starts)."""
        recs = [self.li_cat, self.li_shp, self.li_lin, self.li_vrtx, self.li_poi, self.li_tstr]
        S4_POI_SIZE = 6
        objs = [GEO_CATEGORY.size, GEO_SHAPE.size, GEO_LINE.size, VERTEX.size, S4_POI_SIZE, TSTR.size]
        # hi = t[T_PROLOG_141516]
        hi = 0x34   # TODO - REWORK!!! сейчас "как есть" - первый байт после пролога захардкодил
        for i, rec in enumerate(recs):
            if rec.cnt:
                hi = max(hi, rec.ptr + (rec.cnt + (1 if i < 3 else 0)) * objs[i])

            #     for i, rec in enumerate(recs):
            # e = ctx.entry(i)
            # if e.count:
            #     hi = max(hi, e.off + (e.count + (1 if i < 3 else 0)) * rec)
        return hi

    # ------------ ФУНКЦИИ РАСПАКОВКИ СЕКЦИЙ  -----------
    def __S0_unpack_categories(self) -> None:
        """
        S0 (T[0x3b]=4)  +0 u8 category (7 bits), +1 u8 draw flag, +2 u16 S1/S2 offset

        0: BYTE  en_GEO_CATEGORY                   <--- 7 bits
        1: BYTE  0poligon_1poliline en_DRAW_TYPE   <--- 1 bit
        2: WORD  ptr_to_category PTR               <--- max_PTR_bits-1 bits
        """
        if not self.li_cat.cnt:     # no coverage
            return
        # <<<<<<<<<< GEO_CATEGORY
        # Для каждой геокатегории - лишнее, нелогично паковать без категорий
        # +1 - всегда есть завершающий итем, нулевой
        # res0 = self.unpacked.hex(' ', -4)
        for rec_idx in range(self.li_cat.cnt + 1):      # noqa
            offset = self.li_cat.ptr + rec_idx * GEO_CATEGORY.size

            # /0/ en_GEO_CATEGORY
            self._unpack_write_byte(BITS_IN_CATEGORY_TYPE, offset=offset)    # 7 bit на

            # /1/ 0poligon_1poliline
            self._unpack_write_byte(1, offset=offset + 1)    # 1 бит на полигон0/полилиния1

            # /2/ ptr_to_category
            # left shift 1 - т.к. last = 0 always in this ptr
            # max_bits_in_ptr - 1 максимальное к-во бит для near ссылки на word
            self._unpack_write_short(self.max_bits_in_ptr - 1, 1, offset=offset + 2)
        # res1 = self.unpacked.hex(' ', -4)
        return

    def __S1_unpack_shapes(self) -> None:
        """
        S1 (T[0x3a]=20) +0 name, +2 S3 offset, +4 u32, +8 i32 X, +12 i32 Y,
                +0x10 u16 (always 0 on plain blocks), +0x12 e5 offset

        0:  WORD - ptr2string <--- word, ptr 2 zero-ended string
        2:  WORD   ptr2firstObjVertex  <--- запакованы не offs, а номера вертексов, vertnum,
                    надо расчитывать ptr - offset
        4:  DWORD  id <----- read bit, if 1 - read next32bits is id, if not - so, not
        8:  COORD - qword <--- coord 64bits
        16: ZeroWord align <--- no in arc
        18: WORD ptr_to_table_to_strings, unarc by calculate CURR_PTR_PTSTR +4 - next ptstr
        == # в хвостовом vertex = ptrStrTable, последний pstrt = pstrt + 4*pstr.cnt
        """
        if not self.li_shp.cnt:
            return

        # res0 = self.unpacked.hex(' ', -4)
        # если есть shapes - замкнутые полигоны - распаковываем
        for rec_idx in range(self.li_shp.cnt + 1):      # +1 - всегда есть завершающий итем, нулевой
            offset = self.li_shp.ptr + rec_idx * GEO_SHAPE.size
            # <<<<<<<<<< GEO_SHAPE
            # /0/ WORD - ptr2string <--- word, ptr to zero-ended string
            self._unpack_write_short(self.max_bits_in_ptr, offset=offset)
            
            # /1/ WORD, ptr 2 first vertex (упакованы НОМЕРА vrtx)
            self._unpack_vrtx_ptr(offset + 2)

            # /2/  dword, id
            #id - если следующий бит = 1, ЕСТЬ 32бит ID, иначе bits_to_unpack_then_zero
            qty = BITS_IN_UINT if self.pop(1) else self.max_bits_id_shape_if_0
            self._unpack_write_uint(qty, offset=offset + 4)
    
            # /3/  dword dword - coord, here '08 c0 00 a0 40 01 8d 00'
            # координаты - они есть, всегда. Просто лежат без упаковки  '0010010001110101000001011000010011100010'
            # lon = self._unpack_write_uint(BITS_IN_UINT, offset=offset + 8)        # _lon
            # lat = self._unpack_write_uint(BITS_IN_UINT, offset=offset + 12)       # _lat
            self._unpack_write_uint(BITS_IN_UINT, offset=offset + 8)
            self._unpack_write_uint(BITS_IN_UINT, offset=offset + 12)
    
            # >>>>>>>>>> - а ВСЁ, более ничего запакованного нет. Поэтому остальное добиваем нулями
            # /4/ WORD ZeroWord align
            # /5/ WORD ptr_to_table_to_strings (указатель на ПЕРВЫЙ TSTR, запаковано в другом месте)
            # zeroTail = b'\x00' * 4    # 2 * word bytes -> размер GEO_SHAPE полный
        # res1 = self.unpacked.hex(' ', -4)
        return
            
    def __S2_unpack_lines(self) -> None:
        """
        S2 (T[0x3c]=16) +0 name, +2 S3 offset, +4 u32, +8 e4 offset, +0x0a u16,
            +0x0c e5 offset, +0x0e u16 (_s2_tail)

        Geo - poligon
        0:  WORD - PTR    p_str_name - ptr на 0-ended str; =max_ptr_bit_len
        2:  WORD - PTR    ptr_vrtx - vrtx num; =max_vrtx_num_bits_len
        4:  DWORD         id; 1 =32; 0 =max_bits_id_line_if_0
        8:  WORD - PTR   ptr_linesign? ptr2первый TSTR? наименование области?
        10: WORD  -  ptr2poi? подозрение, *10=скорость sc=5
        12: WORD - PTR ptr2tstr на TSTR на p_str_name, наименование линии (мультиязычность?)
                (Самый первый - 34B4 из последнего shp
        14: WORD  _s2_lines_tail
        """
        if not self.li_lin.cnt:
            return

        # для каждой полилинии
        for rec_idx in range(self.li_lin.cnt + 1):      # +1 - всегда есть завершающий итем, нулевой
            offset = self.li_lin.ptr + rec_idx * GEO_LINE.size
            # <<<<<<<<<< GEO_LINE
            # /0/ p_str_name
            self._unpack_write_short(self.max_bits_in_ptr, offset=offset)

            # /1/ WORD, ptr 2 first vertex (упакованы НОМЕРА vrtx)
            self._unpack_vrtx_ptr(offset + 2)

            # /2/ > DWORD id ?? (полный ли DWORD? если нет, то сколько бит грузить?)
            if self.pop(1):
                self._unpack_write_uint(BITS_IN_UINT, offset=offset + 4)
            else:
                self._unpack_write_uint(self.max_bits_id_line_if_0, offset=offset + 4)    # bits_to_unpack_then_zero

            # /3/ WORD CALC  ptr_POI, но если POI нет, то на ptr2first TSTR (CALCULATE == tos.li_tstr.ptr)
            # self.result += struct_WORD.pack(self.parent.li_tstr.ptr)
            # -----> просто нули.
            # ptr_linesign = b'\x00' * 2

            # /4/  align? max_speed? 0x0b, 0x0c, 0x00 etc
            # ptr2poi = b'\x00' * 2

            # /5/ ptr2table CALC  this_will_increment  CALC если p_str_name ПРЕДЫДУЩЕГО == 0, то НЕ инкрементируется
            # ptr2tstr = b'\x00' * 2

            # /6/ CALC 2 байта , в 16, 15 - код страны en_TeleAtlasRegion.
            # shrtEnd = b'\x00' * 2

        return

    def __S3_unpack_vertexes(self) -> None:
        """
        S3              8 B absolute i32 X, Y, or 4 B u16 local x, y (delta coded)
        Why 4B???? stop. coord vs vertex
        """
        if not self.li_vrtx.cnt:
            return                  # pragma: no cover imposibry

        # первые2 значения - рассматриваем, как xy начальных точек.
        # упаковываем to VRTX — напрямую, т.к. это уже готовые значения
        prev_x = self._unpack_write_short(BITS_IN_WORD, offset=self.li_vrtx.ptr, is_return_int=True)
        prev_y = self._unpack_write_short(BITS_IN_WORD, offset=self.li_vrtx.ptr + 2, is_return_int=True)

        # распаковка дельта-кодированных локальных координат
        for vrtx_idx in range(self.li_vrtx.cnt - 1):     # minus 1st xy
            # beg = self.ba[self._buf_idx:self._buf_idx + 120]
            prev_x = self._unpack_half(prev_x)      # x
            prev_y = self._unpack_half(prev_y)      # y
            if prev_x < 0 or prev_y < 0:            # no coverage
                raise ValueError(f"idx:{vrtx_idx} prev_x: {prev_x}, prev_y:{prev_y}")

            # упаковка в vertex
            offset = self.li_vrtx.ptr + (vrtx_idx + 1) * VERTEX.size
            self.unpacked[offset:offset + 2] = prev_x.to_bytes(2, 'big')
            self.unpacked[offset + 2:offset + 4] = prev_y.to_bytes(2, 'big')

        return

    def _unpack_half(self, prev: int) -> int:
        """
        x и y упакованы дельта-кодированием с префиксным кодом:
        0 - сложить с prev, 10-вычесть из prev, 11 - прочитать и вернуть новое значение
        Args:
           prev: предыдущее значение
        Returns:
           расчитанное значение
        """

        if self.pop(1):
            if self.pop(1):     # 11
                return self.pop(BITS_IN_WORD)
            else:               # 10
                return prev - self.pop(self.max_bits_in_vertex_delta)
        return prev + self.pop(self.max_bits_in_vertex_delta)   # 0

    def __unpack_text(self, floor: int = None) -> None:
        """
        FW-like реализация распаковки строк
        pbp+0x4862 — blob dei nomi, codice a prefisso + dizionario di blocco.

        `floor` is the first byte past the block's record sections; it defaults
        to the type 0x00 layout (`_sections_end`). Other block types pass theirs.

        The DB-REL >= 23 pass ends with two optional dec_text calls. Until
        2026-09-28 the port skipped the pass 0x15 sentinel record, so their flag
        bits were read misaligned and fired with garbage (start, end) ranges that
        overwrote decoded geometry (section 7 shape points turned into repeated
        "aa", 0x6161). With the stream aligned every range lands after the
        sections; writes below `floor` stay suppressed as a guard.
        """
        CHARMAP = bytes.fromhex(
            "61657374720020646768696c6e6f"
            "e0e1e2e3e4e5e7e8e9eaebecedeeeff1f2f3f4f5f6f8f9fafbfcfdac"
        )
        # ['a', 'e', 's', 't', 'r', '\x00', ' ', 'd', 'g', 'h', 'i', 'l', 'n', 'o',
        #  'à', 'á', 'â', 'ã', 'ä', 'å', 'ç', 'è', 'é', 'ê', 'ë', 'ì', 'í', 'î', 'ï',
        # 'ñ', 'ò', 'ó', 'ô', 'õ', 'ö', 'ø', 'ù', 'ú', 'û', 'ü', 'ý', '¬']
        # ch = {(ch, chr(ch)) for ch in CHARMAP}
        # ^^^ первыми запакованы 2 ptr - начало и окончание блока строк
        ptr_start = self.pop(self.max_bits_in_ptr)
        ptr_end = self.pop(self.max_bits_in_ptr)
        if ptr_start == 0 and ptr_end == 0:
            return b''  # а вот так в FW реализовано.
        # strings_length = ptr_end - ptr_start

        words = []
        for _ in range(6):      # yeap, hardcoded
            n = self.pop(5)     # i think first '000' - is marker of cnt bits
            wbuf = bytearray(n)
            for w_idx in range(n):
                wbuf[w_idx] = self._unpack_byte(7)
            words.append(bytes(wbuf))
        if floor is None:
            floor = self._sections_end()
        # ok = start <= end < len(ctx.dst) and start >= floor
        ok = ptr_start <= ptr_end and ptr_start >= floor
        p = ptr_start
        while p <= ptr_end:      # while p <= end and p < len(ctx.dst):
            code = self.pop(2)
            if code == 0:
                v = CHARMAP[self.pop(1)]
            elif code == 1:
                v = CHARMAP[2 + self.pop(2)]
            elif code == 2:
                v = CHARMAP[6 + self.pop(3)]
            else:
                v = self.pop(7)
                if v <= 0x26:
                    if v > 0x1B:
                        w = words[v - 0x21]
                        if ok:
                            self.unpacked[p : p + len(w)] = w
                        p += len(w)
                        continue
                    v = CHARMAP[14 + v]
            if ok:
                self.unpacked[p] = v
            p += 1
        # thats all folks
        return

    def __unpack_all_strings(self) -> None:   # no cov
        """
        Распаковка текстовых строк. Весьма оригинальная реализация Хаффмана.
        Returns:
            (ptr_beg, ptr_end, bin_text)
            ptr_beg :   int - начальный адрес строк
            ptr_end :   int - - окончание строк, адрес конца всех строк
            bin_text:   bytes бинарное представление строковой части zero-ended строк
        
        :LOOKUP_CHAR_BYTES: Базовая константная таблица соответствия на 14 char,
        :preambula:  - хранит 6 сочетаний
        :ascii: Если символ ни там, ни там - win1250, причем, если ascii до ' ' - то = ascii + 0xe0
        """
        
        # ^^^ первыми запакованы 2 ptr - начало и окончание блока строк
        ptr_start = self.pop(self.max_bits_in_ptr)
        ptr_end = self.pop(self.max_bits_in_ptr)
        if ptr_start == 0 and ptr_end == 0:
            return b''  # а вот так в FW реализовано.
        strings_length = ptr_end - ptr_start

        #  ^^^  далее - подготовка преамбулы для хаффмановского декодирования
        # преамбула - словарь из 6 элементов с ключами от 110100001 до 110100110.
        # адаптивная по блокам таблица часто встречающихся до 3-х char
        # Причём "пустые" элементы = b'A'

        # но 11 это преамбула, поэтому от 0100001 до 0100110
        preambula = {}
        for k in range(0b0100001, 0b0100111):
            # первые 3 бита = 000
            if beg_marker := self.pop(3):             # val.to01() != '000':
                raise ValueError(f"WTF? В начале строк преамбулы ожидалось 000, а не '{beg_marker:3b}'")    # noqa

            # затем 2 бита - количество ascii chars для чтения
            if not (n := self.pop(2)):         #  11 и 01 точно да, а остальные варианты - хз.  # noqa
                # Вроде 00 не может быть - иначе зачем 6 шт где не кодируется ничего?
                raise ValueError(f"WTF? В количестве ch преамбулы не ожидалось 00, а тут '{n:2b}'")    # noqa
            #теперь загрузить n chars
            val = b''
            for _ in range(n):
                # и грузятся ascii коды по 7 бит
                iso_ch = self.pop(BITS_IN_ASCII)
                val += bytes((iso_ch,))          # короче и быстрее
            preambula[k] = val

        #   ^^^  и вот только теперь пошли буквы, закодированные ....эммм.
        # .. как бы хафманом, но с нюансами
        bin_str = b''
        # for _ in range(strings_length):  b'rolvs\xf5!stjern\xf5!$l\xf5!mager\xf5!seiland\x00s\xf5r\xf5'
        while len(bin_str) < strings_length:
            prefix = self.pop(2)
            if prefix == 3:           # prefix.to01() == '11':
                ba = self.pop(BITS_IN_ASCII)
                if ba in preambula:
                    # о, сокращённенькое из преамбулы
                    pre_chars = preambula[ba]
                    # но если из преамбулы возвращается А
                    if pre_chars == b'A':
                        bin_str += bytes((ba,))    # просто добавить байт
                    else:
                        bin_str += pre_chars
                elif ba < 32:       # похоже загрузить ascii до ' '
                    """
                    ISO 8859-2 xor win1250?
                    ISO-8859-1 / Latin-1
                    """
                    # а это 1250
                    ascii = 0xe0 + ba  # угу, эмпирическое волшебное число 0xE0
                    # ascii = ascii.to_bytes(1, byteorder='big')
                    bin_str += bytes((ascii,))   # w1250 0xF5 символ ő
                else:
                    # или ascii код буквы
                    # ascii = ba
                    bin_str += bytes((ba,))   # bin_str += ba.to_bytes(1, byteorder='big')
                continue        # всё, данные итерации загружены
            elif prefix == 0:         # prefix.to01() == '00':
                prefix += self.pop(1)
            elif prefix == 1:         # prefix.to01() == '01':
                prefix += self.pop(2)
            else:                               # elif prefix.to01() == '10':
                prefix += self.pop(3)
            # вытаскиваем, что получилось, из дерева и добавляем к результату
            bin_str += LOOKUP_CHAR_BYTES[prefix]

        # всё, упакованные буквы окончились
        self.unpacked[ptr_start:ptr_end] = bin_str

        # debug
        unic = bin_str.replace(b"\x00", b".")
        unic = unic.decode('cp1250')
        # print(unic)
        return

    def __S5_unpack_tstrs(self) -> bytes:
        """
        Каждый запакованный TSTR:
        1 - флаг загружать, или 0 использовать прошлые  <- 1 bit
        ptr =   <- max_ptr_bits
        lang =   <-8 bit
        last_byte =   <- 5 bit -    __shape =   0,
                                    __alias =   2,
                                    __street =  8,
                                    __poliline =0x10

        # noqa
        071515 04  BlockType.MAP__10k400: 0x1d
        Max PTR bits: 12
                        самый хвост :
        0000000000000000000000000000000000000000001100011000000100010101100000110001101001100110001110010100110001111011000100010110001000101101010001011100100010111101000110000000000000000000000000000000000000000000000000000000
        но всё до ...0001 - незначимо
        8c0 15 00   delta 13/19
        1 100011000000 1 00010101 1 00000     1100011000000100010101100000
        1 100011010011 00   8D3  delta 12/18 
        1 100011100101 00   8E5  delta 11/17
        1 100011110110 00   8F6  delta e/14     'more laptevykh' ? 'tauyskaya guba' 'okhotskoe more'
        8B0 <<1        8B4<<1        8B8<<1    8BC<<1      8c0
        10001011000 10001011010 10001011100 10001011110 100011000000
        12-1 len(align word), 4 stucks
        """
        if not self.li_tstr.cnt:
            return
            
        for tstr_idx in range(self.li_tstr.cnt):
            offset = self.li_tstr.ptr + tstr_idx * TSTR.size

            # load or reuse ptr
            if self.pop(1):
                # read ptr
                self._unpack_write_short(self.max_bits_in_ptr, offset=offset)
            # else:       # use prev value tstr_ptr
            # language
            if self.pop(1):
                # read lang
                self._unpack_write_byte(8, offset=offset + 2)
            # else:   # use prev language
            # type
            if self.pop(1):         # 07155F03 001E 01 04 [1E:MAP__11k_11] non-empty bitarray expected
                # read type
                self._unpack_write_byte(5, offset=offset + 3)
            # else:   # use prev type
            
            # "собираем" word + byte + byte: ptr + lang + type
            # tstr = short_ptr + byte_lang + byte_type
            # a_hex = tstr.hex()

        return
    
    # ----------------------------
    # ------------ ФУНКЦИИ РАСПАКОВКИ ПРИМИТИВОВ - byte, short, uint, vrtx_nums -----------

    def pop(self, qty_bits: int) -> int:
        '''Извлечь qty_bits из начала буфера, вернуть int. O(n) на вызов.'''
        if qty_bits == 0:
            return 0
        
        byte_idx = self._buf_idx >> 3
        bit_off = self._buf_idx & 7
        self._buf_idx += qty_bits
        
        n_bytes = (bit_off + qty_bits + 7) >> 3
        raw = self._buf_bytes[byte_idx : byte_idx + n_bytes]
        
        val = int.from_bytes(raw, 'big')
        val >>= (n_bytes * 8 - qty_bits - bit_off)
        val &= (1 << qty_bits) - 1
        
        return val

    def _flag_or(self, width: int) -> int:
        """
        from FW
        getbits(1) ? getbits(16) : getbits(width) — used by passes 0x14
        return ctx.g(16) if ctx.g(1) else ctx.g(width)
        """
        if self.pop(1):
            width = 16

        width = min(width, len(self._buf_bytes) * 8 - self._buf_idx)
        return self.pop(width)

    # def touch(self, qty_bits: int, start: int = 0) -> int:
    #     '''Return qty bits from start W/o(!) deleting'''
    #     byte_idx = start >> 3
    #     bit_off = start & 7
    #     n_bytes = (bit_off + qty_bits + 7) >> 3
    #     raw = self._buf_bytes[byte_idx : byte_idx + n_bytes]
    #     val = int.from_bytes(raw, 'big')
    #     val >>= (n_bytes * 8 - qty_bits)
    #     val &= (1 << qty_bits) - 1
    #     return val

    def _unpack_byte(self, bit_compressed: int, left_shift: int = 0) -> int:
        """
        Распаковать один байт и вернуть int

        Args:
            bit_compressed:  Количество бит для интерпретации, как байт
            left_shift:      сдвиг влево после распаковки
            offset:          позиция в self.unpacked для записи
        Raises:
            ValueError При bit_compressed более чем 8 бита
        """
        if bit_compressed > BITS_IN_BYTE:
            raise NotImplementedError(bit_compressed, f"Значение больше {BITS_IN_BYTE}, _unpack_write_byte")
        
        val = self.pop(bit_compressed)
        # добавить справа нолей на к-во сдвига
        val <<= left_shift
        # оставить только 8 правых бит
        val &= 0xFF
        return val

    def _unpack_write_byte(self, bit_compressed: int, left_shift: int = 0, offset: int = 0) -> None:
        """
        Распаковать один байт и записать в self.unpacked по offset

        Args:
            bit_compressed:  Количество бит для интерпретации, как байт
            left_shift:      сдвиг влево после распаковки
            offset:          позиция в self.unpacked для записи
        Raises:
            ValueError При bit_compressed более чем 8 бита
        """
        if bit_compressed > BITS_IN_BYTE:
            raise NotImplementedError(bit_compressed, f"Значение больше {BITS_IN_BYTE}, _unpack_write_byte")
        
        val = self.pop(bit_compressed)
        # добавить справа нолей на к-во сдвига
        val <<= left_shift
        # оставить только 8 правых бит
        val &= 0xFF
        self.unpacked[offset] = val

    def _unpack_write_short(self, bit_compressed: int,
                            left_shift: int = 0,
                            offset: int = 0,
                            is_return_int=False) -> None | int:
        """
        Распаковать два байта и записать в self.unpacked по offset
        
        Args:
            bit_compressed:  Количество бит для интерпретации, как word
            left_shift:      сдвиг влево после распаковки
            offset:          позиция в self.unpacked для записи
        Raises:
            ValueError При bit_compressed более чем 16 бита
        """
        if not bit_compressed:
            return
        
        if bit_compressed > BITS_IN_WORD:
            raise NotImplementedError(bit_compressed, f"Значение bit больше {BITS_IN_WORD}, _unpack_write_short")
        
        val = self.pop(bit_compressed)
        # добавить справа нолей на к-во сдвига
        val <<= left_shift
        # оставить только 16 правых бит
        val &= 0xFFFF
        self.unpacked[offset:offset + 2] = val.to_bytes(2, 'big')
        if is_return_int and isinstance(val, int):
            return val
    
    def _unpack_write_uint(self, bit_compressed: int, left_shift: int = 0, offset: int = 0) -> None:
        """
        Распаковать четыре байта и записать в self.unpacked по offset

        Args:
            bit_compressed:  Количество бит для интерпретации, как word
            left_shift:      сдвиг влево после распаковки
            offset:          позиция в self.unpacked для записи
        Raises:
            ValueError При bit_compressed более чем 32 бита
        """
        if bit_compressed > BITS_IN_UINT:
            raise NotImplementedError(bit_compressed, f"Значение больше {BITS_IN_UINT}, _unpack_write_uint")
        
        val = self.pop(bit_compressed)
        # добавить справа нолей на к-во сдвига
        val <<= left_shift
        # оставить только 32 правых бит
        val &= 0xFFFFFFFF
        self.unpacked[offset:offset + 4] = val.to_bytes(4, 'big')

    def _unpack_vrtx_ptr(self, offset: int) -> None:
        """
        Запакованы не offs, а номера вертексов, num_vrtx,
        бонус - надо в 4 раза меньше бит, чтобы сохранить
        ptr vrtx - выравнивается по WORD, кратен 4 -> self.max_PTR_bits - 2 (по факту нет, но порядок да)
        
        Args:
            offset: позиция в self.unpacked для записи
        """
        num_vrtx = self.pop(self.max_bits_in_vrtxnum)   # номер 0-го vrtx для распаковываемого объекта
        # offset = от первого li_vrtx.ptr + num_vrtx * size вертекса
        vrtx_offset = self.li_vrtx.ptr + VERTEX.size * num_vrtx
        self.unpacked[offset:offset + 2] = struct_WORD.pack(vrtx_offset)


def s2_offset_bits(subrel: int) -> int:
    """
    for unpack_0x0E
    Width of the S2 `val1` field (SECTION_4 byte offset >> 1).

    13 bits on sub-revision < 9 (CC-93 hardcodes `moveq #$d`, pbp+0x4248;
    CD-IDs 2952 and 21594), 15 bits from sub-revision 9 (CD-IDs 21708 and
    21734, whose `0x00` tiles need offsets up to 33,364). Same +2-bit step as
    the section 6 field of type 0x00 (`db_pub+0x4604`). On the discs tested,
    sub-revision and sector unit change together, so the data alone cannot
    tell which of the two selects the width.
    """
    return 15 if subrel >= 9 else 13


def bits_needed(n: int) -> int:
    """pbp+0x4a68 — numero di bit per rappresentare 0..n-1, aritmetica a 16 bit."""
    v = n & 0xFFFF
    if v == 1:
        return 1
    v = (v - 1) & 0xFFFF
    out = 0
    while v:
        v >>= 1
        out += 1
    return out


# def _walk(ctx: Cf1Context, idx: int, recsize: int):
def _walk(li: LIST, recsize: int):
    """
    (c) fdemusso
    Itera (cur, prev, first) sui record di una sezione.
    перебор записей по list
    Args:
        li: LIST
        recsize: int - record size
    Returns:
        (cur, prev, is_first)
    e = ctx.entry(idx)
    cur, end, prev = e.off, e.off + e.count * recsize, -1
    while cur < end:
        yield cur, prev, cur == e.off
        prev, cur = cur, cur + recsize
    """
    cur, end, prev = li.ptr, li.ptr + li.cnt * recsize, -1
    while cur < end:
        yield cur, prev, cur == li.ptr
        prev, cur = cur, cur + recsize
