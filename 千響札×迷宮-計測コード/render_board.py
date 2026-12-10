#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""チャット対戦 (chat_game.py) の盤面を PNG 画像に描く。

chat_game_state.json の現在の対局状態を読み、盤面だけを描く
(得点・手番などの文字情報は画像に入れない)。
様式は figwork の生成スクリプト群 (make_center.py / make_ronten7.py)
に合わせる: 濃緑の地、丸みのマス目、クリーム色の太い壁、
呼吸点は金の丸印 (消滅したものは灰色の丸印に ×)、
駒は色分けした円盤に駒名 (緑=あなた / 赤=CPU)。
合成した駒は、円盤の中に属性の1文字表記を小ラベルとして添える。

使い方: python3 render_board.py
出力:   ~/workspace/maze-sim/chat_board.png (毎回上書き)
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from chat_game import load_data, state_from_json, USER, CPU
from maze_engine5 import NICK, NICK1, piece_attrs
from maze_engine2 import VENT_CELLS, VENT_SET, _edge_bit

from PIL import Image, ImageDraw, ImageFont

FONT = '/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc'
BG    = (24, 32, 28)
CELL  = (38, 50, 44)
BORD  = (70, 88, 80)
GOLD  = (250, 200, 80)
GREEN = (46, 140, 90)
RED   = (178, 84, 62)
OFFW  = (240, 240, 235)
GREEN_OUT = (140, 235, 180)
RED_OUT   = (240, 150, 130)
CREAM     = (216, 208, 192)
DIM       = (110, 116, 110)   # 消滅した呼吸点の印
COORD     = (170, 180, 172)   # 座標の数字

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                   'chat_board.png')

P = 120          # マスのピッチ
CS = 112         # マスの大きさ
OX = 64          # 盤の左端 (座標数字の分だけ余白を取る)
OY = 64          # 盤の上端
W = OX + P * 7 + 16
H = OY + P * 7 + 16


def F(size):
    return ImageFont.truetype(FONT, size)


def cx(c):  # 列 0..6 の中心 x
    return OX + P * c + CS // 2


def cy(r):  # 行 0..6 の中心 y
    return OY + P * r + CS // 2


def cell0(c, r):
    return OX + P * c, OY + P * r


def draw_board(st):
    pieces, walls, vents, _t0, _t1, _turn = st
    img = Image.new('RGB', (W, H), BG)
    d = ImageDraw.Draw(img)

    # 座標 (上端に列番号、左端に行番号)
    for c in range(7):
        d.text((cx(c), OY - 30), str(c + 1), font=F(28), fill=COORD,
               anchor='mm')
    for r in range(7):
        d.text((OX - 30, cy(r)), str(r + 1), font=F(28), fill=COORD,
               anchor='mm')

    # マス目
    for r in range(7):
        for c in range(7):
            x0, y0 = cell0(c, r)
            d.rounded_rectangle([x0, y0, x0 + CS, y0 + CS], radius=10,
                                fill=CELL, outline=BORD, width=2)

    # 呼吸点 (生存=金の丸印 / 消滅=灰色の丸印に ×)
    for v in VENT_CELLS:
        r, c = divmod(v, 7)
        x, y = cx(c), cy(r)
        if (vents >> v) & 1:
            d.ellipse([x - 25, y - 25, x + 25, y + 25], outline=GOLD,
                      width=4)
        else:
            d.ellipse([x - 25, y - 25, x + 25, y + 25], outline=DIM,
                      width=3)
            d.line([x - 15, y - 15, x + 15, y + 15], fill=DIM, width=4)
            d.line([x - 15, y + 15, x + 15, y - 15], fill=DIM, width=4)

    # 壁 (太い線)
    for r in range(7):
        for c in range(7):
            a = r * 7 + c
            if c < 6 and walls & _edge_bit(a, a + 1):
                bx = OX + P * (c + 1) - (P - CS) // 2
                y0 = OY + P * r
                d.rectangle([bx - 7, y0 + 2, bx + 7, y0 + CS - 2],
                            fill=CREAM)
            if r < 6 and walls & _edge_bit(a, a + 7):
                by = OY + P * (r + 1) - (P - CS) // 2
                x0 = OX + P * c
                d.rectangle([x0 + 2, by - 7, x0 + CS - 2, by + 7],
                            fill=CREAM)

    # 駒 (円盤に駒名。合成した駒は属性の小ラベルつき)
    for cell, p in pieces.items():
        r, c = divmod(cell, 7)
        x, y = cx(c), cy(r)
        if p[0] == USER:
            fill, out_c = GREEN, GREEN_OUT
        else:
            fill, out_c = RED, RED_OUT
        d.ellipse([x - 42, y - 42, x + 42, y + 42], fill=fill)
        d.ellipse([x - 44, y - 44, x + 44, y + 44], outline=out_c, width=3)
        attrs = piece_attrs(p)
        if len(attrs) > 1:
            # 合成済み: 駒名を少し上へ、小ラベル (属性の1文字) を下へ
            d.text((x, y - 13), NICK[p[1]], font=F(34), fill=OFFW,
                   anchor='mm')
            label = ''.join(NICK1[i] for i in attrs)
            d.text((x, y + 22), label, font=F(21), fill=GOLD, anchor='mm')
        else:
            d.text((x, y), NICK[p[1]], font=F(40), fill=OFFW, anchor='mm')

    return img


def main():
    data = load_data()
    if data is None:
        print('対局がありません。chat_game.py new で開始してください。')
        return 1
    st = state_from_json(data['state'])
    img = draw_board(st)
    img.save(OUT)
    print('saved', OUT, img.size)
    return 0


if __name__ == '__main__':
    sys.exit(main())
