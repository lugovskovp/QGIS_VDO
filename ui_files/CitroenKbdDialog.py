#


import os
from qgis.PyQt import uic, QtCore
from qgis.PyQt.QtWidgets import (QDialog, QWidget, QPushButton, QVBoxLayout, QListWidget,     # QApplication,
                                 QDialogButtonBox, QLabel)

# from QGIS_VDO.vdo.blocks.block_0x0A import BRIF_ADDR


from QGIS_VDO.vdo.datatypes import LIST
from QGIS_VDO.vdo.consts import struct_UINT


# buttons geometry consts
BCH_FROMLEFT = 12
BCH_X_STEP = 32
BCH_FROMTOP = 45
BCH_Y_STEP = 30

# consts buttons geometry
BT_WIDTH = 24
BT_SPACE_WIDTH = 3 * 32 + 24
BT_HEIGHT = 24

FORM_CLASS = uic.loadUiType(
    os.path.join(os.path.dirname(__file__), 'CitroenKbdDialog.ui'))[0]

# keys in dict == chr in loreg key('A')=ord('a')
KBD_CH = {ord(ch) + 32 : ch for ch in tuple('ABCDEFGHIJKLMNOPQRSTUVWXYZ')}
# all_symbols = tuple('0123456789., _\'') # but only for chars
KBD_CH = KBD_CH | {ord(ch) : ch for ch in tuple('0123456789., _\'')}


class SelectDialog(QDialog):
    def __init__(self, values, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Выбор значения")       # TODO: translate engin
        self._values = list(values)
        self._selected_index = None

        layout = QVBoxLayout(self)
        layout.addWidget(QLabel("Выберите одно из значений:"))      # TODO: translate engin

        self.list_widget = QListWidget()
        self.list_widget.addItems(self._values)
        self.list_widget.setCurrentRow(0)
        self.list_widget.setMaximumSize(300, 200)
        layout.addWidget(self.list_widget)

        buttons = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)
        self.list_widget.itemDoubleClicked.connect(self.accept)

    def selected_index(self):
        lw = getattr(self, "list_widget", None)
        if lw is not None and lw.currentItem() is not None:
            return lw.currentRow()
        return None

    @classmethod
    def choose(cls, values, parent=None):
        """Возвращает индекс выбранного элемента или None, если отменено/список пуст."""
        values = list(values)
        if not values:
            return None
        if len(values) == 1:
            return 0          # окно не создаём вообще
        dlg = cls(values, parent)
        if dlg.exec() == QDialog.Accepted:
            return dlg.selected_index()
        return None


class CitroenKbdDialog(QDialog, FORM_CLASS):
    """Seems like Citroen navigation computer keyboard """

    @classmethod
    def create(cls, parent: QWidget, keyLevel: str) -> "CitroenKbdDialog | None":
        """Фабричный метод: создаёт диалог или возвращает None."""
        if keyLevel not in parent.addr_ui:
            # должен быть уровень
            return None
        start = parent.addr_ui[keyLevel].get("start")
        if start is None:
            # должен быть tuple (bladddr, list)
            return None
        seq = parent.addr_ui[keyLevel].get("history")
        if not isinstance(seq, list):
            # обнулить, если не список
            return None
        return cls(parent, keyLevel)

        # self.accepted.connect(self.on_finished)
        # self.rejected.connect(self.on_finished)
        # if fpc.block.type == 0x0b:
        #     s = "Country"
        # elif fpc.block.type == 0x0d:
        #     s ="City"
        # elif fpc.block.type == 0x0f:
        #     s = "Road"
        # elif fpc.block.type == 0x11:
        #     s = "POI|house"
        # else:
        #     s = "something"

    def __init__(self, parent: QWidget, keyLevel: str):
        super(CitroenKbdDialog, self).__init__(parent)
        self.parent = parent
        self.keyLevel = keyLevel
        self.vdo = parent.vdo

        self.KBD = {k: (ch, QPushButton(self)) for (k, ch) in KBD_CH.items()}
        self._drawChButtons()    # draw kbd layout
        self.setupUi(self)
        self.l_strLevel.setText(keyLevel)    # put obj name in ui

        # pre-entered values
        (self.ini_bladdr, self.ini_list) = parent.addr_ui[keyLevel].get("start")
        self.result = parent.addr_ui[keyLevel].get("result")
        # последовательность нажатых пользователем клавиш
        self.seq = parent.addr_ui[keyLevel].get("history")

        # push buttons methods
        self.pbDelete.pressed.connect(self.OnDelete)
        self.pbList.pressed.connect(self.OnList)
        self.pbOK.pressed.connect(self.OnOk)
        self.refreshKeyboard()

    def OnDelete(self) -> None:
        """стереть 1 символ из последовательности"""
        self.seq = self.seq[:-1]
        self.result = None
        self.refreshKeyboard()

    def OnList(self) -> None:
        return

    def OnOk(self) -> None:
        # self.parent.dialog_result["start"] = (self.ini_bladdr, self.ini_list)
        self.parent.dialog_result["history"] = self.seq
        self.parent.dialog_result["result"] = self.result
        self.accept()
        return

    def refreshKeyboard(self):
        """Перерисовать доступность кнопок"""
        if self.result is not None:
            # Если уже есть результат
            (_, _, got_text) = self.result
            allowed_key_codes = []
            # разрешить ОК на клавиатуре
            is_enable_ok = True
        else:
            curr_dict = self.get_curr_ch_dict()
            # 'a': (1025, b'a', 1, 3145729)
            allowed_key_codes = [ord(x) for x in list(curr_dict)]
            got_text = "".join(x.upper() for x in self.seq)      # self.KBD[k][0]
            is_enable_ok = False

        self.pbOK.setEnabled(is_enable_ok)           # если уже выбрана страна
        self.pbDelete.setEnabled(len(self.seq) > 0)  # если есть что стирать
        self.leStrValue.setText(got_text.upper())
        for k, v in self.KBD.items():
            v[1].setEnabled(k in allowed_key_codes)

        return

    def get_curr_ch_dict(self):
        """Возвращает текущий setidxs """
        # генерируем, начиная с первоначального
        result = self.vdo.get_ch_idxs(self.ini_bladdr.offset + self.ini_list.ptr,
                                      self.ini_list.cnt)

        for ch in self.seq:     # ch or int_idx in brifs
            # 'a': (1025, b'a', 1, 3145729)
            (int_bladr, _, is_out, int_list) = result[ch]
            offset_bl = (int_bladr >> 8) * self.vdo.segsize
            offset_near = ((int_list & 0xFFFF0000) >> 16)
            cnt = int_list & 0xFFFF
            if not is_out:
                # is_out=0 need next ch from index block
                result = self.vdo.get_ch_idxs(offset_bl + offset_near, cnt)
            else:
                # farlist to address file (0x0a, 0x0c, 0x0e, 0x10) - get list names
                # self._chouse_addr_item(int_bladr, offset_bl, int_list)
                result = {}
                return result
            
        return result
    
        for ch in self.seq:     # ch or int_idx in brifs
            if isinstance(ch, str):
                #
                pass

            key, first_value = next(iter(result.items()))
            if isinstance(first_value, tuple):
                # 'a': (1025, b'a', 1, 3145729)
                (int_bladr, _, is_out, int_list) = result[ch]
                offset_bl = (int_bladr >> 8) * self.vdo.segsize
                offset_near = ((int_list & 0xFFFF0000) >> 16)
                cnt = int_list & 0xFFFF
                if is_out:
                    # farlist to address file (0x0a, 0x0c, 0x0e, 0x10) - get list names
                    block_addr = self.vdo.get_block(offset_bl)
                    li = LIST(struct_UINT.pack(int_list))
                    result = {x.name : x for x in block_addr.get_brifs(li)}
                else:
                    # is_out=0 need next ch from index block
                    result = self.vdo.get_ch_idxs(offset_bl + offset_near, cnt)
            else:
                # got refult = 00 france: [French]
                result = {key : first_value}
                # result = self.vdo.get_ch_idxs(offset_bl + offset_near, cnt)
        return result

    # def _chouse_addr_item(self, int_bladr, offset_bl, int_list):
    #     """выбор из списка конкретной страны/города/улицы"""
    #     block_addr = self.vdo.get_block(offset_bl)
    #     li = LIST(struct_UINT.pack(int_list))
    #     result = {x.name : x for x in block_addr.get_brifs(li)}
        
    #

    def ChPressed(self, call_from_code_ord_ch=None):
        if call_from_code_ord_ch is None:
            # Нажата кнопка
            k = self.sender().property('ret_ch')
        else:
            #вызов из программы, кнопка не нажата
            k = call_from_code_ord_ch

        # текущий словарь.
        curr_dict = self.get_curr_ch_dict()
        # _, first_value = next(iter(curr_dict.items()))
        ch = chr(k)
        if ch not in curr_dict:     # pragma: no cover
            # imposible, but...
            return
        value = curr_dict[ch]
        if isinstance(value, tuple):
            # 'a': (1025, b'a', 1, 3145729)
            #
            (int_bladr, _, is_out, int_list) = value
            offset_bl = (int_bladr >> 8) * self.vdo.segsize
            # offset_near = ((int_list & 0xFFFF0000) >> 16)
            # cnt = int_list & 0xFFFF
            if is_out:
                # farlist to address file (0x0a, 0x0c, 0x0e, 0x10) - get list names
                block_addr = self.vdo.get_block(offset_bl)
                li = LIST(struct_UINT.pack(int_list))
                brifs = [x for x in block_addr.get_brifs(li)]        # generator -> list
                # values = [": ".join([x.name, x.location]) for x in brifs]
                values = [
                    ": ".join(part.upper() for part in [x.name, x.location] if part)
                    for x in brifs
                ]
                # if need to choice, values > 1
                if len(values) > 1:
                    idx = SelectDialog.choose(values)
                else:
                    # only one value to choice# only one value to choice
                    idx = 0
                if idx is not None:
                    # print("Выбрано:", values[idx])
                    self.seq.append(ch)       # добавляем ch
                    # chousen_lower: BRIF_ADDR = brifs[idx]      # выбранный элемент, а не всегда первый
                    moreinfo = block_addr.get_moreinfo(brifs[idx].ptr_info)
                    self.result = (moreinfo.ch_idx_cityes.bladdr,
                                   moreinfo.ch_idx_cityes.list,
                                   values[idx])
                    self.refreshKeyboard()
                    return
                else:
                    # Без выбора? ch не добавляем, refreshKeyboard() можно не вызывать
                    # print("Без выбора")
                    # self.refreshKeyboard()
                    pass
            else:
                # is_out=0 next ch from index block
                self.seq.append(chr(k))
                self.refreshKeyboard()
                return

        return

    # --- on -------------------------------

    def _drawChButtons(self):
        """create ch buttons"""
        #
        def draw_button(qpb: QPushButton, ret: int, ch: int, x: int, y: int):
            ''' setup kbd button
            :qbp: QtWidgets.QPushButton
            :ret: int - keycode for return func
            :ch:  char - sigh on key, diff from ret, A-ord(a)
            '''
            #
            qpb.setStyleSheet("""
                QPushButton:enabled {
                    font-weight: bold;
                    font-size: 16px;
                    background-color: yellow;
                }
                QPushButton:disabled {
                    font-weight: normal;
                    font-size: 12px;
                }
            """)
            # space text, big width
            if ch == ' ':
                qpb.setText('SPACE')
                qpb.setGeometry(QtCore.QRect(x, y, BT_SPACE_WIDTH, BT_HEIGHT))
            else:
                qpb.setText(ch)
                qpb.setGeometry(QtCore.QRect(x, y, BT_WIDTH, BT_HEIGHT))
            qpb.setEnabled(False)
            qpb.setProperty('ret_ch', ret)
            qpb.pressed.connect(self.ChPressed)
            #qpb.pressed.connect(clck)
            pass

        #
        def make_lower_key_row(ch: int, dx: int):
            """make lower row: [. , space - ']"""
            key = self._kbd_key(ord(ch))
            draw_button(key, ord(ch), ch, BCH_FROMLEFT + dx * BCH_X_STEP, BCH_FROMTOP + 3 * BCH_Y_STEP)

        # setting Nums for items
        enKbd = list(self.KBD.items())
        # make A..Z0..9 keys
        index = 0
        for j in range(0, 3):        # rows
            for i in range(0, 12):   # columns
                ch = list(enKbd[index][1])[0]   # 'E'
                key = list(enKbd[index][1])[1]  # PyQt5.QtWidgets.QPushButton object
                draw_button(key, enKbd[index][0], ch, BCH_FROMLEFT + i * BCH_X_STEP, BCH_FROMTOP + j * BCH_Y_STEP)
                #key.setGeometry(QtCore.QRect(x, y, width, height))
                index += 1
        for ch, dx in [(".", 2), (",", 3), (" ", 4), ("_", 8), ("\'", 9)]:
            make_lower_key_row(ch, dx)
        return

    def _kbd_key(self, key) -> QPushButton:
        '''Return object QButton ptr by key in KBD_CH'''
        try:
            qb = list(self.KBD[key])[1]   # KBD[key] = ['Z', <PyQt5.QtWidgets.QPushButton object at 0x00000259D7FE4E50>]
        except IndexError:
            raise IndexError("kbd_key exception IndexError  ch=", key)
        except KeyError:
            raise KeyError("kbd_key exception KeyError ch=", key)
        return qb
    
