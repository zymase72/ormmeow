# -*- coding: utf-8 -*-
"""桌面寵物：讓 doll.png 裡的娃娃在桌面上走動、眨眼、睡覺。
左鍵點一下：跳一下；按住拖曳：抓起來移動；右鍵：選單。"""
import collections
import ctypes
import json
import math
import os
import random
import re
import sys
import time
import tkinter as tk
from tkinter import font as tkfont

from PIL import Image, ImageDraw, ImageFont, ImageOps, ImageTk

APP_VERSION = "2.0"
HERE = os.path.dirname(os.path.abspath(__file__))
FROZEN = getattr(sys, "frozen", False)          # 打包成 OrmMeow.exe 執行時為 True
FIRST_RUN = False                               # load_cfg() 會設定：電腦上完全沒有紀錄時為 True
RES = getattr(sys, "_MEIPASS", HERE)            # 圖檔（doll.png、frames）：打包後在 exe 裡面
# 兩隻共用這支程式（2026-12-24）：平常是Orm喵；加 --ling 就是鄺玲玲版（不一樣的台詞、衣服、動作都在 pet_ling.py），紀錄各存各的
LING = "--ling" in sys.argv
APP_ID = "LingBear" if LING else "OrmMeow"
sys.dont_write_bytecode = True
DOLL = os.path.join(RES, "doll.png")
# 紀錄存在使用者的 AppData 裡，跟程式分開：換新版 exe 時名字、等級、待辦都還在（2026-11-22 打包 v1.0）
IS_WIN = sys.platform == "win32"
IS_MAC = sys.platform == "darwin"                # Mac 版（2026-12-02 使用者要求：Mac 也能用）
if IS_MAC:
    DATA_DIR = os.path.join(os.path.expanduser("~"), "Library", "Application Support", APP_ID)
else:
    DATA_DIR = os.path.join(os.environ.get("APPDATA") or HERE, APP_ID)
CFG = os.path.join(DATA_DIR, "設定.json")
OLD_CFG = "" if LING else os.path.join(HERE, "設定.json")       # 舊版放在程式旁邊，第一次執行時搬過去
KEY = "#ff00fe"                 # 這個顏色會變成透明
KEY_RGB = (255, 0, 254)
KEY_FILL = KEY_RGB + (255,)     # 圖片的透明處先塗成 KEY 色（Windows 靠 -transparentcolor 挖掉）
if IS_MAC:                      # Mac 沒有 -transparentcolor：視窗設成透明、底色用 systemTransparent、圖片直接帶透明度
    KEY = "systemTransparent"
    KEY_FILL = (0, 0, 0, 0)
UI_FONT = "PingFang TC" if IS_MAC else "Microsoft JhengHei UI"
MONO_FONT = "Menlo" if IS_MAC else "Consolas"
TICK = 40                       # 毫秒

# 娃娃圖（96×96）上的位置
CROP = (3, 4, 93, 91)     # 左右各多留 12 格透明邊（打網球時手伸出去、球拍才不會被切掉）
PAD = 12                  # 跟舊的範圍 (15, 4, 81, 91) 比，左右多出來的格數
THUMB = (16, 5, 80, 91)          # 衣櫃小圖
FACE_BOX = (20, 14, 77, 62)      # 選單上的臉
HEAD_GAP = 0                     # 泡泡、番茄鐘牌子往下靠幾格（圖上面留白比較多的時候）
FRAME_DIR, WEAR_DIR = os.path.join(RES, "frames"), os.path.join(RES, "wear")
THUMB_PIC = os.path.join(FRAME_DIR, "發呆1.png")
BAKE = None                      # 鄺玲玲版才有：做點心（代替讀書）
READ_FRAMES = ("讀書1", "讀書2", "讀書3")
EYES = ((34, 42), (52, 60))     # 左、右眼的欄範圍
EYE_ROWS = (48, 53)
LEGS = ((37, 46), (49, 58))     # 左、右腳的欄範圍
SKIN = (254, 236, 222, 255)
LINE = (78, 55, 42, 255)

SIZES = (("小", 1), ("中", 2), ("大", 3))      # 2026-11-24 有人反映太大：整組縮一號（原本的小→中、中→大），舊的大／特大會自動變成大
REMINDS = (("關閉", 0), ("每 30 分鐘", 30), ("每 60 分鐘", 60))
BG_RGB = (255, 255, 255)
# 選單配色：底色、外框、文字、滑過、粉紅、淡底、分隔線
MENU_COLORS = ('#ffffff', '#5d453a', '#5d453a', '#fde3dc', '#ee8f86', '#f3e6d8', '#ecdccd')
COPYRIGHT_TEXT = "©zymase.zy"
COPYRIGHT_URL = "https://www.threads.com/@zymase.zy"
# 選單的小圖示：自己畫的 11×11 像素圖（跟娃娃同一種畫風）
ICON_COLORS = {"D": (93, 69, 58), "P": (238, 143, 134), "W": (255, 255, 255), "Y": (248, 205, 96),
               "B": (140, 203, 235), "O": (242, 166, 94), "C": (250, 226, 196), "M": (190, 168, 154),
               "S": (150, 130, 118)}
ICONS = {
    "bell": ["...........", ".....D.....", "...DDDDD...", "..DYYYYYD..", "..DYYYYYD..", "..DYYYYYD..",
             ".DYYYYYYYD.", "DDDDDDDDDDD", "....DYD....", ".....D.....", "..........."],
    "eye": ["...........", "...DDDDD...", "..DWWWWWD..", ".DWWDDDWWD.", "DWWDDBDDWWD", ".DWWDDDWWD.",
            "..DWWWWWD..", "...DDDDD...", "...........", "...........", "..........."],
    "stretch": ["D.........D", "DD..PPP..DD", ".DD.PPP.DD.", "..DDDPDDD..", "....DDD....", "....DDD....",
                "....D.D....", "...DD.DD...", "...........", "...........", "..........."],
    # 系統設定：三條調整滑桿（粉紅、藍、黃三個小方塊；使用者 2026-11-23 選的，跟小雷一樣）
    "gear": ["..PPP......", "SSPPPSSSSSS", "..PPP......", "...........", "......BBB..", "SSSSSSBBBSS",
             "......BBB..", "...........", "...YYY.....", "SSSYYYSSSSS", "...YYY....."],
    # 單色低調的小鉛筆（只用在「可以修改」的提示，顏色淡淡的不搶眼）
    "edit": ["......MM...", ".....MMMM..", "....MM.MMM.", "...MM.MMMM.", "..MM.MMMM..", ".MM.MMMM...",
             ".MM.MMM....", "MMMMMM.....", "MM.M.......", "MMM........", "..........."],
    "heart": ["..DD...DD..", ".DPPD.DPPD.", "DPWPPDPPPPD", "DPWPPPPPPPD", "DPPPPPPPPPD", ".DPPPPPPPD.",
              "..DPPPPPD..", "...DPPPD...", "....DPD....", ".....D.....", "..........."],
    "pencil": [".......DD..", "......DPPD.", ".....DYDPPD", "....DYYYDPD", "...DYYYYDD.", "..DYYYYD...",
               ".DCYYYD....", ".DCCYD.....", "DDCCD......", "DDDD.......", "..........."],
    "talk": [".DDDDDDDDD.", "DWWWWWWWWWD", "DWWPPWPPWWD", "DWWPPPPPWWD", "DWWWPPPWWWD", "DWWWWPWWWWD",
             "DWWWWWWWWWD", ".DDDDDDDDD.", "..DDD......", "..DD.......", "..D........"],
    "note": [".DDDDDDDDD.", ".DWWWWWWWD.", ".DWBBBBBWD.", ".DWWWWWWWD.", ".DWBBBBBWD.", ".DWWWWWWWD.",
             ".DWBBWPWPD.", ".DWWWWPPPD.", ".DWWWWWPWD.", ".DDDDDDDDD.", "..........."],
    "moon": ["....DDDD...", "..DDYYYD...", ".DYYYDD....", ".DYYD......", "DYYYD......", "DYYYD......",
             "DYYYYD...D.", ".DYYYYDDDYD", ".DYYYYYYYD.", "..DDYYYDD..", "....DDD...."],
    "paw": ["...........", "...DD.DD...", "...DD.DD...", "DD.......DD", "DD..DDD..DD", "...DPPPD...",
            "..DPPPPPD..", "..DPPPPPD..", "..DPPPPPD..", "...DD.DD...", "..........."],
    "star": [".....D.....", "....DYD....", "....DYD....", "DDDDYYYDDDD", "DYYWYYYYYYD", ".DYYYYYYYD.",
             "..DYYYYYD..", "..DYYYYYD..", ".DYYYDYYYD.", ".DYDD.DDYD.", ".DD.....DD."],
    "drop": [".....D.....", "....DBD....", "....DBD....", "...DBBBD...", "..DBBBBBD..", ".DBWBBBBBD.",
             ".DBWBBBBBD.", ".DBBBBBBBD.", ".DBBBBBBBD.", "..DBBBBBD..", "...DDDDD..."],
    "sun": [".....O.....", ".O...O...O.", "..O.....O..", "....DDD....", "...DYYYD...", "OO.DYYYD.OO",
            "...DYYYD...", "....DDD....", "..O.....O..", ".O...O...O.", ".....O....."],
    "bye": ["...........", ".PP.....PP.", ".PPP...PPP.", "..PPP.PPP..", "...PPPPP...", "....PPP....",
            "...PPPPP...", "..PPP.PPP..", ".PPP...PPP.", ".PP.....PP.", "..........."],
}


def icon_image(name, zoom):
    rows = ICONS[name]
    im = Image.new("RGBA", (len(rows[0]), len(rows)), (0, 0, 0, 0))
    for y, row in enumerate(rows):
        for x, ch in enumerate(row):
            if ch != ".":
                im.putpixel((x, y), ICON_COLORS[ch] + (255,))
    return im.resize((im.width * zoom, im.height * zoom), Image.NEAREST)
DEFAULT_NAME, DEFAULT_NAME_EN = "Orm喵", "Orm Meow"   # 沒取名字時的名字；英文版顯示 Orm Meow
# 走路（2026-12-20 使用者：走路不自然）：圖每換一格，踩地的腳往後移 4 格，所以身體每前進 4 格才換一張圖，腳才不會在原地滑
WALK_STEP, WALK_STRIDE = 1.3, 4
# 走路速度（2026-12-26 有人想自己調）：身體和換圖的速度一起乘，腳才不會滑；來玩的客人也一樣，才跟得上
SPEEDS = (("原速", "normal"), ("快", "fast"), ("暴走", "rush"))      # 使用者選的三種，暴走是六倍速
SPEED_RATE = {"normal": 1.0, "fast": 1.8, "rush": 6.0}
INTRO_MAX = 10          # 自己寫的話最多幾句（點娃娃、按「說說話」時會隨機挑一句說）
DEFAULT_INTRO = ["我叫{名字}！", "{名字}會一直陪著你", "今天也辛苦了", "要記得喝水喔", "摸摸頭",
                 # 跟網頁上點Orm喵說的話一樣（2026-11-22 使用者要求加入；中英文版都照原樣說）
                 "I love Lingling", "LOPFK", "sawasdee ka jao kwam rak"]   # 給朋友的版本（2026-12-01 更正拼字：Jao Kwam Rak＝LingOrm 對粉絲的稱呼）
# 定時提醒：每一項可以自己開關、自己設定隔幾分鐘（選單「定時提醒」旁的鉛筆）
REMINDERS = {
    "water": {"label": "喝水", "text": "該喝水囉！", "mins": 30, "icon": "drop"},
    "eyes": {"label": "休息眼睛", "text": "眼睛休息一下，看看遠方", "mins": 20, "icon": "eye"},
    "stretch": {"label": "伸展", "text": "起來伸展一下吧", "mins": 60, "icon": "stretch"},
    "custom": {"label": "自訂", "text": "記得休息一下喔", "mins": 45, "icon": "bell"},
}

# ---- 照顧我（舊名「養成功能」、「照顧她」，選單可以關掉）----
# 三個數值都是 0~100，100 最滿。per_hour＝每小時掉多少；gain＝照顧一次補多少。
# 沒照顧不會有懲罰，只是低於 CARE_LOW 時偶爾會開口撒嬌。
ICONS.update({
    # 草莓小蛋糕（使用者 2026-12-24：不要吃飯糰，換小蛋糕）
    "cake": [".....G.....", "....DRD....", "...DRWRD...", ".DDDRRRDDD.", "DWWWWWWWWWD", "DWPWWPWWPWD",
             "DCCCCCCCCCD", "DPPPPPPPPPD", "DCCCCCCCCCD", "DCCCCCCCCCD", ".DDDDDDDDD."],
    "cup": ["...........", ".DDDDDDDDD.", ".DWWWWWWWD.", ".DBBBBBBBD.", ".DBWBBBBBD.", "..DBWBBBD..",
            "..DBBBBBD..", "..DBBBBBD..", "...DBBBD...", "...DDDDD...", "..........."],
    # 網球：黃綠色，上下兩條白色弧線（玩球＝打網球）
    "ball": ["...DDDDD...", "..DTTTTTD..", ".DhWTTTWTD.", "DThTWWWTTTD", "DTTTTTTTTTD", "DTTTTTTTTTD",
             "DTTTTTTTTtD", "DTTTWWWTTtD", ".DTWTTTWtD.", "..DTTTTtD..", "...DDDDD..."],
})
CARE = {
    "food": {"label": "餵食", "icon": "cake", "per_hour": 22, "gain": 45, "color": "#f2a65e",
             "ask": ("肚子餓了", "想吃東西", "咕嚕咕嚕肚子在叫"),
             "thanks": ("好好吃！", "吃飽了", "謝謝招待！"), "full": "已經吃很飽了"},
    "water": {"label": "喝水", "icon": "cup", "per_hour": 30, "gain": 50, "color": "#8ccbeb",
              "ask": ("口渴了", "想喝水", "有水可以喝嗎？"),
              "thanks": ("咕嚕咕嚕", "好解渴！", "你也要記得喝水喔"), "full": "現在不渴"},
    "play": {"label": "玩球", "icon": "ball", "per_hour": 26, "gain": 45, "color": "#ee8f86",
             "ask": ("陪我玩嘛", "好無聊喔", "可以跟我玩一下嗎？"),
             "thanks": ("好好玩！", "再一次再一次！", "最喜歡跟你玩了"), "full": "玩累了，休息一下"},
}
# 番茄鐘完成時說的話（使用者 2026-11-26 挑的；{n}＝今天第幾顆、{m}＝休息幾分鐘）
POMO_DONE_LINES = ("第 {n} 顆番茄完成！好厲害，休息 {m} 分鐘吧", "辛苦了！站起來動一動，休息 {m} 分鐘")
POMO_BACK_LINES = ("休息結束囉！準備好再來一顆了嗎？", "充好電了嗎？按右鍵開始下一顆", "休息結束了，一起繼續加油吧")
# ---- 番茄鐘：專心一段時間 → 短休息；每滿 POMO_LONG_EVERY 顆換成長休息（單位：分鐘）----
POMO_WORK, POMO_BREAK, POMO_LONG, POMO_LONG_EVERY = 25, 5, 15, 4
ICON_COLORS.update({"G": (126, 176, 105), "R": (226, 88, 72),
                    "T": (212, 228, 92), "t": (176, 196, 64), "h": (240, 248, 190)})   # 網球的黃綠色
ICONS["tomato"] = [".....GD....", "...GGGGG...", "..DDGGGDD..", ".DRRRGRRRD.", "DRRWRRRRRRD", "DRWRRRRRRRD",
                   "DRRRRRRRRRD", "DRRRRRRRRRD", ".DRRRRRRRD.", "..DRRRRRD..", "...DDDDD..."]
ICONS["rest"] = ["...........", "..DDDDDD...", ".DWWWWWWDD.", ".DWWWWWWD.D", ".DWWWWWWD.D", ".DWWWWWWDD.",
                 ".DWWWWWWD..", "..DWWWWD...", "DDDDDDDDDD.", ".DDDDDDDD..", "..........."]
ICONS["globe"] = ["...DDDDD...", "..DBBGBBD..", ".DWGGGBBBD.", "DBBGGBBBBBD", "DBBBGBBGGBD", "DBBBBBGGGBD",
                  "DBBBBBBGGBD", "DBGGBBBBBBD", ".DBGGBBBBD.", "..DBBBBBD..", "...DDDDD..."]   # 語言：藍綠色小地球
ICONS["help"] = ["...DDDDD...", "..DPPPPPD..", ".DPPWWWPPD.", "DPPWPPPWPPD", "DPPPPPPWPPD", "DPPPPPWPPPD",
                 "DPPPPWPPPPD", "DPPPPWPPPPD", ".DPPPPPPPD.", "..DPPWPPD..", "...DDDDD..."]   # 使用說明：粉紅圓圈裡的問號
ICONS["save"] = ["....DDD....", "....DBD....", "....DBD....", "..DDDBDDD..", "...DBBBD...", "....DBD....",
                 "D....D....D", "DD.......DD", "DPPPPPPPPPD", "DPPPPPPPPPD", "DDDDDDDDDDD"]   # 備份紀錄：箭頭往下存進盒子
ICONS["load"] = [".....D.....", "....DBD....", "...DBBBD...", "..DDDBDDD..", "....DBD....", "....DBD....",
                 "D...DDD...D", "DD.......DD", "DPPPPPPPPPD", "DPPPPPPPPPD", "DDDDDDDDDDD"]   # 讀取備份：箭頭往上拿出來
# 使用說明（2026-11-21）：親密度保留神祕感，不寫加幾點（使用者要求）
# 照新使用者上手的順序排（2026-11-21 使用者要求加取名字、搬動，整體重新順過）
HELP = [
    ("heart", "1. 我的名字", "我預設叫Orm喵。想幫我換名字：\n對我按右鍵，點選單最上面的名字 (或旁邊的鉛筆)，\n"
                            "輸入新名字、按「確定」就好。"),
    ("paw", "2. 跟我玩", "點我一下，我會跟你說話。\n按住我拖一拖，可以把我搬到畫面上別的地方。\n"
                         "其他功能都在右鍵選單裡。"),
    ("cake", "3. 照顧我", "我會慢慢肚子餓、口渴、想玩，太低的時候會跟你說。\n"
                          "在選單點「餵食」「喝水」「玩球」，我就會很開心。\n不想照顧的話，可以把「照顧我」關掉。"),
    ("tomato", "4. 我是你的工作夥伴", "開始專心：番茄鐘，專心一段時間後提醒你休息。\n"
                                  "定時提醒：提醒你喝水、休息眼睛、起來伸展。\n待辦事項：寫下要做的事，做完打勾。\n"
                                  "有鉛筆圖示的地方，按鉛筆就可以修改。"),
    ("crown", "5. 我們的親密度", "照顧我、陪我專心工作、完成待辦事項，\n我們就會越來越親密，等級慢慢升高。\n"
                               "隨著等級增加，會解鎖不同的驚喜！\n解鎖內容會陸續釋出，敬請期待。"),
    ("star", "6. 隨你喜好調整","「說說話」旁的鉛筆：改我說的話。\n「我的樣子」：點一下展開，\n讓我站著、坐下或睡覺，也能調面向、活動範圍、走路速度和大小。\n"
                              "「系統設定」：開機自動出現、切換語言。"),
    ("gear", "小提醒", "想讓我離開：系統設定 →「離開」。\n更新到新版本時，名字、等級和待辦都會保留。\n"
                      "換電腦或重灌前，在系統設定按「備份紀錄」，\n到新電腦再按「讀取備份」，我就會記得你喔。\n"
                      "忘記怎麼用，隨時回來看這張說明。"),
]
SHOW_HELP = False      # 使用說明先拿掉（使用者 2026-11-22）：選單不顯示、第一次也不自動打開；改回 True 就恢復
BUBBLES = (("原色", "cream"), ("粉紅", "pink"), ("天藍", "sky"))      # 對話泡泡的顏色（粉紅、天藍要解鎖）
BUB_RGB = {"cream": (255, 255, 255), "pink": (255, 255, 255), "sky": (255, 255, 255)}      # 框裡面都是白色，只有框線不一樣：原色是咖啡框（使用者 2026-12-31 試過淡藍灰，還是白色好看）
BUB_EDGE = {"cream": ICON_COLORS["D"], "pink": (240, 150, 160), "sky": (118, 186, 226)}      # 框線
BUB_TAIL_X = 22        # 對話泡泡的小尾巴離左邊多遠（不放正中間）
SIT_MOVE = 0.22        # 坐下、站起來中間蹲一下的秒數
ICONS.update({
    # 坐墊（坐下）
    "cushion": ["...........", "...........", "...DDDDD...", ".DDPPPPPDD.", "DPPWPPPPPPD", "DPWPPPPPPPD",
                "DPPPPPPPPPD", ".DDPPPPPDD.", "...DDDDD...", "...........", "..........."],
    # 勾選框（定時提醒視窗用）
    "box_off": ["DDDDDDDDDDD"] + ["DWWWWWWWWWD"] * 9 + ["DDDDDDDDDDD"],
    "box_on": ["DDDDDDDDDDD", "DPPPPPPPPPD", "DPPPPPPPWPD", "DPPPPPPWWPD", "DPWPPPWWPPD", "DPWWPWWPPPD",
               "DPPWWWPPPPD", "DPPPWWPPPPD", "DPPPPPPPPPD", "DPPPPPPPPPD", "DDDDDDDDDDD"],
})
# 餵食、喝水、玩球時播的動作：(frames 裡的圖名, 停幾秒)，照順序播一輪
# 2026-12-19 使用者要求更流暢可愛：用新版身體重畫，加中間格，每格長短不同（打包設定/動作/畫吃喝玩.py）
_CHEW = (("吃東西3", 0.16), ("吃東西4", 0.16)) * 3
_CHEW2 = (("吃東西7", 0.16), ("吃東西8", 0.16)) * 3
# 擊球 → 手往上送 → 收回 → 最高點開心 → 球掉下來，拍子先放低 → 再迎上去（打包設定/動作/畫打網球.py）
_BOUNCE = (("打網球1", 0.12), ("打網球4", 0.1), ("打網球2", 0.1), ("打網球5", 0.12),
           ("打網球3", 0.18), ("打網球6", 0.12), ("打網球7", 0.1), ("打網球8", 0.09))
CARE_ACTIONS = {
    # 吃小蛋糕：看一下 → 咬一口 → 嚼嚼嚼（頭一點一點）→ 再咬一口 → 嚼嚼嚼 → 好吃（愛心）
    # 2026-12-24 改成越吃越小：第二口拿的是咬過的，再來只剩一點，最後吃完兩手托著臉
    "food": (("吃東西1", 0.5), ("吃東西2", 0.3)) + _CHEW + (("吃東西6", 0.3),) + _CHEW2 + (("吃東西9", 0.35), ("吃東西5", 1.1)),
    # 喝水：看一下 → 喝 → 咕嚕咕嚕（頭往後仰一點）→ 哈～（亮晶晶）
    "water": (("喝水1", 0.45), ("喝水2", 0.35)) + (("喝水4", 0.2), ("喝水2", 0.2)) * 3 + (("喝水3", 0.8),),
    # 玩球：拿球拍顛網球（擊球 → 往上飛 → 最高點開心 → 掉下來），彈三次
    "play": _BOUNCE * 3 + (("打網球1", 0.3),),
}


def turn_back(now, t0):
    """轉過去給你看背面，左右搖搖尾巴（2026-12-24）"""
    c = now - t0
    if c < 0.8 or c % 2.4 > 1.7:
        return "背面站%d" % (1 + int(now / 0.9) % 2)
    return ("背面站1", "背面搖1", "背面搖2", "背面搖1")[int(c / 0.14) % 4]


def read_frame(now):
    """讀書：一直輕輕呼吸、尾巴慢慢擺，眼睛從左頁看到右頁再翻頁，偶爾抬眼看你一下（2026-12-24）"""
    c = now % 24
    if c < 0.6 or 12 <= c < 12.6:
        return "讀書2"
    if 18 <= c < 19.8:
        return "讀書3"
    low = int(now / 0.9) % 2
    return ("讀書6" if low else "讀書5") if c % 12 > 6.3 else ("讀書4" if low else "讀書1")


def guest_turn(now, t0):
    """來玩的玲玲轉過去，搖搖小尾巴（2026-12-30）"""
    c = now - t0
    if c < 0.8 or c % 2.2 > 1.5:
        return "背面站%d" % (1 + int(now / 0.9) % 2)
    return "背面搖%d" % (1 + int(c / 0.16) % 2)


BACK = turn_back                 # 轉身搖尾巴（鄺玲玲版用自己的）
GUEST_BACK = guest_turn          # 客人的（鄺玲玲版來玩的是Orm喵）
POKES, POKE_SECS, SULK_SECS = 5, 4.0, 5.0      # 幾秒內被點幾下會轉過去鬧脾氣、鬧多久
SULK_LINES = ("不要一直戳啦", "你戳太多下了", "哼，先不理你")       # 轉過去的時候說
SULK_DONE = ("好啦，沒有生氣", "不可以再戳囉")                        # 轉回來的時候說
CARE_LOW = 30            # 低於這個數值會開口
CARE_OFFLINE_FLOOR = 25  # 電腦關機期間最多只掉到這裡，不會一開機就餓扁
# ---- 親密度（2026-11-19）：照顧她、專心、完成待辦都會累積，升級會解鎖新的話 ----
# 100 級，不用稱號。Lv k → k+1 要 5 + 2k 點（前面很快，後面越來越慢；一天最多 40 點，滿級大約要一年）
# 2026-11-22 使用者要求：不公布等級上限（程式裡也不設上限），只說「隨著等級增加會解鎖不同的驚喜」，不講每幾級


def bond_need(lv):
    """升到 Lv lv 總共要幾點（Lv1＝0 點；Lv k → k+1 要 5 + 2k 點）"""
    n = max(0, lv - 1)
    return 5 * n + n * (n + 1)
ICONS["crown"] = ["...........", ".D...D...D.", "DYD.DYD.DYD", "DYYDYYYDYYD", "DYYYYPYYYYD", "DYYYPPPYYYD",
                  "DYYYYPYYYYD", "DDDDDDDDDDD", "DWYYYYYYYYD", "DDDDDDDDDDD", "..........."]   # 選單上等級旁的小皇冠
BOND_GAIN = {"visit": 2,    # 每天第一次見面
             "care": 3,     # 餵食／喝水／玩球（那一項低於 BOND_NEED 才算，一直按不會一直加）
             "pomo": 5,     # 完成一顆番茄
             "todo": 3}     # 完成一件待辦（同一件只算一次）
BOND_NEED = 60
BOND_DAY_CAP = 40           # 一天最多加這麼多，慢慢養
BOND_LINES = {              # 到這個等級後偶爾會說這些話（悄悄加進去，不宣布；這些是跟主人說的，可以寫「朋友」；兩隻之間的對話不行，使用者 2026-12-31）
    5: ["你今天也來了耶", "我記得你喔", "跟你在一起好安心"],
    10: ["我們是好朋友了吧？", "你專心的樣子好帥", "有你在桌面就不無聊"],
    15: ["今天有想你一下下", "你累了我會知道喔", "等你忙完再陪我玩"],
    20: ["走到哪都想跟著你", "我會乖乖等你", "你笑了，我也會開心"],
    25: ["你是我最好的朋友", "我們一起加油吧", "謝謝你每天照顧我"],
    30: ["你在想什麼我大概知道", "不用說我也懂", "辛苦的時候靠一下我"],
    35: ["這裡就是我的家", "你是我的家人", "今天也一起過吧"],
    40: ["你是我最重要的寶物", "能遇到你真好", "我會一直記得今天"],
    45: ["我們會一直在一起", "最喜歡你了", "以後也請多多指教"],
}


# ---- 鄺玲玲（2026-12-20）：圖在 ling 資料夾（打包設定/鄺玲玲/產生.py 從遊戲的圖做的） ----
VISIT_EVERY = (1.5 * 3600, 4 * 3600)     # 自己來玩：隔 1.5～4 小時
REPLY_AFTER = (3 * 3600, 60 * 3600)      # 回信：寄出後 3 小時～2 天半
GUEST_GAP, GUEST_STEP = 52, 1.9          # 站在旁邊隔幾格、每一下走幾格
GUEST_HEAD = 11                          # 客人頭頂在圖上第幾列（小牌子放這裡）
PAIR_LAG, PAIR_STRIDE = 0.12, 5           # 叫來的她跟著做動作（2026-12-31 使用者）：晚 0.12 秒；一起走路時兩隻都用一步 5 格，腳步才會一樣
GUEST_STRIDE = 6                         # 玲玲走路的圖每換一格，腳往後移 6 格（身體要前進一樣多，腳才不會滑）
LING_NAMES = ("胖胖", "Jeje", "Ling", "Bebe", "Teerak")     # Orm喵怎麼叫她（使用者 2026-12-31 指定，本名不要）：台詞裡的 {玲} 會換成其中一個
GUEST_TOKEN = "{玲}"
HOST_TOKEN, HOST_NAMES = "{Orm}", ("Orm", "小Orm", "Bebe", "Teerak", "Mia")     # 來玩的她怎麼叫Orm喵（使用者 2026-12-31：對話裡的「你」都換成對方的稱呼）
GUEST_TEXT = {"name": "Ling小熊", "short": "Ling小熊", "on": "好，{玲}等一下就來", "off": "好，就我陪你", "come": "{玲}，快來找我",
              "call": "找%s來", "bye": "跟%s說再見", "wait": "信寫好了，等{玲}來拿", "news": "{玲}的信來了，按右鍵可以看",
              "mine": "寫給%s的信", "reply": "%s的回信"}
LING_TALK = {                            # 玲玲先說，Orm喵再回（內容都是編的）
    "hello": [("我來找{Orm}了", "{玲}來了"), ("剛好經過，來看看{Orm}", "我一直在等{玲}"),
              ("有沒有乖乖的？", "有，我很乖"), ("今天過得好嗎？", "看到{玲}就很好")],
    "tired": [("怎麼趴在地上？", "等{玲}等到沒力氣了"), ("是不是餓了？", "有一點，看到{玲}就好多了"),   # Orm喵餓了、渴了趴著的時候
              ("要不要喝點水？", "{玲}陪我一下就好")],
    "call": [("{Orm}叫我嗎？", "對，我想{玲}了"), ("我來了", "{玲}好快喔"), ("怎麼了？", "沒事，就是想看{玲}")],
    "chat": [("{Orm}今天很可愛", "我每天都很可愛"), ("要不要抱一下？", "要"), ("有好好吃飯嗎？", "{玲}陪我，我就吃"),
             ("這裡好舒服", "那{玲}多待一下"), ("尾巴在搖喔", "才沒有"), ("在忙什麼？", "在忙著想{玲}"),
             ("等一下想去哪裡？", "跟{玲}去哪裡都好"), ("看我一下", "我一直在看{玲}")],
    "bye": [("我先走了，下次再來", "{玲}路上小心"), ("要乖乖的", "{玲}也要乖乖的"), ("下次見", "要快點來找我")],
    "pickup": [("是寫給我的嗎？", "對，{玲}回家再看"), ("我會好好看的", "不可以笑我"), ("又有信可以看了", "這封寫很久喔")],
    "deliver": [("我寫了回信給{Orm}", "真的嗎？我要看"), ("信寫好了", "我等{玲}的信好久了")],
}
# 情書（2026-12-24 使用者看過第二版；要改字先改 打包設定/情書草稿.py）：「幫我想一句」的內容，和玲玲收到那一封會回的話；自己寫的信從 LING_LETTERS 挑
LETTERS = [
    ("今天好累\n到家就想睡了\n你呢",
     "我也累\n吃完兩碗麵就好了\n你多睡一點"),
    ("今天幫你買了咖啡\n淺焙的對吧\n放你桌上了",
     "有喝到，謝謝\n你那天怎麼那麼早起來"),
    ("你送的花我每天都有換水\n那天謝謝你來",
     "當然要去啊\n花還在嗎"),
    ("對不起昨天又睡著了\n你講到哪裡我忘了",
     "沒關係，我也忘了\n你那天看起來很累\n有空多睡一點"),
    ("我還在想那天那隻狗\n牠毛好多\n好想再抱一次",
     "我也想\n牠真的滿重的\n下次再去那家看看"),
    ("下次跑步叫我\n我會起來\n你不要跑太快",
     "好，我跑慢一點\n跑不動就用走的\n跑完去吃早餐"),
    ("下次去海邊不要工作\n我想躺著",
     "好啊\n我想吃烤蝦"),
    ("手機滿了，在刪照片\n刪了半天都沒刪掉幾張\n好多都是你",
     "我閉眼睛的可以刪\n其他的傳給我"),
    ("我設了三個鬧鐘\n還是睡過頭\n以後你叫我好不好",
     "好啊\n我早上都會去運動\n運動完打給你"),
    ("今天都沒有看到你\n有點不習慣\n想你了",
     "我也想你\n我再過去找你"),
]
LING_LETTERS = [
    "信我看完了\n謝謝你寫給我",
    "你的信我收好了\n跟之前的放在一起",
    "今天工作到很晚\n回來看到你的信\n很開心",
    "你今天有睡飽嗎\n有空就多睡一點",
    "我現在在吃宵夜\n一邊吃一邊看你的信",
    "我不太會寫這種\n可是我有想你\n真的",
    "你上次送我的筆我還在用\n很好寫",
    "剛運動完，手有點抖\n字不好看，你將就一下",
    "明天要不要一起吃飯\n你想一下要吃什麼\n沒想到的話我來選",
    "有很多話想跟你說\n見面再說好了\n你先睡",
]
LETTER_REPLY = dict(LETTERS)


def clean_letters(v):
    """情書的紀錄：型態不對的丟掉"""
    ok = lambda n: isinstance(n, NUM) and not isinstance(n, bool) and 0 <= n < 4e9
    return [{"who": x["who"], "text": x["text"][:300], "t": x["t"], "new": x.get("new") is True and x["who"] == "ling"}
            for x in v if isinstance(x, dict) and x.get("who") in ("orm", "ling")
            and isinstance(x.get("text"), str) and ok(x.get("t"))][-200:]


BACKUP_TAG = "desktop-pet-orm"      # 備份檔裡的記號，讀取時確認是這個桌寵的備份

# ---- 衣櫃（2026-12-30 使用者改）：Lv3 打開衣櫃先給 3 套，之後每升一級 1 套；每 5 級解鎖比較特別的東西，看下面的 SPECIAL ----
# 衣服是 LingOrm 遊戲裡 Orm 真的穿過的搭配（遊戲 tools/orm_wear.py 畫的），照日期先後解鎖；預設的牛仔外套一直都能穿
# 每套一張 wear/o編號.png：8 欄，每格 96，順序是 WEAR_FRAMES（產生工具：打包設定/衣櫃/產生衣櫃.py）
OPEN_LV = 25                             # 這一版開放到幾級（2026-12-30 使用者：v2.0 先做到 25 級，之後的下一版再放）；再往上的東西都先藏起來
WEAR_START = 3
WEAR_COLS, WEAR_FILE = 8, "o%d.png"
# 每 5 級的特別解鎖：名稱 → 等級。不公布、不宣布
# read＝戴眼鏡讀書（專心時陪讀、平常偶爾讀） visit＝鄺玲玲偶爾自己來 call＝從選單叫她來 letter＝寫情書，她不定時回信
# photo＝拍照 rush＝走路速度多一個暴走 pink、sky＝對話泡泡的顏色（跟對方有關的那兩級，關掉對方也有東西拿）
SPECIAL = {"read": 5, "visit": 10, "pink": 10, "photo": 15, "call": 20, "sky": 20, "rush": 25, "letter": 30}
WEAR_FRAMES = (["發呆1", "發呆2", "發呆3", "眨眼1", "眨眼2", "開心1", "開心2", "被抓1", "被抓2"]
               + ["走路%d" % i for i in range(1, 9)] + ["走路%d眨眼%d" % (i, k) for i in range(1, 9) for k in (1, 2)]
               + "吃東西1 吃東西2 吃東西3 喝水1 喝水2 喝水3 坐下1 坐下2 坐下3 坐下眨眼1 坐下眨眼2 打網球1 打網球2 打網球3 "
                 "睡覺1 睡覺2 睡覺3 睡覺4 讀書1 讀書2 讀書3 趴睡1 趴睡2 跳1蓄力 跳2騰空 跳3落地 "
                 "吃東西4 吃東西5 喝水4 打網球4 打網球5 打網球6 打網球7 打網球8 "      # 這 8 張是 2026-12-19 加的
                 "跳4下落 吃東西6 吃東西7 吃東西8 吃東西9 讀書4 讀書5 讀書6 背面站1 背面站2 背面搖1 背面搖2 "
                 "背面走1 背面走2 背面走3 背面走4 背面走5 背面走6 背面走7 背面走8".split())      # 最後 20 張是 2026-12-24 加的
WEARS = [   # (編號, 名稱, 日期, 場合, 英文名稱, 英文場合)；照解鎖順序；3 級的 3 套是使用者挑的（2026-12-31：百褶裙↔經文外套、橘色毛衣↔北歐刷毛 對調）
    (43, "紅色經文外套", "2024-07-23", "社群貼文", "Red scripture jacket", "Social media post"),
    (18, "北歐刷毛", "2024-12-16", "遊澳門", "Nordic fleece", "Macau trip"),
    (32, "怪獸毛衣", "2024-06-13", "看劇Reaction", "Monster sweater", "Drama reaction"),
    (33, "橄欖紅背心", "2024-06-23", "曼谷首場FM Sound Check", "Olive & red vest", "First Bangkok FM sound check"),
    (30, "孔雀襯衫", "2024-07-08", "戲劇宣傳", "Peacock shirt", "Drama promotion"),
    (34, "寬版黑西裝", "2024-07-19", "戲劇宣傳", "Loose black suit", "Drama promotion"),
    (29, "灰短版背心", "2024-07-22", "戲劇宣傳", "Grey crop vest", "Drama promotion"),
    (51, "白襯衫百褶裙", "2023-09-08", "大學制服", "White shirt & pleated skirt", "University uniform"),
    (55, "墨綠寬版西裝", "2024-08-05", "戲劇宣傳", "Loose dark green suit", "Drama promotion"),
    (35, "墨綠西裝", "2024-08-15", "公開活動", "Dark green suit", "Public event"),
    (36, "森林外套", "2024-09-08", "曼谷FM Sound Check", "Forest jacket", "Bangkok FM sound check"),
    (10, "拼色針織", "2024-10-07", "馬尼拉 → 曼谷", "Colour-block knit", "Manila → Bangkok"),
    (11, "麂皮套裝", "2024-10-17", "曼谷 → 胡志明市", "Suede set", "Bangkok → Ho Chi Minh City"),
    (12, "白襯衫", "2024-10-31", "限時動態", "White shirt", "Story post"),
    (13, "棕背心", "2024-11-08", "台北FM Sound Check", "Brown vest", "Taipei FM sound check"),
    (37, "墨綠大學T", "2024-11-09", "台北 → 曼谷", "Dark green sweatshirt", "Taipei → Bangkok"),
    (14, "學士服", "2024-11-23", "畢業典禮", "Graduation gown", "Graduation ceremony"),
    (15, "藏青圍巾", "2024-12-06", "遊東京", "Navy scarf", "Tokyo trip"),
    (16, "圓點白帽T", "2024-12-09", "東京 → 曼谷", "White dotted hoodie", "Tokyo → Bangkok"),
    (17, "印花外套", "2024-12-13", "曼谷 → 澳門", "Printed jacket", "Bangkok → Macau"),
    (28, "橘色毛衣", "2024-06-07", "合作拍攝", "Orange sweater", "Photo shoot"),
    (19, "亮綠毛衣", "2024-12-22", "上海 → 曼谷", "Bright green sweater", "Shanghai → Bangkok"),
    (20, "橄欖牛仔", "2025-01-08", "品牌活動", "Olive denim", "Brand event"),
    (21, "米白襯衫", "2025-01-17", "活動後私服", "Cream shirt", "After an event"),
    (22, "深灰西裝", "2025-01-24", "曼谷 → 青島", "Charcoal suit", "Bangkok → Qingdao"),
    (2, "粉紅帽T", "2025-01-29", "農曆新年擊鼓表演彩排", "Pink hoodie", "Lunar New Year drum rehearsal"),
    (23, "塗鴉針織", "2025-02-17", "福州 → 曼谷", "Doodle knit", "Fuzhou → Bangkok"),
    (24, "黑皮西裝", "2025-03-22", "曼谷包場FM", "Black leather suit", "Bangkok private FM"),
    (38, "標籤紅T", "2025-03-29", "電視台運動會", "Red label tee", "TV station sports day"),
    (25, "米色開襟", "2025-05-23", "曼谷 → 首爾", "Beige cardigan", "Bangkok → Seoul"),
    (40, "小紅心黑T", "2025-05-24", "首爾FM Sound Check", "Black tee with little heart", "Seoul FM sound check"),
    (26, "米白POLO", "2025-05-25", "首爾 → 曼谷", "Cream polo", "Seoul → Bangkok"),
    (5, "寶藍T恤", "2025-06-14", "新加坡FM Sound Check", "Royal blue tee", "Singapore FM sound check"),
    (27, "黑背心", "2025-07-18", "新戲首播宣傳", "Black vest", "Drama premiere promotion"),
    (44, "紅愛心開襟", "2025-07-22", "曼谷 → 新加坡", "Red heart cardigan", "Bangkok → Singapore"),
    (4, "淺灰帽T", "2025-08-21", "長沙 → 曼谷", "Light grey hoodie", "Changsha → Bangkok"),
    (3, "紫襯衫領帶", "2025-09-05", "戲劇宣傳", "Purple shirt & tie", "Drama promotion"),
    (39, "棕色漸層", "2025-10-10", "戲劇宣傳", "Brown gradient", "Drama promotion"),
    (6, "小花西裝", "2025-10-17", "戲劇大結局宣傳", "Floral suit", "Drama finale promotion"),
    (7, "彩繪牛仔褲", "2025-10-18", "節目拍攝", "Painted jeans", "Show filming"),
    (41, "棕色針織", "2026-01-24", "香港FM Sound Check", "Brown knit", "Hong Kong FM sound check"),
    (45, "骨頭外套", "2026-02-20", "曼谷 → 新加坡", "Bone jacket", "Bangkok → Singapore"),
    (8, "漸層帽T", "2026-03-04", "巴黎 → 曼谷", "Gradient hoodie", "Paris → Bangkok"),
    (9, "灰格紋西裝", "2026-03-06", "曼谷時尚活動", "Grey check suit", "Bangkok fashion event"),
    (46, "蕾絲開襟衫", "2026-06-19", "新戲首映", "Lace cardigan", "Drama premiere"),
    (47, "奶油長T", "2026-07-18", "曼谷 → 普吉", "Cream long tee", "Bangkok → Phuket"),
    (42, "淺灰紫T", "2026-07-24", "咖啡廳", "Lilac grey tee", "Café"),
    (48, "酒紅繞頸背心", "2026-07-26", "節目Vlog拍攝", "Wine halter top", "Show vlog shoot"),
    (49, "咖啡格紋襯衫", "2026-09-04", "戲劇大結局宣傳", "Brown check shirt", "Drama finale promotion"),
    (31, "棕長圍巾", "2026-12-12", "曼谷 → 首爾", "Long brown scarf", "Bangkok → Seoul"),
    (50, "綠碎花背心", "2026-12-13", "首爾FM Sound Check", "Green floral vest", "Seoul FM sound check"),
    (54, "碩士服", "2026-12-15", "拍畢業照", "Master's gown", "Graduation photos"),
]
WEAR_DEFAULT = ("牛仔外套", "2025-01-12", "香港 → 曼谷", "Denim jacket", "Hong Kong → Bangkok")


PHOTO_BG = (((253, 231, 228), (246, 208, 200)), ((225, 240, 248), (196, 222, 234)), ((252, 240, 214), (240, 219, 180)),
            ((230, 241, 222), (202, 222, 188)))       # 照片的背景：天空、地面


def photo_font(size):
    """照片上的字：找得到中文字型就用；都沒有就用內建的"""
    for f in ("msjhbd.ttc", "/System/Library/Fonts/PingFang.ttc", "/System/Library/Fonts/Hiragino Sans GB.ttc",
              "/System/Library/Fonts/STHeiti Medium.ttc", "msyhbd.ttc", "/Library/Fonts/Arial Unicode.ttf"):
        try:
            return ImageFont.truetype(f, size)
        except Exception:
            pass
    return ImageFont.load_default(size)


def pictures_dir():
    """使用者的「圖片」資料夾（搬到別的地方、放在 OneDrive 也找得到）"""
    if IS_WIN:
        try:
            buf = ctypes.create_unicode_buffer(260)
            if ctypes.windll.shell32.SHGetFolderPathW(None, 39, None, 0, buf) == 0 and buf.value:
                return buf.value
        except Exception:
            pass
    return os.path.join(os.path.expanduser("~"), "Pictures")


def open_folder(d):
    try:
        if IS_WIN:
            os.startfile(d)
        else:
            import subprocess
            subprocess.Popen(["open", d])
    except Exception:
        pass


def open_link(url):
    import webbrowser                      # 要寫成 import，打包時才會一起包進去（__import__ 的寫法會漏掉，2026-12-31 送審前發現）
    webbrowser.open(url)


def wear_count(lv):
    """這個等級可以穿幾套（不含預設）：Lv3 → 3、Lv4 → 4…"""
    return 0 if lv < WEAR_START else min(len(WEARS), lv, OPEN_LV)


ICONS["bubble"] = [".DDDDDDDDD.", "DPPPPPBBBBD", "DPWPPPBBBBD", "DPPPPBBBBBD", "DPPPPBBBBBD", "DPPPBBBBBBD", "DPPPBBBBBBD", ".DDDDDDDDD.",
                   "..DDD......", "..DD.......", "..D........"]      # 泡泡顏色：一半粉紅、一半天藍
ICONS["camera"] = ["...DDD.....", "DDDDDDDDDDD", "DPPPPPPPPYD", "DPPPDDDPPPD", "DPPDBBBDPPD", "DPPDBWBDPPD", "DPPDBBBDPPD", "DPPPDDDPPPD", "DPPPPPPPPPD", "DDDDDDDDDDD", "..........."]      # 拍照
ICONS["shirt"] = ["...........", "..DDD.DDD..", ".DPPPDPPPD.", "DPPPPPPPPPD", "DPDPPPPPDPD", "DDDPPPPPDDD",
                  "..DPPPPPD..", "..DPPPPPD..", "..DPPPPPD..", "..DDDDDDD..", "..........."]   # 選單上的衣櫃


# ---- 中英文（2026-11-22 使用者要求）：程式裡寫中文，顯示時用 T() 換成目前的語言 ----
LANG = "zh"
EN = {
    # 大小、提醒、養成
    "小": "S", "中": "M", "大": "L", "特大": "XL",
    "喝水": "Water", "該喝水囉！": "Time to drink some water!",
    "休息眼睛": "Rest eyes", "眼睛休息一下，看看遠方": "Rest your eyes, look at something far away",
    "伸展": "Stretch", "起來伸展一下吧": "Get up and stretch a little",
    "自訂": "Custom", "記得休息一下喔": "Remember to take a break",
    "餵食": "Feed", "玩球": "Play ball",
    "肚子餓了": "I'm hungry", "想吃東西": "I want something to eat", "咕嚕咕嚕肚子在叫": "Grrr, my tummy is rumbling",
    "好好吃！": "Yummy!", "吃飽了": "I'm full", "謝謝招待！": "Thanks for the meal!", "已經吃很飽了": "I'm already full",
    "口渴了": "I'm thirsty", "想喝水": "I want some water", "有水可以喝嗎？": "Is there any water?",
    "咕嚕咕嚕": "Gulp gulp", "好解渴！": "So refreshing!", "你也要記得喝水喔": "You should drink water too",
    "現在不渴": "Not thirsty now",
    "陪我玩嘛": "Play with me", "好無聊喔": "I'm so bored", "可以跟我玩一下嗎？": "Can you play with me a bit?",
    "好好玩！": "That was fun!", "再一次再一次！": "Again, again!", "最喜歡跟你玩了": "I love playing with you",
    "玩累了，休息一下": "Tired from playing, resting now",
    # 預設台詞
    "我叫{名字}！": "I'm {name}!", "{名字}會一直陪著你": "{name} will always be with you",
    "今天也辛苦了": "You worked hard today", "要記得喝水喔": "Remember to drink water", "摸摸頭": "Pat my head",
    "小娃娃": "Little doll",
    # 使用說明
    "1. 我的名字": "1. My name",
    "我預設叫Orm喵。想幫我換名字：\n對我按右鍵，點選單最上面的名字 (或旁邊的鉛筆)，\n輸入新名字、按「確定」就好。":
        "My name is Orm Meow by default. To rename me:\nright-click me, click my name at the top of the menu (or the pencil next to it),\ntype a new name and press “OK”.",
    "2. 跟我玩": "2. Play with me",
    "點我一下，我會跟你說話。\n按住我拖一拖，可以把我搬到畫面上別的地方。\n其他功能都在右鍵選單裡。":
        "Click me and I'll talk to you.\nHold and drag me to move me anywhere on the screen.\nEverything else is in the right-click menu.",
    "3. 照顧我": "3. Take care of me",
    "我會慢慢肚子餓、口渴、想玩，太低的時候會跟你說。\n在選單點「餵食」「喝水」「玩球」，我就會很開心。\n不想照顧的話，可以把「照顧我」關掉。":
        "Over time I get hungry, thirsty and want to play, and I'll tell you when it gets low.\nClick “Feed”, “Water” or “Play ball” in the menu to make me happy.\nIf you'd rather not look after me, turn off “Take care of me”.",
    "4. 我是你的工作夥伴": "4. I'm your work buddy",
    "開始專心：番茄鐘，專心一段時間後提醒你休息。\n定時提醒：提醒你喝水、休息眼睛、起來伸展。\n待辦事項：寫下要做的事，做完打勾。\n有鉛筆圖示的地方，按鉛筆就可以修改。":
        "Start focus: a Pomodoro timer that tells you when to take a break.\nReminders: I remind you to drink water, rest your eyes and stretch.\nTo-do list: write down what to do and tick it off when done.\nWherever you see a pencil, click it to make changes.",
    "5. 我們的親密度": "5. Our bond",
    "照顧我、陪我專心工作、完成待辦事項，\n我們就會越來越親密，等級慢慢升高。\n隨著等級增加，會解鎖不同的驚喜！\n解鎖內容會陸續釋出，敬請期待。":
        "Take care of me, focus with me and finish your to-dos,\nand we'll grow closer as my level slowly rises.\nAs your level rises, you'll unlock different surprises!\nMore unlocks are on the way, stay tuned.",
    "6. 隨你喜好調整": "6. Just the way you like",
    "「說說話」旁的鉛筆：改我說的話。\n「我的樣子」：點一下展開，\n讓我站著、坐下或睡覺，也能調面向、活動範圍、走路速度和大小。\n「系統設定」：開機自動出現、切換語言。":
        "Pencil next to “Talk”: change what I say.\n“My look”: click to open it, then have me stand, sit or sleep,\nor change where I look, where I roam, how fast I walk and my size.\n“Settings”: start with Windows, language.",
    "小提醒": "Tips",
    "想讓我離開：系統設定 →「離開」。\n更新到新版本時，名字、等級和待辦都會保留。\n換電腦或重灌前，在系統設定按「備份紀錄」，\n到新電腦再按「讀取備份」，我就會記得你喔。\n忘記怎麼用，隨時回來看這張說明。":
        "To close me: Settings → “Quit”.\nWhen you update to a new version, my name, level and to-dos are kept.\nBefore changing or resetting your computer, press “Back up” in Settings,\nthen “Restore backup” on the new one, and I'll remember you.\nForgot how something works? Come back to this card anytime.",
    # 親密度台詞
    "你今天也來了耶": "You came today too!", "我記得你喔": "I remember you", "跟你在一起好安心": "I feel safe with you",
    "我們是好朋友了吧？": "We're good friends now, right?", "你專心的樣子好帥": "You look cool when you focus",
    "有你在桌面就不無聊": "With you here, the desktop is never boring",
    "今天有想你一下下": "I missed you a little today", "你累了我會知道喔": "I can tell when you're tired",
    "等你忙完再陪我玩": "Play with me when you're done",
    "走到哪都想跟著你": "I want to follow you everywhere", "我會乖乖等你": "I'll wait for you",
    "你笑了，我也會開心": "When you smile, I'm happy too",
    "你是我最好的朋友": "You're my best friend", "我們一起加油吧": "Let's do our best together",
    "謝謝你每天照顧我": "Thank you for looking after me every day",
    "你在想什麼我大概知道": "I kind of know what you're thinking", "不用說我也懂": "You don't have to say it, I get it",
    "辛苦的時候靠一下我": "Lean on me when things are hard",
    "這裡就是我的家": "This is my home", "你是我的家人": "You're my family", "今天也一起過吧": "Let's spend today together too",
    "你是我最重要的寶物": "You're my greatest treasure", "能遇到你真好": "I'm so glad I met you",
    "我會一直記得今天": "I'll always remember today",
    "我們會一直在一起": "We'll always be together", "最喜歡你了": "I like you the most",
    "以後也請多多指教": "Let's keep going together",
    # 選單
    "還沒有名字": "No name yet", "幫我取個名字吧": "Please give me a name",
    "照顧我": "Take care of me", "開始專心": "Start focus", "停止專心": "Stop focus", "結束休息": "End break",
    "定時提醒": "Reminders", "待辦事項": "To-do list", "說說話": "Talk", "站起來": "Stand up", "坐下": "Sit", "變換姿勢": "Pose", "站著": "Stand", "走路": "Walk",
    "起床": "Wake up", "睡覺": "Sleep", "面向": "Face", "左": "Left", "右": "Right", "隨意": "Any",
    "系統設定": "Settings", "我的樣子": "My look", "收起": "Hide", "展開": "Show", "活動範圍": "Roam", "原地": "Stay", "底部": "Bottom",
    "全螢幕": "Screen", "大小": "Size", "走路速度": "Speed", "原速": "Normal", "快": "Fast", "暴走": "Zoomies",
    "記住了，不過我現在待在原地喔": "Got it! I'm staying put for now, though", "我要暴走了！": "Zoomies time!",
    "好，照平常的速度走": "Okay, back to my usual pace", "好，我走快一點": "Okay, I'll walk faster",
    "開機自動出現": "Start at login" if IS_MAC else "Start with Windows", "備份紀錄": "Back up",
    "讀取備份": "Restore backup", "使用說明": "Help", "離開": "Quit", "開": "On", "關": "Off",
    "今天 %d 顆・": "Today %d · ", "%d 分鐘": "%d min", "剩 ": "", "休息 ": "Break ", "還有 %d 件": "%d left",
    "都做完了！": "All done!",
    # 說的話
    "嗨！%s來陪你了": "Hi! %s is here with you", "嗨！我來陪你了": "Hi! I'm here with you",
    "好，我面向左邊": "OK, I'll face left", "好，我面向右邊": "OK, I'll face right", "好，我自己決定": "OK, I'll decide myself", "好，我看著你": "OK, I'll look at you", "正面": "Front",
    "好，餓了渴了想玩，我會跟你說": "OK, I'll tell you when I'm hungry, thirsty or bored",
    "好，我自己照顧自己喔": "OK, I'll take care of myself",
    "升到 Lv%d 了！解鎖新東西": "Lv%d! Something new unlocked",
    "我學會了新的話，按「說說話」聽聽看": "I learned new words, press “Talk” to hear them",
    "升到 Lv%d 了！": "Level up! Lv%d", "Lv%d，已經是最高級了": "Lv%d, that's the max level",
    "Lv%d，再 %d 點升級": "Lv%d, %d more points to level up",
    " (下一級就解鎖新東西)": " (next level unlocks something new)", " (Lv%d 解鎖新東西)": " (Lv%d unlocks something new)",
    "今天已經加滿 %d 點了，明天再來": "You got the full %d points today, come back tomorrow",
    "今天已經加了 %d 點": "%d points so far today",
    "照顧我、專心、完成待辦都會加親密度": "Caring for me, focusing and finishing to-dos all grow our bond",
    "好，番茄鐘打開了": "OK, Pomodoro is on", "好，番茄鐘收起來了": "OK, Pomodoro is off",
    "知道了": "Got it", "桌寵": "pet", "%s-Lv%d-%s備份.json": "%s-Lv%d-%s backup.json", "備份檔": "Backup file",
    "備份好了！換電腦時記得帶著它": "Backed up! Take it with you to your new computer",
    "備份失敗了，換個地方存存看": "Backup failed, try saving it somewhere else",
    "這不是我的備份檔喔": "That's not my backup file", "沒有名字的": "No name",
    "要換成這份備份嗎？\n\n%s-Lv%d-%s備份\n\n現在的名字、等級、待辦會被取代。":
        "Switch to this backup?\n\n%s-Lv%d-%s backup\n\nThe current name, level and to-dos will be replaced.",
    "我回來了！%s記得你喔": "I'm back! %s remembers you", "我回來了！": "I'm back!",
    "確定": "OK", "取消": "Cancel", "恢復預設": "Reset", "番茄鐘時間": "Pomodoro times",
    "每一段要幾分鐘呢？": "How many minutes for each part?", "專心": "Focus", "休息": "Break",
    "長休息 (每 %d 顆一次)": "Long break (every %d)", "分鐘": "min",
    "好，專心 %d 分、休息 %d 分": "OK, focus %d min, break %d min",
    "開始專心 %d 分鐘，加油！": "Focusing for %d minutes, you've got this!",
    "好，先停下來": "OK, stopping for now", "好，休息結束": "OK, break's over",
    "第 {n} 顆番茄完成！好厲害，休息 {m} 分鐘吧": "Pomodoro #{n} done! Great job, take a {m}-minute break",
    "辛苦了！站起來動一動，休息 {m} 分鐘": "Good work! Get up and move around, take a {m}-minute break",
    "休息結束囉！準備好再來一顆了嗎？": "Break's over! Ready for another one?",
    "充好電了嗎？按右鍵開始下一顆": "All recharged? Right-click to start the next one",
    "休息結束了，一起繼續加油吧": "Break time's up, let's keep going together",
    "不要一直戳啦": "Stop poking me", "你戳太多下了": "That's too many pokes", "哼，先不理你": "Hmph, I'm ignoring you",
    "好啦，沒有生氣": "Okay, I'm not mad", "不可以再戳囉": "No more poking, okay?",
    "嗯？醒了": "Hm? I'm awake", "我還沒有名字": "I don't have a name yet",
    "用兩指點我，可以打開選單": "Two-finger click me to open the menu",
    "按右鍵幫我取一個好嗎？": "Right-click and give me one?",
    "修改想說的話": "Edit what I say",
    "一行寫一句話，最多 %d 句。\n點娃娃或按「說說話」時，會隨機挑一句說。\n寫 {名字} 的地方會自動換成娃娃的名字。":
        "One line per sentence, up to %d.\nWhen you click me or press “Talk”, I'll pick one at random.\n{name} is replaced with my name.",
    "一句都沒有：點我時就不說話": "No lines: I'll stay quiet when clicked",
    "已經 %d 句，只會用前 %d 句": "%d lines, only the first %d are used", "已寫 %d / %d 句": "%d / %d lines",
    "幫%s取名字": "Name %s", "你想叫她什麼名字呢？": "What would you like to call her?", "好，以後就叫%s": "OK, %s it is",
    "取名字": "Name me", "要叫我什麼名字呢？": "What would you like to call me?",
    "好，以後我就叫%s！": "OK, from now on I'm %s!",
    "好，我乖乖待在這裡": "OK, I'll stay right here", "好，我在螢幕底下走走": "OK, I'll walk along the bottom",
    "好，整個螢幕都是我的地盤！": "OK, the whole screen is my playground!",
    "先選要提醒什麼吧": "First pick what to remind you of", "好，我會準時提醒你": "OK, I'll remind you on time",
    "好，先不提醒了": "OK, no reminders for now", "要提醒哪些事？每隔幾分鐘提醒一次": "What should I remind you of, and how often?",
    "：": ":", "、": ", ", "等": " and more", "好，我會提醒你：": "OK, I'll remind you: ",
    "別忘了：": "Don't forget: ", "還有 %d 件事沒做喔": "%d things still to do",
    "還有 %d 件事：%s": "%d to go: %s", "今天的事都做完了，好棒": "Everything's done today, great job",
    "目前沒有待辦事項，按鉛筆可以新增": "No to-dos yet, press the pencil to add one",
    "今天的事都做完了，辛苦了": "All done for today, good work",
    "好棒！完成了": "Great, done!", "做完一件了，好厲害": "One down, amazing", "太好了，又少一件": "Nice, one less to go",
    "目前沒有待辦事項，在下面加一件吧": "No to-dos yet, add one below", "加入": "Add",
    "清除已完成": "Clear done", "關閉": "Close", "以後開機我就會出現": "I'll show up when Windows starts",
    "請到工作管理員的「啟動應用程式」\n把我打開": "Please turn me on in\nTask Manager → Startup apps", "設定失敗了": "Couldn't change that setting",
}
LANG_OPTIONS = (("中文", "zh"), ("English", "en"))


EN.update({"拍照": "Take a photo", "存在「圖片」的%s資料夾": "Saved in Pictures → %s", "再拍一張": "Take another", "打開資料夾": "Open folder",
           "照片存不起來，等一下再試試看": "Couldn't save the photo, let's try again later", "拍好了": "Got it!", "我有笑喔": "I was smiling",
           "這張要留著": "Let's keep this one", "泡泡顏色": "Bubble", "原色": "Classic", "粉紅": "Pink", "天藍": "Blue",
           "換回原本的顏色了": "Back to the original color", "粉紅色的，好看嗎？": "Pink! Does it look good?",
           "天藍色的，好看嗎？": "Sky blue! Does it look good?", "之後更新會有更多衣服": "More outfits are coming in future updates"})
EN.update({"衣櫃": "Wardrobe", "有新衣服": "New outfits!", "%d 套": "%d outfits", "穿上": "Wear",
           "正在穿": "Wearing", "升級會解鎖更多衣服": "Level up to unlock more outfits",
           "上一頁": "Prev", "下一頁": "Next", "%d / %d 頁": "Page %d / %d"})


EN.update({
    "Ling小熊": "Ling Bear", "給%s": "To %s", "寫情書": "Write a love letter", "有回信": "New reply!",
    "%s的回信": "A reply from %s", "寫給%s的信": "Letter to %s", "寄出去": "Send", "幫我想一句": "Give me an idea",
    "以前的信": "Old letters", "上一封": "Previous", "下一封": "Next", "寫信": "Write", "寫回信": "Write back", "%d / %d 字": "%d / %d",
    "好，{玲}等一下就來": "OK, {玲} will be here soon", "好，就我陪你": "OK, it's just you and me",
    "找%s來": "Call %s over", "跟%s說再見": "Say bye to %s", "{玲}，快來找我": "{玲}, come see me",
    "信寫好了，等{玲}來拿": "Letter's done, {玲} will pick it up", "{玲}的信來了，按右鍵可以看": "{玲} wrote back, right-click to read it",
    "我來找{Orm}了": "I came to see you, {Orm}", "胖胖": "Pangpang", "小Orm": "Little Orm", "Orm喵": "Orm Meow", "{玲}來了": "{玲}, you're here", "剛好經過，來看看{Orm}": "I was passing by, {Orm}",
    "我一直在等{玲}": "I've been waiting for you, {玲}", "有沒有乖乖的？": "Have you been good?", "有，我很乖": "Yes, very good",
    "今天過得好嗎？": "How was your day?", "看到{玲}就很好": "Good, now that {玲} is here", "怎麼趴在地上？": "Why are you lying down?", "等{玲}等到沒力氣了": "I ran out of energy waiting for {玲}",
    "是不是餓了？": "Are you hungry?", "有一點，看到{玲}就好多了": "A little, but better now that {玲} is here",
    "要不要喝點水？": "Want some water?", "{玲}陪我一下就好": "Just stay with me, {玲}", "{Orm}叫我嗎？": "Did you call me, {Orm}?",
    "對，我想{玲}了": "Yes, I missed you, {玲}", "我來了": "I'm here", "{玲}好快喔": "That was fast, {玲}", "怎麼了？": "What's up?",
    "沒事，就是想看{玲}": "Nothing, I just wanted to see you, {玲}", "{Orm}今天很可愛": "You look cute today, {Orm}", "我每天都很可愛": "I'm cute every day",
    "要不要抱一下？": "Want a hug?", "要": "Yes", "有好好吃飯嗎？": "Have you been eating well?", "{玲}陪我，我就吃": "I will if you stay, {玲}",
    "這裡好舒服": "It's cozy here", "那{玲}多待一下": "Then stay a little longer, {玲}", "尾巴在搖喔": "Your tail is wagging", "才沒有": "It is not",
    "在忙什麼？": "What are you up to?", "在忙著想{玲}": "Busy missing {玲}", "等一下想去哪裡？": "Where to next?",
    "跟{玲}去哪裡都好": "Anywhere with you, {玲}", "看我一下": "Look at me", "我一直在看{玲}": "I always am, {玲}",
    "我先走了，下次再來": "I have to go, I'll be back", "{玲}路上小心": "Take care, {玲}", "要乖乖的": "Be good",
    "{玲}也要乖乖的": "You be good too, {玲}", "下次見": "See you", "要快點來找我": "Come back soon", "是寫給我的嗎？": "Is this for me?",
    "對，{玲}回家再看": "Yes, read it at home, {玲}", "我會好好看的": "I'll read every word", "不可以笑我": "No laughing at me",
    "又有信可以看了": "Another letter for me", "這封寫很久喔": "This one took a while", "我寫了回信給{Orm}": "I wrote you back, {Orm}",
    "真的嗎？我要看": "Really? Let me see", "信寫好了": "Here's my letter", "我等{玲}的信好久了": "I waited so long, {玲}",
})
EN.update(zip([s for pair in LETTERS for s in pair], [
    "So tired today\nI got home and just wanted to sleep\nHow about you?",
    "Me too\nTwo bowls of noodles fixed it\nYou should sleep more",
    "I got you a coffee today\nLight roast, right?\nIt's on your desk",
    "I had it, thank you\nWhy were you up so early that day?",
    "I change the water every day\nfor the flowers you gave me\nThank you for coming that day",
    "Of course I came\nDo you still have the flowers?",
    "Sorry I fell asleep again yesterday\nI forgot what you were telling me",
    "It's okay, I forgot too\nYou looked really tired that day\nSleep more when you can",
    "I'm still thinking about that dog\nIt was so fluffy\nI want to hug it again",
    "Me too\nIt really was heavy\nLet's go back there sometime",
    "Call me next time you go running\nI'll get up\nJust don't run too fast",
    "Okay, I'll go slow\nWe can walk when you get tired\nThen we'll get breakfast",
    "Next time we go to the beach, no work\nI want to lie down",
    "Sure\nI want grilled shrimp",
    "My phone is full so I'm deleting photos\nI've barely deleted any\nSo many of them are you",
    "You can delete the ones with my eyes closed\nSend me the rest",
    "I set three alarms\nand still overslept\nCan you wake me up from now on?",
    "Sure\nI work out every morning anyway\nI'll call you when I'm done",
    "I didn't see you at all today\nIt feels a bit strange\nI miss you",
    "I miss you too\nI'll come over to see you",
]))
EN.update(zip(LING_LETTERS, [
    "I read your letter\nThank you for writing to me",
    "I put your letter away\nwith all the other ones",
    "I worked late today\nand came back to your letter\nIt made me happy",
    "Did you get enough sleep today?\nSleep more when you can",
    "I'm having a late-night snack\nand reading your letter",
    "I'm not good at writing these\nbut I miss you\nI really do",
    "I'm still using the pen you gave me\nIt writes really well",
    "I just worked out and my hand is shaky\nSorry about the messy writing",
    "Want to eat together tomorrow?\nThink about what you want\nIf you can't decide, I'll pick",
    "There's a lot I want to tell you\nI'll save it for when we meet\nGo to sleep first",
]))


if IS_MAC:                      # Mac 的英文說明不要提到 Windows
    for _k, _v in EN.items():
        EN[_k] = _v.replace("start with Windows", "start at login").replace("when Windows starts", "when you log in")
MAC_ZH = {}
if IS_MAC:                      # MacBook 沒有右鍵，是用兩指點觸控板 (2027-01-01 使用者提醒)
    for _k, _v in list(EN.items()):
        _z = _k
        for _a, _b in (("對我按右鍵，點選單", "用兩指點我 (或按滑鼠右鍵)，點選單"), ("其他功能都在右鍵選單裡。", "用兩指點我 (或按滑鼠右鍵)，其他功能都在選單裡。"),
                       ("按右鍵開始下一顆", "兩指點我開始下一顆"), ("按右鍵可以看", "兩指點我可以看"), ("按右鍵幫我取", "兩指點我，幫我取")):
            _z = _z.replace(_a, _b)
        if _z != _k:
            MAC_ZH[_k] = _z
        for _a, _b in (("right-click me, click", "two-finger click me (or right-click), then click"),
                       ("Everything else is in the right-click menu.", "Two-finger click me (or right-click) to open the menu."),
                       ("Right-click to start", "Two-finger click me to start"), ("Right-click and give", "Two-finger click me and give"),
                       ("right-click to read", "two-finger click me to read")):
            _v = _v.replace(_a, _b)
        EN[_k] = _v


def T(s):
    """把中文換成目前的語言（找不到對應的就照原樣，例如使用者自己寫的話）"""
    return EN.get(s, s) if LANG == "en" else MAC_ZH.get(s, s)


ICONS["cat"] = ["DD.......DD", "DPD.....DPD", "DPPDDDDDPPD", "DWWWWWWWWWD", "DWWWWWWWWWD", "DWDWWWWWDWD",
                "DWDWWWWWDWD", "DPWWWPWWWPD", "DWWWWWWWWWD", ".DWWWWWWWD.", "..DDDDDDD.."]      # 我的樣子：白色小貓臉（使用者 2026-12-21 選的）
ICONS["letter"] = ["...........", "...........", "DDDDDDDDDDD", "DDWWWWWWWDD", "DWDWWWWWDWD", "DWWDPWPDWWD",
                   "DWWPPPPPWWD", "DWWWPPPWWWD", "DWWWWPWWWWD", "DDDDDDDDDDD", "..........."]
ICONS["shoe"] = ["...........", "...........", ".DDDD......", ".DPPPD.....", ".DPPWPD....", ".DPPPWPDD..",
                 ".DPPPPPPPD.", ".DPPPPPPPPD", ".DWWWWWWWWD", ".DDDDDDDDDD", "..........."]      # 走路速度：粉紅球鞋
ICONS["ling"] = [".DD.DD.....", "DPPDPPD....", "DPPPPPD....", "DPPPPPD....", ".DPPPDDDDD.", "..DPDBBDBBD",
                 "...DDBBBBBD", "....DBBBBBD", ".....DBBBD.", "......DBD..", ".......D..."]      # 粉紅、藍兩顆心，不畫臉（使用者 2026-12-21 選的）


def system_lang():
    """沒選過語言：Windows 是中文就說中文，其他一律英文"""
    try:
        if IS_MAC:                       # Mac：看「偏好的語言」第一個是不是中文
            import subprocess
            out = subprocess.run(["defaults", "read", "-g", "AppleLanguages"], capture_output=True,
                                 text=True, timeout=3).stdout
            first = next((t.strip(' "(),') for t in out.splitlines() if t.strip(' "(),')), "")
            return "zh" if first.lower().startswith("zh") else "en"
        return "zh" if (ctypes.windll.kernel32.GetUserDefaultUILanguage() & 0x3ff) == 0x04 else "en"
    except Exception:
        return "zh"


def load_cfg_defaults():
    return {"scale": 2, "remind": 0, "x": None}


# 每個設定應該是什麼型態；讀進來的檔案（自己的設定或別人給的備份）型態不對的就丟掉，用預設值
# （2026-11-22 資安檢查：壞掉或被改過的備份檔會讓程式當掉）
NUM = (int, float)
CFG_TYPES = {"name": str, "scale": NUM, "remind": NUM, "x": NUM, "pad": NUM, "lang": str, "face": str, "roam": str, "speed": str,
             "bubble": str, "walk": bool, "care": bool, "remind_on": bool, "pomo_on": bool, "help_seen": bool, "care_t": NUM,
             "intro": list, "todos": list, "reminders": dict, "stats": dict, "bond": dict, "pomo": dict,
             "pomo_work": NUM, "pomo_break": NUM, "pomo_long": NUM, "backup_of": str, "backup_t": str,
             "wear": NUM, "wear_seen": NUM, "letters": list, "ling": dict}


def clean_cfg(data):
    if not isinstance(data, dict):
        return {}
    out = {}
    for k, v in data.items():
        want = CFG_TYPES.get(k)
        if want is None or (isinstance(v, want) and not (want is NUM and isinstance(v, bool))):
            out[k] = v
    if isinstance(out.get("name"), str):
        out["name"] = out["name"][:12]
    if isinstance(out.get("intro"), list):
        out["intro"] = [str(s)[:40] for s in out["intro"] if isinstance(s, str)][:INTRO_MAX]
        # 舊版預設台詞拼錯，已經存進設定的也一起改正（2026-12-01）
        out["intro"] = [s.replace("jao khwan jai", "jao kwam rak") for s in out["intro"]]
    if isinstance(out.get("todos"), list):
        out["todos"] = [t for t in out["todos"] if isinstance(t, dict) and isinstance(t.get("text"), str)][:200]
    for k in ("stats", "bond", "reminders", "pomo"):
        if isinstance(out.get(k), dict):
            out[k] = dict(out[k])
    if isinstance(out.get("stats"), dict):
        out["stats"] = {s: v for s, v in out["stats"].items() if isinstance(v, NUM) and not isinstance(v, bool)}
    if isinstance(out.get("bond"), dict) and not isinstance(out["bond"].get("pts", 0), NUM):
        out["bond"].pop("pts", None)
    if isinstance(out.get("letters"), list):
        out["letters"] = clean_letters(out["letters"])
    if isinstance(out.get("ling"), dict):
        g = out["ling"]
        out["ling"] = {k: g[k] for k in ("visit", "reply") if isinstance(g.get(k), NUM) and not isinstance(g[k], bool)}
        out["ling"]["on"] = g.get("on") is not False
        if isinstance(g.get("used"), list):
            out["ling"]["used"] = [x for x in g["used"] if isinstance(x, str)][:100]
        if isinstance(g.get("ask"), str):
            out["ling"]["ask"] = g["ask"][:300]
        if isinstance(g.get("name"), str):
            out["ling"]["name"] = g["name"][:12]
    if isinstance(out.get("reminders"), dict):
        out["reminders"] = {r: v for r, v in out["reminders"].items() if isinstance(v, dict)}
    return out


def load_cfg():
    global FIRST_RUN
    FIRST_RUN = not os.path.exists(CFG) and not os.path.exists(OLD_CFG)   # 完全沒有紀錄＝第一次用
    cfg = load_cfg_defaults()
    try:
        os.makedirs(DATA_DIR, exist_ok=True)
        if not os.path.exists(CFG) and os.path.exists(OLD_CFG):   # 舊版的紀錄搬到 AppData（只搬一次，舊檔留著）
            import shutil
            shutil.copy(OLD_CFG, CFG)
    except Exception:
        pass
    try:
        with open(CFG, encoding="utf-8") as f:
            cfg.update(clean_cfg(json.load(f)))
    except Exception:
        pass
    return cfg


_MAC_AREA = [0, None]


def work_area():
    """螢幕上可以放娃娃的範圍（扣掉工作列／Dock、選單列）：(左, 上, 右, 下)"""
    if IS_MAC:
        now = time.time()
        if _MAC_AREA[1] is None or now - _MAC_AREA[0] > 3:      # 每 3 秒問一次就好
            _MAC_AREA[:] = [now, mac_work_area()]
        return _MAC_AREA[1]
    class RECT(ctypes.Structure):
        _fields_ = [("l", ctypes.c_long), ("t", ctypes.c_long),
                    ("r", ctypes.c_long), ("b", ctypes.c_long)]
    r = RECT()
    ctypes.windll.user32.SystemParametersInfoW(0x30, 0, ctypes.byref(r), 0)
    return r.l, r.t, r.r, r.b


def mac_work_area():
    try:                                   # 有裝 pyobjc 就用系統給的可用範圍（最準）
        from AppKit import NSScreen
        sc = NSScreen.screens()[0]          # 主螢幕 (mainScreen 會跟著正在用的視窗換螢幕，她會跳來跳去)
        full, vis = sc.frame(), sc.visibleFrame()
        H = full.size.height                # Mac 的座標從左下角算，換成從左上角
        return (int(vis.origin.x), int(H - vis.origin.y - vis.size.height),
                int(vis.origin.x + vis.size.width), int(H - vis.origin.y))
    except Exception:
        pass
    r = tk._default_root
    sw, sh = (r.winfo_screenwidth(), r.winfo_screenheight()) if r else (1440, 900)
    return 0, 25, sw, sh - 80             # 大概扣掉上面的選單列、下面的 Dock


def startup_file():
    if IS_MAC:
        return os.path.join(os.path.expanduser("~"), "Library", "LaunchAgents", "app.%s.pet.plist" % APP_ID.lower())
    return os.path.join(os.environ.get("APPDATA", ""),
                        r"Microsoft\Windows\Start Menu\Programs\Startup", "Ling小熊桌寵.vbs" if LING else "桌面寵物.vbs")


def write_startup():
    """打開「開機自動出現」：Windows 在「啟動」資料夾放一個 vbs；Mac 放一個 LaunchAgent"""
    path = startup_file()
    if IS_MAC:
        import plistlib
        os.makedirs(os.path.dirname(path), exist_ok=True)
        args = [sys.executable] if FROZEN else [sys.executable, os.path.abspath(__file__)] + (["--ling"] if LING else [])
        with open(path, "wb") as f:
            plistlib.dump({"Label": "app.%s.pet" % APP_ID.lower(), "ProgramArguments": args, "RunAtLoad": True}, f)
        return
    with open(path, "w", encoding="utf-16") as f:
        f.write('CreateObject("WScript.Shell").Run "%s", 0, False\r\n' % launch_command().replace('"', '""'))


def in_store():
    """是不是從 Microsoft Store 裝的（MSIX 套件裡執行）。商店版不能在「啟動」資料夾放檔案，要用 Windows 的啟動工作"""
    if not (IS_WIN and FROZEN):
        return False
    try:
        n = ctypes.c_uint32(0)
        return ctypes.windll.kernel32.GetCurrentPackageFullName(ctypes.byref(n), None) == 122      # 122＝有套件名稱；15700＝不是套件
    except Exception:
        return False


STORE = in_store()
STORE_TASK = "LingBearStartup" if LING else "OrmMeowStartup"       # 要跟 AppxManifest.xml 的 TaskId 一樣


class StoreStartup:
    """商店版的「開機自動出現」：Windows.ApplicationModel.StartupTask。狀態：0 關、1 使用者在工作管理員關掉、2 開、3 被公司規定關、4 被公司規定開"""
    def __enter__(self):
        self.keep, self.ro = [], ctypes.WinDLL("combase")
        self.ro.RoInitialize(0)
        name, cls, fac = ctypes.c_void_p(), ctypes.c_void_p(), ctypes.c_void_p()
        for text, out in (("Windows.ApplicationModel.StartupTask", cls), (STORE_TASK, name)):
            self.check(self.ro.WindowsCreateString(ctypes.c_wchar_p(text), len(text), ctypes.byref(out)))
        self.check(self.ro.RoGetActivationFactory(cls, self.guid("ee5b60bd-a148-41a7-b26e-e8b88a1e62f8"), ctypes.byref(fac)))
        self.keep.append(fac)
        self.task = self.wait(self.call(fac, 7, name), ctypes.c_void_p)      # GetAsync
        for h in (cls, name):
            self.ro.WindowsDeleteString(h)
        return self

    def __exit__(self, *_a):
        for p in reversed(self.keep):
            ctypes.WINFUNCTYPE(ctypes.c_ulong, ctypes.c_void_p)(self.slot(p, 2))(p)      # Release

    @staticmethod
    def check(hr):
        if hr & 0x80000000:
            raise OSError("0x%08x" % (hr & 0xffffffff))

    @staticmethod
    def guid(text):
        import uuid
        return ctypes.create_string_buffer(uuid.UUID(text).bytes_le, 16)

    @staticmethod
    def slot(p, i):
        return ctypes.cast(ctypes.cast(p, ctypes.POINTER(ctypes.c_void_p))[0], ctypes.POINTER(ctypes.c_void_p))[i]

    def call(self, p, i, *args, out=ctypes.c_void_p):
        """叫物件的第 i 個方法，回傳最後一個輸出值"""
        r = out() if out else None
        a = list(args) + ([ctypes.byref(r)] if out else [])
        self.check(ctypes.WINFUNCTYPE(ctypes.c_long, ctypes.c_void_p, *[ctypes.c_void_p] * len(a))(self.slot(p, i))(p, *a))
        if out is ctypes.c_void_p:
            self.keep.append(r)
        return r

    def wait(self, op, out):
        """等 IAsyncOperation 做完（最多 5 秒）"""
        info = self.call(op, 0, self.guid("00000036-0000-0000-c000-000000000046"))
        end = time.time() + 5
        while self.call(info, 7, out=ctypes.c_int).value == 0 and time.time() < end:
            time.sleep(0.01)
        return self.call(op, 8, out=out)

    def state(self):
        return self.call(self.task, 8, out=ctypes.c_int).value

    def turn(self, on):
        if on:
            return self.wait(self.call(self.task, 6), ctypes.c_int).value      # RequestEnableAsync
        self.call(self.task, 7, out=None)                                      # Disable
        return self.state()


def auto_on():
    """「開機自動出現」現在是不是開著"""
    if not STORE:
        return os.path.exists(startup_file())
    try:
        with StoreStartup() as s:
            return s.state() in (2, 4)
    except Exception:
        return False


def auto_turn(on):
    """打開或關掉「開機自動出現」，回傳現在是不是開著"""
    if STORE:
        with StoreStartup() as s:
            return s.turn(on) in (2, 4)
    if on:
        write_startup()
    elif os.path.exists(startup_file()):
        os.remove(startup_file())
    return auto_on()


_QUARTZ = []


def mouse_down():
    """現在滑鼠左鍵或右鍵是不是按著（不管點在哪個程式上）"""
    try:
        if IS_WIN:
            u = ctypes.windll.user32
            return bool((u.GetAsyncKeyState(1) & 0x8000) or (u.GetAsyncKeyState(2) & 0x8000))
        if IS_MAC:
            if not _QUARTZ:
                q = ctypes.cdll.LoadLibrary("/System/Library/Frameworks/ApplicationServices.framework/ApplicationServices")
                q.CGEventSourceButtonState.restype = ctypes.c_bool
                q.CGEventSourceButtonState.argtypes = [ctypes.c_int32, ctypes.c_uint32]
                _QUARTZ.append(q)
            q = _QUARTZ[0]
            return bool(q.CGEventSourceButtonState(0, 0) or q.CGEventSourceButtonState(0, 1))
    except Exception:
        pass
    return False


def see_through(win):
    """視窗底色（KEY）變透明，只看得到娃娃、泡泡、卡片本身"""
    win.config(bg=KEY)
    if IS_MAC:
        win.attributes("-transparent", True)
    else:
        win.attributes("-transparentcolor", KEY)


def clear_photo(im):
    """視窗上直接看得到的圖（娃娃、泡泡尾巴）。Mac 的 Tk 不會把有透明度的圖畫在透明的底上，
    整張會不見（2027-01-01 在雲端 Mac 上發現），所以多帶一張同形狀的實心底，由 MacPic 先鋪好再疊圖"""
    if not IS_MAC:
        return ImageTk.PhotoImage(im.convert("RGB"))
    ph = ImageTk.PhotoImage(im)
    ph.under = ImageTk.BitmapImage(im.getchannel("A").point(lambda a: 255 if a else 0).convert("1"), foreground="#ffffff")
    return ph


class MacPic(tk.Canvas):
    """Mac 用來放娃娃的元件，用法跟 Label 一樣：config(image=…)"""
    def __init__(self, master, **kw):
        super().__init__(master, width=1, height=1, **kw)
        self.pics = [self.create_image(0, 0, anchor="nw") for _ in range(2)]

    def config(self, image=None, **kw):
        if image is not None:
            kw.update(width=image.width(), height=image.height())
            self.itemconfig(self.pics[0], image=image.under)
            self.itemconfig(self.pics[1], image=image)
            self.keep = image
        return super().config(**kw)


ClearLabel = MacPic if IS_MAC else tk.Label


def borderless(win, typing=False):
    """沒有標題列的視窗。Mac 上要打字的視窗（取名字、待辦…）不能用 overrideredirect，不然鍵盤打不進去"""
    if IS_MAC and typing:
        try:
            win.tk.call("::tk::unsupported::MacWindowStyle", "style", win._w, "plain", "none")
            return
        except tk.TclError:
            pass
    win.overrideredirect(True)


def launch_command():
    """開機自動出現用的指令：打包版直接開 exe，開發版用 pythonw 開 pet.pyw"""
    if FROZEN:
        return '"%s"' % sys.executable
    return '"%s" "%s"%s' % (pythonw(), os.path.abspath(__file__), " --ling" if LING else "")


def running_inside_zip():
    """打包版是不是在 zip 裡直接被打開（Windows 檔案總管或 7-Zip 會先解到暫存資料夾）"""
    if not FROZEN:
        return False
    exe_dir = os.path.dirname(os.path.abspath(sys.executable)).lower()
    if "\\temp\\" not in exe_dir + "\\":          # 暫存資料夾（不用比對 TEMP 變數，免得遇到 8.3 短路徑）
        return False
    return ".zip" in exe_dir or os.path.basename(exe_dir).startswith("7zo")


def pythonw():
    exe = sys.executable
    cand = os.path.join(os.path.dirname(exe), "pythonw.exe")
    return cand if os.path.exists(cand) else exe


def mirror_frame(im):
    """左右翻面；衣服上的愛心圖案不跟著翻：翻轉後放回原來那一邊"""
    orig, im = im, ImageOps.mirror(im)
    po, pm = orig.load(), im.load()
    pts = [(x, y) for y in range(60, 82) for x in range(48, 56)
           if po[x, y][3] and abs(po[x, y][0] - 0xba) < 30
           and abs(po[x, y][1] - 0x4b) < 30 and abs(po[x, y][2] - 0x44) < 30]
    if pts:
        left = min(x for x, y in pts) - 1
        for x, y in pts:
            pm[95 - x, y] = po[left, y]
        for x, y in pts:
            pm[x + 1, y] = po[x, y]
    eye_shine(pm)
    return im


def eye_shine(p):
    """朝右的眼睛：翻面後亮點跑到右上，看起來像往後看；放回左上，跟朝左、正面一樣（2026-12-31 使用者）"""
    white, dark, iris = (254, 255, 246, 255), (72, 46, 35, 255), (106, 72, 54, 255)
    for y in range(30, 90):
        for x in range(24, 70):
            if p[x + 3, y] == white and p[x + 3, y + 1] == dark and all(p[x + i, y + j] == iris for i in (0, 1, 2) for j in (0, 1)):
                w = 5 if p[x + 4, y + 1] == dark else 4          # 打網球看著球的時候，一邊的眼珠窄一格
                rows = [(y, white, iris), (y + 1, dark, iris)]
                if p[x, y - 1] == dark:                          # 往下看的時候，最上面那排是眼白
                    rows.append((y - 1, white, dark))
                for r, a, b in rows:
                    for i in range(w):
                        p[x + i, r] = a if i < 2 else b


if LING:
    import pet_ling
    pet_ling.setup(globals())


class Pet:
    def __init__(self, selftest=None):
        self.cfg = load_cfg()
        self.selftest = selftest
        self.apply_lang()
        self.root = r = tk.Tk()
        r.title("Ling小熊" if LING else "桌面寵物")
        if IS_MAC:
            r.tk.call("tk", "scaling", 96 / 72)      # 字的大小跟 Windows 一樣（Mac 預設 72 dpi，字會變很小）
        borderless(r)
        r.attributes("-topmost", True)
        see_through(r)
        self.label = ClearLabel(r, bg=KEY, bd=0, highlightthickness=0, cursor="hand2")
        self.label.pack()

        self.src = Image.open(DOLL).convert("RGBA")
        self.load_frames()
        self.next_ear = time.time() + 6
        self.ear_until = 0
        self.cache = {}
        self.scale = min(max(int(self.cfg.get("scale") or 2), SIZES[0][1]), SIZES[-1][1])
        self.w = (CROP[2] - CROP[0]) * self.scale
        self.h = (CROP[3] - CROP[1]) * self.scale

        l, t, rr, b = work_area()
        x = self.cfg.get("x")
        if isinstance(x, (int, float)) and not self.cfg.get("pad"):
            x -= PAD * self.scale           # 視窗變寬了：往左挪，娃娃才會留在原來的位置
        self.cfg["pad"] = PAD
        self.x = float(x) if isinstance(x, (int, float)) else rr - self.w - 120.0
        m = PAD * self.scale                # 透明邊可以超出螢幕，娃娃本身才能走到螢幕邊邊
        self.x = min(max(self.x, l - m), rr - self.w + m)
        self.y = float(b - self.h)
        self.rest_y = self.y            # 全螢幕模式用：它停著的高度（其他模式一律是螢幕最底下）
        self.target_y = self.y
        self.vy = 0.0
        self.face = -1                  # -1 面向左（原圖），1 面向右；走路的方向
        self.rush_left = 0              # 暴走：這一輪還要連跑幾趟
        self.front = True               # 選「隨意」時，停下來要不要正對前面
        self.state = "idle"
        now = time.time()
        self.until = now + 3
        self.target = self.x
        self.next_blink = now + 2
        self.blink_until = 0
        self.shut_until = 0              # 專心中被點：閉眼到這個時間
        self.cheer = 0                   # 番茄鐘完成：還要再開心跳幾下
        self.land_until = 0
        self.read_t0 = 0                 # 專心讀書：開始的時間（0＝沒在讀）
        self.back_t0 = self.back_until = 0      # 轉過去搖尾巴
        self.pokes = []                  # 最近被點的時間，點太多下會鬧脾氣
        self.sulk_until = 0              # 轉過去鬧脾氣到這個時間
        self.lie_t0 = 0                  # 沒力氣趴下的時間（0＝沒有趴著）
        self.sleep_t0 = 0                # 開始睡的時間（先蹲下、坐好，再閉眼睛）
        self.read_off = 0                # 讀完站起來：蹲一下到這個時間
        self.read_until = 0              # 平常偶爾讀書：讀到這個時間
        self.sit_t0 = 0                 # 坐下的時間（0＝沒有坐著）
        self.sit_until = 0
        self.last_remind = now
        self.menu = None
        self.care_init()
        self.remind_init()
        self.todo_init()
        self.bond_init()
        self.ling_init()
        self.last_top = now
        self.cur = None
        self.drag = None

        # 對話泡泡
        self.bub = tk.Toplevel(r)
        borderless(self.bub)
        self.bub.attributes("-topmost", True)
        # 樣子跟右鍵選單同一套：奶油色小卡片、深棕色外框、像素風缺角，下面有一個指向娃娃的小尾巴
        BG, EDGE = MENU_COLORS[0], MENU_COLORS[1]
        see_through(self.bub)
        card = self.bub_card = tk.Frame(self.bub, bg=EDGE)
        card.pack()
        inner = tk.Frame(card, bg=BG)
        inner.pack(padx=3, pady=3)
        iz = max(2, round(r.winfo_fpixels("1i") / 96 * 1.5))
        self.bub_icons = {k: ImageTk.PhotoImage(icon_image(k, iz)) for k in tuple(c["icon"] for c in CARE.values()) + ("heart", "moon", "drop", "tomato", "rest", "bell", "eye", "stretch", "star", "note", "letter")}
        self.bub_icon = tk.Label(inner, image=self.bub_icons["heart"], bg=BG, bd=0)
        self.bub_icon.pack(side="left", padx=(10, 0), pady=6)
        self.bub_label = tk.Label(inner, text="", bg=BG, fg=MENU_COLORS[2],
                                  font=(UI_FONT, 11, "bold"), padx=8, pady=6)
        self.bub_label.pack(side="left", padx=(0, 4))
        for rx, ry, anchor in ((0, 0, "nw"), (1, 0, "ne"), (0, 1, "sw"), (1, 1, "se")):
            tk.Frame(card, bg=KEY, width=3, height=3).place(relx=rx, rely=ry, anchor=anchor)
        # 小尾巴不放正中間、稍微歪一邊比較可愛（使用者 2026-11-19 要求）：靠左一點，尖端斜斜地指向娃娃
        self.bub_tail_lbl = ClearLabel(self.bub, bg=KEY, bd=0, highlightthickness=0)
        self.bub_tail_lbl.pack(anchor="w", padx=(BUB_TAIL_X, 0))
        # 尾巴接上去的地方，把卡片下緣的外框蓋掉一小段
        self.bub_patch = tk.Frame(self.bub, bg=BG)
        self.bub_patch.place(in_=card, x=BUB_TAIL_X + 3, rely=1.0, anchor="sw", width=12, height=3)
        self.bub_inner, self.bub_color = inner, None
        self.bub.withdraw()

        # 番茄鐘的倒數小牌子（顯示在娃娃頭上）
        self.pomo = None                 # None＝沒在計時；否則 {"phase": "work"/"break", "end": 時間, "long": 是否長休息}
        self.pchip = tk.Toplevel(r)
        borderless(self.pchip)
        self.pchip.attributes("-topmost", True)
        see_through(self.pchip)
        pc = self.pchip_card = tk.Frame(self.pchip, bg=EDGE)
        pc.pack()
        pin = tk.Frame(pc, bg=BG)
        pin.pack(padx=2, pady=2)
        self.pchip_icon = tk.Label(pin, image=self.bub_icons["tomato"], bg=BG, bd=0)
        self.pchip_icon.pack(side="left", padx=(6, 0), pady=3)
        self.pchip_label = tk.Label(pin, text="25:00", bg=BG, fg=MENU_COLORS[2],
                                    font=(MONO_FONT, 11, "bold"), padx=6, pady=1)
        self.pchip_label.pack(side="left")
        for rx, ry, anchor in ((0, 0, "nw"), (1, 0, "ne"), (0, 1, "sw"), (1, 1, "se")):
            tk.Frame(pc, bg=KEY, width=2, height=2).place(relx=rx, rely=ry, anchor=anchor)
        self.pchip.withdraw()
        self.bub_until = 0
        self.bub_shown = False

        self.build_menu()
        self.label.bind("<ButtonPress-1>", self.on_press)
        self.label.bind("<B1-Motion>", self.on_motion)
        self.label.bind("<ButtonRelease-1>", self.on_release)
        self.label.bind("<Button-3>", self.on_menu)
        if IS_MAC:                                   # Mac 的 Tk 把右鍵叫 Button-2；也支援 Control＋點一下
            self.label.bind("<Button-2>", self.on_menu)
            self.label.bind("<Control-Button-1>", self.on_menu)

        self.place()
        self.say(T("嗨！%s來陪你了") % self.pet_name(), 4)
        if IS_MAC and FIRST_RUN:                     # 第一次見面：告訴 MacBook 玩家怎麼打開選單
            r.after(6000, lambda: self.say("用兩指點我，可以打開選單", 8))
        if SHOW_HELP and not self.cfg.get("help_seen") and not selftest:   # 第一次見面：自動打開使用說明（只有一次）
            self.cfg["help_seen"] = True
            self.save()
        if FIRST_RUN and FROZEN and not STORE and not selftest and not auto_on():      # 商店版在 AppxManifest.xml 就設好了
            # 第一次打開下載版：預設開機自動出現（使用者 2026-11-26 要求），之後可在系統設定關掉；舊使用者不動
            try:
                write_startup()
            except Exception:
                pass
            r.after(1500, self.help_window)
        r.after(TICK, self.tick)
        if selftest:
            self.run_selftest()

    # ---------- 畫面 ----------
    def load_frames(self):
        """讀 frames 資料夾裡的動作圖（檔名＝動作名稱）；缺的就用 doll.png 代替"""
        self.frames, self.frames_r = {}, {}
        self.frames_f = {}                              # 正對前面的圖（2026-12-24），放在 frames/正面
        d = FRAME_DIR
        if os.path.isdir(d):
            for fn in os.listdir(d):
                if fn.lower().endswith(".png"):
                    try:
                        im = Image.open(os.path.join(d, fn)).convert("RGBA")
                        if im.size == self.src.size:
                            self.put_frame(os.path.splitext(fn)[0], im)
                    except Exception:
                        pass
        d = os.path.join(FRAME_DIR, "正面")
        if os.path.isdir(d):
            for fn in os.listdir(d):
                n, ext = os.path.splitext(fn)
                if ext.lower() == ".png":
                    try:
                        self.frames_f[pet_ling.ALIAS.get(n, n) if LING else n] = Image.open(os.path.join(d, fn)).convert("RGBA")
                    except Exception:
                        pass
        self.plain = dict(self.frames)                  # 預設衣服朝左的圖：換衣服時用來找正面要改哪些點
        self.apply_wear()

    def front_frame(self, name):
        """正對前面的圖；換了衣服就把「正面和朝左不一樣的地方」疊到那套衣服上（身體沒有左右之分）"""
        f, base, cur = self.frames_f.get(name), self.plain.get(name), self.frames.get(name)
        if f is None or cur is None or base is None or cur is base:
            return f if cur is not None else None
        def px(im):
            return [p if p[3] else (0, 0, 0, 0) for p in im.getdata()]
        out = cur.copy()
        out.putdata([z if x != z and y == x else y for x, z, y in zip(px(base), px(f), px(cur))])
        return out

    def put_frame(self, n, im):
        """鄺玲玲版的圖分左右（名稱_左、名稱_右），名字換成程式裡用的；Orm喵的圖名照用"""
        if not LING:
            self.frames[n] = im
            return
        n, _, side = n.partition("_")
        (self.frames_r if side == "右" else self.frames)[pet_ling.ALIAS.get(n, n)] = im

    def wear_list(self):
        """目前可以穿的衣服：(編號, 中文名, 日期, 場合, 英文名, 英文場合)，第一個是預設（編號 0）"""
        pts = (self.cfg.get("bond") or {}).get("pts") or 0      # 一開機讀圖時親密度可能還沒整理好
        lv = self.bond_level(float(pts) if isinstance(pts, (int, float)) else 0)
        return [(0,) + WEAR_DEFAULT] + WEARS[:wear_count(lv)]

    def apply_wear(self):
        """穿上選的那套：用 wear/o編號.png 蓋掉預設的動作圖；圖不見了或還沒解鎖就穿預設"""
        wid = int(self.cfg.get("wear") or 0)
        if not wid:
            return
        if wid not in [w[0] for w in self.wear_list()]:
            self.cfg["wear"] = 0
            return
        try:
            sheet = Image.open(os.path.join(WEAR_DIR, WEAR_FILE % wid)).convert("RGBA")
        except Exception:
            self.cfg["wear"] = 0
            return
        for i, n in enumerate(WEAR_FRAMES):
            x, y = i % WEAR_COLS * 96, i // WEAR_COLS * 96
            self.put_frame(n, sheet.crop((x, y, x + 96, y + 96)))

    def set_wear(self, wid):
        self.cfg["wear"] = wid
        self.load_frames()
        self.cache.clear()
        self.cur = None
        self.save()

    def look(self):
        """現在面向哪邊：走路時一定朝著走的方向；停下來時照使用者選的（選「隨意」就有時正對前面、有時維持最後走的方向）；0＝正面"""
        g = self.guest
        if g and g["phase"] in ("stay", "bye") and self.state not in ("walk", "drag"):
            return g["side"]                # 玲玲在旁邊：看著她
        if self.state == "walk":
            return self.face
        return {"left": -1, "right": 1, "front": 0}.get(self.cfg.get("face"), 0 if self.front else self.face)      # 0＝正對前面

    def set_face(self, v):
        self.cfg["face"] = v
        if v in ("left", "right", "front"):
            # 選了左／右就馬上轉過去（2026-11-22 使用者反映：她正在走路時選了沒反應，因為走路一定朝走的方向）
            self.face = {"left": -1, "right": 1}.get(v, self.face)
            if self.state == "sleep":
                self.hush()
            if self.state in ("walk", "idle", "sleep") and not self.is_sitting():
                self.state = "happy"                  # 停下來、開心地轉身一下，看得出來有反應
                self.until = time.time() + 1.2
        self.save()
        self.say({"left": "好，我面向左邊", "right": "好，我面向右邊", "front": "好，我看著你", "auto": "好，我自己決定"}[v], 2.5)

    def frame(self, name):
        face = self.look()
        if face == 0 and name not in self.frames_f:     # 走路、打球、背面沒有正面的圖
            face = self.face
        key = (name, face, self.scale)
        if key in self.cache:
            return self.cache[key]
        own = self.frames_r.get(name) if face == 1 else self.front_frame(name) if face == 0 else None      # 有自己的朝右圖（鄺玲玲的痣不能換邊）就不翻
        im = own or self.frames.get(name, self.src)
        # 透明度只留全透明／不透明，避免邊緣出現桃紅色
        im = im.copy()
        im.putalpha(im.getchannel("A").point(lambda a: 255 if a >= 128 else 0))
        if face == 1 and own is None:
            im = mirror_frame(im)
        # 腳底一律對齊視窗下緣：趴著、踢腳的圖比站著低 1~2 格，整張往上移，最下面那條線才不會被切掉（2026-12-25）
        box = im.getchannel("A").getbbox()
        low = max(0, box[3] - CROP[3]) if box else 0
        im = im.crop((CROP[0], CROP[1] + low, CROP[2], CROP[3] + low))
        im = im.resize((im.width * self.scale, im.height * self.scale), Image.NEAREST)
        bg = Image.new("RGBA", im.size, KEY_FILL)
        bg.alpha_composite(im)
        ph = clear_photo(bg)
        self.cache[key] = ph
        return ph

    def show(self, name):
        self.shown = name
        ph = self.frame(name)
        if ph is not self.cur:
            self.cur = ph
            self.label.config(image=ph)

    def place(self):
        self.root.geometry("%dx%d+%d+%d" % (self.w, self.h, int(self.x), int(self.y)))
        if self.pomo:
            self.place_chip()
        if self.bub_shown:
            self.place_bubble()

    def chip_height(self):
        return self.pchip_card.winfo_reqheight() + 2 if self.pomo else 0

    def place_chip(self):
        cw = self.pchip_card.winfo_reqwidth()
        l, t, r, b = work_area()
        cx = min(max(int(self.x + self.w / 2 - cw / 2), l + 2), r - cw - 2)
        self.pchip.geometry("+%d+%d" % (cx, max(int(self.y + HEAD_GAP * self.scale - self.chip_height()), t + 2)))

    def bubble_mode(self):
        v = self.cfg.get("bubble")
        return v if v in ("pink", "sky") and self.has(v) else "cream"

    def paint_bubble(self):
        """對話泡泡換成選的顏色；顏色沒變就不用重畫"""
        v = self.bubble_mode()
        if v == self.bub_color:
            return
        self.bub_color, rgb, edge = v, BUB_RGB[v], BUB_EDGE[v]
        self.bub_card.config(bg="#%02x%02x%02x" % edge)
        for w in (self.bub_inner, self.bub_icon, self.bub_label, self.bub_patch):
            w.config(bg="#%02x%02x%02x" % rgb)
        tail = Image.new("RGBA", (6, 5), KEY_FILL)
        for y, row in enumerate(("DCCCCD", ".DCCCD", "..DCCD", "...DCD", "....DD")):
            for x, ch in enumerate(row):
                if ch != ".":
                    tail.putpixel((x, y), (edge if ch == "D" else rgb) + (255,))
        tail = tail.resize((18, 15), Image.NEAREST)
        self.bub_tail = clear_photo(tail)
        self.bub_tail_lbl.config(image=self.bub_tail)

    def set_bubble(self, v):
        self.cfg["bubble"] = v
        self.save()
        if self.state == "sleep":
            self.hush()
            self.go_idle()
        self.say({"cream": "換回原本的顏色了", "pink": "粉紅色的，好看嗎？", "sky": "天藍色的，好看嗎？"}[v], 3)

    def place_bubble(self):
        self.paint_bubble()
        bw = self.bub_card.winfo_reqwidth()
        bh = self.bub_card.winfo_reqheight() + 15
        l, t, r, b = work_area()
        bx = int(self.x + self.w / 2 - bw / 2)      # 泡泡放在娃娃正上方；尾巴歪一邊就好，不用對準頭（使用者要求）
        bx = min(max(bx, l + 2), r - bw - 2)
        by = max(int(self.y + HEAD_GAP * self.scale - bh - 2 - self.chip_height()), t + 2)    # 番茄鐘牌子在的時候，泡泡疊在它上面
        self.bub.geometry("+%d+%d" % (bx, by))

    def say(self, text, secs=3.0, icon=None):
        text = T(text)
        if LANG == "en":
            text = text.replace(DEFAULT_NAME, DEFAULT_NAME_EN)     # 英文版說話時，Orm喵 一律叫 Orm Meow（使用者 2026-11-22 要求）
        if icon is None:
            icon = "drop" if ("喝" in text or "water" in text.lower()) else "heart"
        self.bub_icon.config(image=self.bub_icons[icon])
        self.bub_label.config(text=text)
        self.bub.update_idletasks()
        self.bub_until = time.time() + secs
        self.bub_shown = True
        self.place_bubble()
        self.bub.deiconify()
        self.bub.lift()

    def hush(self):
        if self.bub_shown:
            self.bub_shown = False
            self.bub.withdraw()

    # ---------- 行為 ----------
    def roam_mode(self):
        """活動範圍：stay 待在原地／bottom 螢幕底部左右走／screen 整個螢幕到處晃（舊設定只有「到處走動」開關，會自動轉換）"""
        m = self.cfg.get("roam")
        if m in ("stay", "bottom", "screen"):
            return m
        return "bottom" if self.cfg.get("walk", True) else "stay"

    def floor(self):
        l, t, r, b = work_area()
        if self.roam_mode() == "screen":          # 全螢幕模式：停在哪裡，那裡就是它的「地面」
            return min(max(getattr(self, "rest_y", b - self.h), t), b - self.h)
        return b - self.h

    def jump(self, power=1.0):
        if self.state in ("drag", "air", "crouch"):
            return
        if self.state == "sleep":
            self.hush()
        self.state = "crouch"           # 先蹲一下蓄力再跳
        self.until = time.time() + 0.13
        self.jump_power = power

    def go_idle(self, lo=2.0, hi=7.0):
        if self.state != "idle" or random.random() < 0.4:      # 停下來時大多正對前面，偶爾看旁邊
            self.front = random.random() < 0.65
        self.state = "idle"
        self.sit_t0 = 0
        self.until = time.time() + random.uniform(lo, hi)

    def walk_done(self, lo=2.0, hi=7.0):
        """走到了：平常停一下；暴走時馬上再跑下一趟，連跑 3～5 趟才停久一點（要留時間讓人點得到她）"""
        if self.speed_mode() == "rush" and self.roam_mode() != "stay":
            self.rush_left -= 1
            lo, hi = (0.3, 0.9) if self.rush_left > 0 else (4, 7)
        self.go_idle(lo, hi)

    def go_sit(self, lo=20.0, hi=60.0):
        """坐下（醒著）：先蹲一下再坐，時間到了蹲一下站起來"""
        now = time.time()
        self.front = random.random() < 0.65
        self.state = "idle"
        self.read_until = 0
        self.sit_t0 = now
        self.sit_until = now + random.uniform(lo, hi)
        self.until = self.sit_until + SIT_MOVE

    def is_sitting(self):
        return self.state == "idle" and bool(self.sit_t0) and time.time() < self.sit_until

    def toggle_sit(self):
        if self.is_sitting():
            now = time.time()
            self.sit_until = now
            self.until = now + SIT_MOVE
        elif self.state in ("idle", "walk", "happy", "sleep"):
            if self.state == "sleep":
                self.hush()
            self.go_sit(300, 600)           # 從選單叫它坐下，就坐久一點

    def go_sleep(self):
        self.sleep_t0 = time.time() - (SIT_MOVE if self.is_sitting() else 0)      # 本來就坐著：不用再蹲一次
        self.state = "sleep"
        self.read_until = 0
        self.until = time.time() + random.uniform(40, 120)

    def wake(self, lo=2.0, hi=7.0):
        """睡醒：先蹲一下再站起來"""
        self.hush()
        self.go_idle(lo, hi)
        self.read_off = time.time() + SIT_MOVE

    def poke(self):
        """被點一下；短時間內點太多下，就轉過去鬧脾氣（回傳 True）。鬧脾氣的時候再點也不理你"""
        now = time.time()
        if now < self.sulk_until:
            return True
        self.pokes = [p for p in self.pokes if now - p < POKE_SECS] + [now]
        if len(self.pokes) < POKES or not self.on_floor() or self.guest or self.needy() or "背面站1" not in self.frames:
            return False
        self.pokes = []
        sat = self.is_sitting()
        self.go_idle(SULK_SECS, SULK_SECS)
        if sat:
            self.read_off = now + SIT_MOVE
        self.sulk_until = self.until
        self.say(random.choice(SULK_LINES), 2.5)
        return True

    def on_floor(self):
        return self.state in ("idle", "walk", "happy")

    def needy(self):
        """有任何一項（肚子餓、口渴、想玩）低於 CARE_LOW，而且有趴著的圖"""
        if not self.cfg.get("care", True) or "趴睡1" not in self.frames or "趴睡2" not in self.frames:
            return False
        st = self.cfg.get("stats") or {}
        return any(st.get(k, 100) < CARE_LOW for k in CARE)

    def can_read(self):
        return self.has("read") and all(n in self.frames for n in READ_FRAMES)

    def choose_next(self):
        up = self.state == "idle" and bool(self.sit_t0)      # 剛站起來：先站一下或走走，不要馬上又坐下去（會連蹲兩次）
        self.read_until = 0                 # 上一段讀書（如果有）到這裡結束
        if self.pomo_working():             # 專心的時候一直坐著陪你讀書，不走動也不睡覺（使用者 2026-12-02）
            self.go_idle(20, 40)
            return
        if self.needy():                    # 沒力氣，就一直趴著不走動，等你照顧
            self.go_idle(5, 10)
            return
        if self.guest:                      # 玲玲來了：不走開、不睡覺，站著或坐著陪她
            if self.guest["stand"]:         # 剛站起來，等一下要一起轉過去搖尾巴
                self.guest["stand"] = False
                self.go_idle(3, 5)
            elif self.guest_sync():         # 叫來的：偶爾帶她一起散步、坐下、跳一下、睡一下
                self.pair_next(up)
            elif not up and random.random() < 0.3:
                self.go_sit(15, 30)
            else:
                self.go_idle()
            return
        p = random.random()
        l, t, r, b = work_area()
        mode = self.roam_mode()
        rush = self.speed_mode() == "rush" and mode != "stay"
        if rush:                            # 暴走：連跑好幾趟才停下來喘一下，不睡覺（使用者 2026-12-26）
            if self.menu is not None:       # 選單開著就別跑掉
                self.go_idle(1, 2)
                return
            if self.rush_left <= 0:
                if p < 0.15 and not up:
                    self.go_sit(8, 14)
                    return
                self.rush_left = random.randint(3, 5)
            p = 0
        if up and p < 0.88 and (p >= 0.6 or mode == "stay"):
            p = 1
        if p < 0.6 and mode != "stay" and not self.pomo_working():   # 專心時不要走來走去
            if mode == "screen":
                # 一次只晃一小段（離現在的位置 900 像素內），而且盡量離滑鼠遠一點，不要擋在你要點的地方
                try:
                    px, py = self.root.winfo_pointerxy()
                except Exception:
                    px, py = -9999, -9999
                for _ in range(10):
                    far = 2 if rush else 1
                    tx = min(max(self.x + random.uniform(-900, 900) * far, l), r - self.w)
                    ty = min(max(self.y + random.uniform(-600, 600), t), b - self.h)
                    if rush and abs(tx - self.x) < 400:
                        continue
                    if abs(tx + self.w / 2 - px) > 300 or abs(ty + self.h / 2 - py) > 300:
                        break
                self.target, self.target_y = tx, ty
                if math.hypot(tx - self.x, ty - self.y) < 60:
                    self.go_idle()
                    return
                self.face = 1 if tx > self.x else -1
                self.state = "walk"
                return
            self.target = random.uniform(l, r - self.w)
            if rush:                        # 暴走：往比較空的那一邊衝遠一點
                room_l, room_r = self.x - l, r - self.w - self.x
                self.target = self.x + (random.uniform(.6, 1) * room_r if room_r >= room_l else -random.uniform(.6, 1) * room_l)
            if abs(self.target - self.x) < 60:
                self.go_idle()
                return
            self.face = 1 if self.target > self.x else -1
            self.state = "walk"
        elif p < 0.7:
            self.go_sleep()
        elif p < 0.82:
            self.go_sit()
        elif p < 0.88 and self.can_read():          # 平常偶爾也坐下來讀一會兒書（使用者 2026-12-02）
            self.go_idle()
            self.read_until = time.time() + random.uniform(60, 120)
            self.until = self.read_until + SIT_MOVE
        elif BACK and p < 0.95:                     # 轉過去，搖搖小尾巴再轉回來
            self.go_idle(4, 6.5)
            self.back_t0, self.back_until = time.time(), self.until
        else:
            self.go_idle()

    def tick(self):
        now = time.time()
        s = self.state
        if s != "drag":                     # 螢幕變小了（拔掉外接螢幕、改解析度）：把她拉回看得到的地方
            l, t, r, b = work_area()
            hi, lo_y = max(l, r - self.w), max(t, b - self.h)
            if not l <= self.x <= hi:
                self.x = min(max(self.x, l), hi)
                self.place()
            if s == "walk":
                self.target = min(max(self.target, l), hi)
                if self.roam_mode() == "screen":
                    self.target_y = min(max(self.target_y, t), lo_y)
        fl = self.floor()
        if s != "idle" or (self.guest and not self.guest["back"]) or now < self.shut_until:
            self.back_until = 0
        if self.sulk_until and (s != "idle" or self.guest):      # 被抓起來、餵東西吃：不鬧脾氣了
            self.sulk_until = 0
        if self.lie_t0 and s != "idle":
            self.lie_t0 = 0
        calm = 0.1 < now % 1.8 < 0.58        # 站著、坐著呼吸時身體比較高的那一下：眨眼和抖耳朵的圖是照這個高度畫的，這時候才開始，身體才不會跳一格
        if s == "drag":
            self.show("被抓%d" % (1 + int(now * 5) % 2))
        elif s == "crouch":
            self.show("跳1蓄力")
            if now > self.until:
                self.state = "air"
                self.vy = -4.2 * self.scale * self.jump_power
        elif s == "act":                    # 吃東西、喝水：照順序播完一輪動作，播完才道謝
            self.y = fl
            seq, t0, thanks, icon = self.act
            left, i = now - t0, 0
            while i < len(seq) and left >= seq[i][1]:      # 每一格停的時間不一樣
                left -= seq[i][1]
                i += 1
            self.show("跳1蓄力" if now < t0 else seq[min(i, len(seq) - 1)][0])      # 本來坐著、趴著：先站起來
            self.place()
            if i >= len(seq):
                self.state = "happy"
                self.until = now + 1.2
                self.say(thanks, 3, icon=icon)
        elif s == "happy":
            self.y = fl
            self.show("開心%d" % (1 + int(now * 4) % 2))
            self.place()
            if now > self.until:
                if self.cheer > 0:
                    self.jump()
                else:
                    self.go_idle()
        elif s == "air":
            self.vy += 0.55 * self.scale
            self.y += self.vy
            if self.y >= fl:
                self.y = fl
                self.land_until = now + 0.16
                if self.cheer > 0:                  # 番茄鐘完成的連跳：落地開心一下再跳
                    self.cheer -= 1
                    self.state = "happy"
                    self.until = now + (1.8 if self.cheer == 0 else 0.35)
                else:
                    self.go_idle(1.5, 4)
            self.show("跳4下落" if self.vy > 0 and "跳4下落" in self.frames else "跳2騰空")
            self.place()
        elif s == "walk":
            rate = self.walk_rate()
            step = WALK_STEP * self.scale * rate
            if now - getattr(self, "walk_t", 0) > 0.5:      # 剛開始走：從兩腳靠攏那一張開始
                self.walked = 2 * WALK_STRIDE
            self.walk_t = now
            self.walked += WALK_STEP * rate
            if self.guest_sync():                           # 兩隻一起散步：一步的大小取中間，腳都不會滑
                step *= PAIR_STRIDE / WALK_STRIDE
            if self.roam_mode() == "screen":                # 斜著慢慢飄過去
                dx, dy = self.target - self.x, self.target_y - self.y
                dist = math.hypot(dx, dy)
                if dist <= step:
                    self.x, self.y = self.target, self.target_y
                    self.rest_y = self.y
                    self.walk_done(4, 12)                   # 到了就多停一下，不要一直在動
                else:
                    self.x += dx / dist * step
                    self.y += dy / dist * step
                    self.rest_y = self.y                    # 隨時記住位置，被點到停下來時才不會跳回原處
                    if abs(dx) > 2:
                        self.face = 1 if dx > 0 else -1
            else:
                self.x += self.face * step
                self.y = fl
                if (self.target - self.x) * self.face <= 0:
                    self.x = self.target
                    self.walk_done()
            nw = 8 if "走路8" in self.frames else 4
            w = 1 + int(self.walked / WALK_STRIDE * nw / 8) % nw
            if now > self.next_blink:            # 走路時偶爾眨眼
                self.blink_until = now + 0.24
                self.next_blink = now + random.uniform(2.0, 6.0)
            left = self.blink_until - now
            b = "走路%d眨眼%d" % (w, 2 if 0.07 < left < 0.17 else 1)
            if (BACK and self.roam_mode() == "screen" and self.state == "walk"
                    and self.y - self.target_y > 1.2 * abs(self.target - self.x)):      # 往上走：看到背面
                b, left = "背面走%d" % w, 1
            self.show(b if left > 0 and b in self.frames else "走路%d" % w)
            self.place()
        elif s == "sleep":
            self.y = fl
            c = now - self.sleep_t0
            if c < SIT_MOVE + 1.1:                  # 蹲下 → 坐好 → 眼睛慢慢閉起來
                self.show("跳1蓄力" if c < SIT_MOVE else "坐下1" if c < SIT_MOVE + 0.6 else "坐下眨眼1")
            else:
                k = int((c - SIT_MOVE - 1.1) / 0.7)     # 頭慢慢低下去，再慢慢抬起來
                self.show("睡覺%d" % ((1, 2, 3, 4, 3, 2)[k % 6] if "睡覺4" in self.frames else 1 + k % 2))
                self.bub_label.config(text=("z", "z Z", "z Z z")[int(now / 0.9) % 3])
                self.bub_icon.config(image=self.bub_icons["moon"])
                if not self.bub_shown:
                    self.say("z", 9e9, icon="moon")
                self.bub_until = now + 1
            self.place()
            if now > self.until:
                self.wake()
        else:  # idle
            if abs(self.y - fl) > 1:
                self.y = fl
                self.place()
            if now > self.next_blink and calm:
                self.blink_until = now + 0.24
                self.next_blink = now + random.uniform(2.0, 6.0)
            if now > self.next_ear and calm:
                self.ear_until = now + 0.3
                self.next_ear = now + random.uniform(5.0, 12.0)
            left = self.blink_until - now
            reading = (self.pomo_working() or now < self.read_until) and self.can_read()
            if reading and not self.read_t0:
                self.read_t0 = now
            elif not reading and self.read_t0:
                self.read_t0 = 0
                self.read_off = 0 if BAKE else now + SIT_MOVE
            if reading and BAKE:                    # 鄺玲玲版：站著做點心陪你
                self.show("跳1蓄力" if self.sit_t0 and now < self.read_t0 + SIT_MOVE else "做點心3" if now < self.shut_until else BAKE(now))
            elif reading:                           # 專心的時候戴眼鏡坐著陪你讀書（使用者 2026-12-02）
                if now < self.read_t0 + SIT_MOVE and not self.sit_t0:
                    self.show("跳1蓄力")
                elif now < self.shut_until:
                    self.show("讀書1")
                else:
                    self.show(read_frame(now))
            elif now < self.read_off and not self.sit_t0:
                self.show("跳1蓄力")
            elif self.sit_t0:
                if now < self.sit_t0 + SIT_MOVE or now >= self.sit_until:
                    self.show("跳1蓄力")            # 坐下、站起來的中間蹲一下
                elif now < self.shut_until:
                    self.show("坐下眨眼2")
                elif left > 0:
                    self.show("坐下眨眼2" if 0.07 < left < 0.17 else "坐下眨眼1")
                elif now < self.ear_until:
                    self.show("坐下3")
                else:
                    self.show("坐下%d" % (1 + int(now / 0.9) % 2))
            elif now < self.land_until:
                self.show("跳3落地")
            elif self.needy():                      # 肚子餓、口渴、想玩的時候趴在地上（使用者 2026-12-01）
                self.lie_t0 = self.lie_t0 or now
                self.show("跳1蓄力" if now < self.lie_t0 + SIT_MOVE else "趴睡%d" % (1 + int(now / 0.7) % 2))      # 先蹲一下再趴下
            elif self.lie_t0:                       # 有力氣了：蹲一下再站起來
                self.lie_t0, self.read_off = 0, now + SIT_MOVE
                self.show("跳1蓄力")
            elif now < self.sulk_until:             # 鬧脾氣：背對你，不搖尾巴
                self.show("背面站%d" % (1 + int(now / 0.9) % 2))
            elif now < self.back_until:
                self.show(BACK(now, self.back_t0))
            elif now < self.shut_until:
                self.show("眨眼2")
            elif left > 0:
                self.show("眨眼2" if 0.07 < left < 0.17 else "眨眼1")
            elif now < self.ear_until:
                self.show("發呆3")
            else:
                self.show("發呆%d" % (1 + int(now / 0.9) % 2))
            if self.sulk_until and now >= self.sulk_until:      # 氣消了，轉回來
                self.sulk_until = 0
                self.say(random.choice(SULK_DONE), 2.5)
                self.state = "happy"
                self.until = now + 1.4
            elif now > self.until:
                self.choose_next()

        if self.bub_shown and now > self.bub_until:
            self.hush()

        # 選單開著時，在選單以外的地方按滑鼠就收起來
        if self.menu is not None and not self.selftest and now - self.menu_t > 0.3:
            if mouse_down():
                try:
                    px, py = self.root.winfo_pointerxy()
                    m = self.menu
                    mx, my = m.winfo_rootx(), m.winfo_rooty()
                    if not (mx <= px < mx + m.winfo_width() and my <= py < my + m.winfo_height()):
                        self.close_menu()
                except Exception:
                    self.close_menu()

        self.care_tick(now)
        self.pomo_tick(now)

        self.remind_tick(now)
        self.todo_tick(now)
        self.bond_tick(now)
        self.guest_tick(now)

        if now - self.last_top > 5:
            self.last_top = now
            self.root.attributes("-topmost", True)
            if self.guest:
                self.gw.attributes("-topmost", True)
        self.root.after(TICK, self.tick)

    # ---------- 養成：肚子餓、口渴、想玩 ----------
    def care_init(self):
        now = time.time()
        st = self.cfg.get("stats")
        if not isinstance(st, dict):
            st = {}
        last = self.cfg.get("care_t")
        away = max(0.0, now - last) if isinstance(last, (int, float)) else 0.0
        for k, c in CARE.items():
            v = st.get(k)
            v = float(v) if isinstance(v, (int, float)) else 80.0
            if self.cfg.get("care", True):      # 沒開著的這段時間也會掉，但有下限
                v = max(min(v, CARE_OFFLINE_FLOOR), v - c["per_hour"] * away / 3600)
            st[k] = min(100.0, max(0.0, v))
        self.cfg["stats"] = st
        self.cfg.setdefault("care", True)
        self.care_t = now
        self.care_save_t = now
        self.care_ask_t = now + 90           # 剛出現先不要馬上討東西

    def care_tick(self, now):
        if not self.cfg.get("care", True):
            self.care_t = now
            return
        dt = now - self.care_t
        if dt < 5:
            return
        self.care_t = now
        st = self.cfg["stats"]
        for k, c in CARE.items():
            st[k] = max(0.0, st[k] - c["per_hour"] * dt / 3600)
        if now - self.care_save_t > 120 and not self.selftest:
            self.care_save_t = now
            self.save()
        if (now > self.care_ask_t and self.state in ("idle", "walk") and self.menu is None
                and not self.bub_shown and not self.pomo_working()):     # 專心的時候不討東西
            low = [k for k in CARE if st[k] < CARE_LOW]
            if low:
                k = min(low, key=lambda n: st[n])          # 最缺的那一項先講
                self.say(random.choice(CARE[k]["ask"]), 5, icon=CARE[k]["icon"])
                self.care_ask_t = now + random.uniform(240, 420)   # 4～7 分鐘才會再講一次，不會一直吵

    def care_do(self, k):
        c, st = CARE[k], self.cfg["stats"]
        self.front = True                                   # 餵她、陪她玩：正對你
        down = self.state == "sleep" or self.is_sitting() or self.lie_t0 or self.read_t0      # 坐著、趴著：先站起來再吃
        if self.state == "sleep":
            self.hush()
            self.go_idle(3, 6)
        # 餵食、喝水、玩球不管數值多少都可以按，一定會演動作（數值滿了就停在 100）
        if st[k] < BOND_NEED:                               # 真的需要的時候照顧她，才加親密度
            self.bond_add("care")
        st[k] = min(100.0, st[k] + c["gain"])
        self.care_ask_t = time.time() + 240
        if not self.selftest:
            self.save()
        thanks = random.choice(c["thanks"])
        seq = CARE_ACTIONS.get(k)
        if seq and all(n in self.frames for n, _s in seq) and self.state in ("idle", "walk", "happy", "act"):
            self.hush()                                     # 有專屬動作（吃東西、喝水、玩球）：先演完再道謝
            self.act = (seq, time.time() + (SIT_MOVE if down else 0), thanks, c["icon"])
            self.state = "act"
            return
        self.say(thanks, 3, icon=c["icon"])
        if k == "play":
            self.jump()
        elif self.state in ("idle", "walk", "happy"):
            self.state = "happy"
            self.until = time.time() + 1.6

    def set_care(self):
        self.cfg["care"] = bool(self.v_care.get())
        self.care_t = time.time()
        self.care_ask_t = self.care_t + 240
        self.save()
        self.say("好，餓了渴了想玩，我會跟你說" if self.cfg["care"] else "好，我自己照顧自己喔", 3.5)

    # ---------- 親密度 ----------
    def bond_init(self):
        b = self.cfg.get("bond")
        if not isinstance(b, dict):
            b = {}
        pts = b.get("pts")
        b["pts"] = float(pts) if isinstance(pts, (int, float)) and pts >= 0 else 0.0
        b.setdefault("today", 0)
        b.setdefault("day", "")
        self.cfg["bond"] = b
        self.bond_pending = None             # 升級了但還沒機會講（例如正在吃東西）
        self.bond_add("visit")               # 每天第一次見面（同一天重開不會重複加）

    def bond_level(self, pts=None):
        pts = self.cfg["bond"]["pts"] if pts is None else pts
        lv = 1
        while bond_need(lv + 1) <= pts:
            lv += 1
        return lv

    def bond_add(self, kind):
        b = self.cfg["bond"]
        today = time.strftime("%Y-%m-%d")
        if b.get("day") != today:
            b["day"], b["today"], b["visited"] = today, 0, False
        if kind == "visit":
            if b.get("visited"):
                return
            b["visited"] = True
        gain = min(BOND_GAIN[kind], max(0, BOND_DAY_CAP - b["today"]))
        if gain <= 0:
            return
        before = self.bond_level()
        b["pts"] += gain
        b["today"] += gain
        if self.bond_level() > before:
            self.bond_pending = self.bond_level()
        if not self.selftest:
            self.save()

    def bond_lines(self):
        lv = self.bond_level()
        return [s for n, ls in BOND_LINES.items() if n <= lv for s in ls]

    def bond_tick(self, now):
        """升級了：等她有空（沒在吃東西、沒在說話）再開心地宣布"""
        lv = self.bond_pending
        if not lv or self.state not in ("idle", "walk", "happy") or self.bub_shown or self.menu is not None:
            return
        self.bond_pending = None
        if self.is_sitting():
            self.go_idle()
        self.say(T("升到 Lv%d 了！") % lv, 3)     # 不提解鎖、驚喜（使用者要求）
        self.state = "happy"
        self.until = now + 2.5

    def bond_say(self):
        """按選單上的親密度：說目前的等級，還差多少升級"""
        b, lv = self.cfg["bond"], self.bond_level()
        if self.state == "sleep":
            self.hush()
            self.go_idle()
        text = T("Lv%d，再 %d 點升級") % (lv, bond_need(lv + 1) - int(b["pts"]))
        tip = T("今天已經加滿 %d 點了，明天再來" if b["today"] >= BOND_DAY_CAP else "今天已經加了 %d 點") % b["today"] if b.get("day") == time.strftime("%Y-%m-%d") and b["today"] else \
            "照顧我、專心、完成待辦都會加親密度"
        self.say_seq([text, tip], 3.2)

    # ---------- 鄺玲玲：Lv10 偶爾來、Lv20 叫得來、Lv30 情書（2026-12-20） ----------
    # 有些玩家只喜歡 Orm，不想看到鄺玲玲（使用者 2026-12-20）：總開關預設開，玩家可以自己關；關著的時候
    # 她不會來，選單和提醒也不會提到她，只有「系統設定」裡看得到這個開關（「說說話」的台詞不動，玩家自己改）。以後跟她有關的新功能都要先過 ling_on()
    def ling_on(self):
        return (self.cfg.get("ling") or {}).get("on") is not False

    def has(self, key):
        """這個等級解鎖了沒（這一版還沒開放的一律當作沒有）"""
        return min(self.bond_level(), OPEN_LV) >= SPECIAL[key]

    def unlocked(self, key):
        return self.ling_on() and self.has(key) and all((n + "_左") in self.ling_src for n in ("站1", "站2", "走路8"))

    def ling_init(self):
        now = time.time()
        if not hasattr(self, "ling_src"):
            self.ling_src, self.gw, self.letter_draft = {}, None, ""
            d = os.path.join(RES, "guest")        # 有熊耳朵和尾巴的她（鄺玲玲版/產生來玩的她.py）
            if LING:                              # 鄺玲玲版：來玩的是Orm喵，用她自己的圖
                self.ling_src = pet_ling.guest_images(os.path.join(RES, "frames"), mirror_frame)
            for fn in (os.listdir(d) if os.path.isdir(d) and not LING else ()):
                if fn.lower().endswith(".png"):
                    try:
                        self.ling_src[os.path.splitext(fn)[0]] = Image.open(os.path.join(d, fn)).convert("RGBA")
                    except Exception:
                        pass
        self.guest_close()
        self.send_t = 0                       # 信寫好了、等玲玲來拿的時間
        self.guest_check = 0
        self.cfg.setdefault("letters", [])
        g = self.cfg.setdefault("ling", {})
        # 沒開著的時候就該來了：打開之後過一會兒再來；時間怪怪的（換電腦、改時鐘）也拉回正常範圍
        if g.get("visit"):
            g["visit"] = min(max(g["visit"], now + random.uniform(600, 1500)), now + VISIT_EVERY[1])
        if g.get("reply"):
            g["reply"] = min(max(g["reply"], now + random.uniform(60, 180)), now + REPLY_AFTER[1])

    def guest_name(self):
        """來玩的那隻叫什麼名字：玩家取過就用玩家取的（2026-12-30 使用者：開放玩家自行改名）"""
        return self.cfg["ling"].get("name") or T(GUEST_TEXT["name"])

    def ling_call(self, text):
        """把 {玲} 換成Orm喵叫她的名字、{Orm} 換成她叫Orm喵的名字；不會連續兩次叫一樣的，一問一答也不會用同一個"""
        raw, text, mine = text, T(text), (self.cfg.get("name") or "").strip()
        for token, names, own in ((GUEST_TOKEN, LING_NAMES, self.cfg["ling"].get("name")), (HOST_TOKEN, HOST_NAMES, mine if mine != DEFAULT_NAME else "")):
            if token not in text:
                continue
            if not own:                              # 玩家取過名字就都叫那個名字
                used = (getattr(self, "ling_nick", None), getattr(self, "host_nick", None))
                # Teerak（親愛的）是拿來喊人的：只用在句子開頭直接喊對方，「我想Teerak了」「Teerak的信」、跟玩家提到她都不順（使用者 2026-12-31）
                calls = raw != GUEST_TEXT["on"] and re.search("(^|，|那)" + re.escape(token) + "(?!的)", raw)
                nick = random.choice([n for n in names if n not in used and (calls or n != "Teerak")])
                setattr(self, "ling_nick" if token == GUEST_TOKEN else "host_nick", nick)
                own = T(nick)
            text = text.replace(token, own)
        return text

    def ling_frame(self, name, face):
        key = ("ling", name, face, self.scale)
        if key not in self.cache:
            im = self.ling_src.get("%s_%s" % (name, "右" if face == 1 else "左")) or self.ling_src.get(name) or self.ling_src["站1_左"]
            im = im.resize((im.width * self.scale, im.height * self.scale), Image.NEAREST)
            bg = Image.new("RGBA", im.size, KEY_FILL)
            bg.alpha_composite(im)
            self.cache[key] = clear_photo(bg)
        return self.cache[key]

    def guest_windows(self):
        """玲玲自己的小視窗，和她頭上的小牌子（說話、拿著信）"""
        if self.gw is not None:
            return
        BG, EDGE, FG = "#%02x%02x%02x" % BUB_RGB["cream"], MENU_COLORS[1], MENU_COLORS[2]      # 說話的框跟Orm喵的一樣：咖啡框、白底
        self.gw = tk.Toplevel(self.root)
        self.gw.withdraw()
        borderless(self.gw)
        self.gw.attributes("-topmost", True)
        see_through(self.gw)
        self.g_label = ClearLabel(self.gw, bg=KEY, bd=0, highlightthickness=0, cursor="hand2")
        self.g_label.pack()
        self.g_label.bind("<ButtonRelease-1>", self.guest_click)
        for b in ("<Button-3>",) + (("<Button-2>", "<Control-Button-1>") if IS_MAC else ()):
            self.g_label.bind(b, self.on_menu)
        self.gc = tk.Toplevel(self.root)
        self.gc.withdraw()
        borderless(self.gc)
        self.gc.attributes("-topmost", True)
        see_through(self.gc)
        card = self.g_card = tk.Frame(self.gc, bg=EDGE)
        card.pack()
        inner = tk.Frame(card, bg=BG)
        inner.pack(padx=3, pady=3)
        self.g_icon = tk.Label(inner, image=self.bub_icons["heart"], bg=BG, bd=0)
        self.g_icon.pack(side="left", padx=8, pady=5)
        self.g_text = tk.Label(inner, text="", bg=BG, fg=FG, font=(UI_FONT, 11, "bold"), pady=4)
        for rx, ry, anchor in ((0, 0, "nw"), (1, 0, "ne"), (0, 1, "sw"), (1, 1, "se")):
            tk.Frame(card, bg=KEY, width=3, height=3).place(relx=rx, rely=ry, anchor=anchor)

    def guest_close(self):
        self.guest = None
        if self.gw is not None:
            self.gw.withdraw()
            self.gc.withdraw()

    def guest_start(self, why):
        """從離Orm喵比較近的那一邊走進來。why：visit 自己來／call 被叫來／pickup 來拿信／deliver 送回信來"""
        self.guest_windows()
        l, t, r, b = work_area()
        mid = self.x + self.w / 2
        side = 1 if r - mid < mid - l else -1
        now = time.time()
        self.guest = {"why": why, "phase": "in", "side": side, "face": -side, "x": float(r if side == 1 else l - self.w),
                      "y": float(self.floor()), "until": 0, "smile": 0, "plan": [], "say": None, "walk": True,
                      "chat": 0, "blink": now + 3, "img": None, "card": None, "back": None, "turn": 0, "stand": False}
        if self.state == "sleep":
            self.hush()
            self.go_idle(3, 6)
        elif self.state == "walk":
            self.go_idle()
        self.gw.geometry("%dx%d+%d+%d" % (self.w, self.h, int(self.guest["x"]), int(self.guest["y"])))
        self.gw.deiconify()

    def guest_spot(self):
        """玲玲要站的位置：Orm喵旁邊；那一邊沒有位置就換另一邊"""
        g = self.guest
        l, t, r, b = work_area()
        m, gap = PAD * self.scale, GUEST_GAP * self.scale
        fits = lambda s: l - m <= self.x + s * gap <= r - self.w + m
        if not fits(g["side"]) and fits(-g["side"]):
            g["side"] = -g["side"]
        return self.x + g["side"] * gap, float(self.floor())

    def guest_talk(self, kind, delay=0.0):
        """玲玲先說，Orm喵再回"""
        g, now = self.guest, time.time()
        pairs = [p for p in LING_TALK[kind] if p != g.get("last")] or LING_TALK[kind]
        a, b = g["last"] = random.choice(pairs)
        g["plan"] = [(now + delay, "ling", a), (now + delay + 2.8, "orm", b)]
        g["chat"] = now + random.uniform(18, 32)

    def guest_arrive(self, now):
        g = self.guest
        g["phase"], g["smile"] = "stay", now + 3
        lo, hi = {"visit": (50, 80), "call": (180, 300), "pickup": (7, 7), "deliver": (60, 60)}[g["why"]]
        g["until"] = now + random.uniform(lo, hi)
        g["turn"] = now + random.uniform(9, 14)
        g["since"] = now
        if self.state == "sleep" and g["why"] == "call":              # 走過來時你家這隻睡著了：不吵她，坐下來一起睡
            g["smile"], g["chat"] = 0, now + 20
            return
        tired = self.needy() and g["why"] in ("visit", "call")
        self.guest_talk("tired" if tired else {"visit": "hello"}.get(g["why"], g["why"]), 0.3)
        if self.state in ("idle", "walk") and not self.is_sitting() and not self.needy() and not self.pomo_working():
            self.state, self.until = "happy", now + 2.5

    def guest_leave(self, quiet=False):
        """說再見再走；quiet＝不說話直接走（還沒走到、拿了信、Orm喵睡著了）"""
        g = self.guest
        if not g or g["phase"] in ("bye", "out"):
            return
        g["plan"], g["until"] = [], time.time() + 5.6
        if quiet or g["phase"] == "in" or g["why"] == "pickup" or self.state == "sleep":
            g["phase"] = "out"
        else:
            g["phase"] = "bye"
            self.guest_talk("bye")

    def guest_turn_round(self, now):
        """來玩的時候偶爾轉過去搖尾巴；你家這隻剛好站著沒事，就兩隻一起轉（2026-12-30 使用者：玲玲要看得到尾巴）"""
        g = self.guest
        busy = g["plan"] or g["say"] or g["walk"] or g["phase"] != "stay" or self.state in ("drag", "air", "crouch", "act")
        if g["back"]:
            if busy or now > g["back"][1]:
                g["back"] = None
            return
        if busy or now < g["turn"] or "背面站1" not in self.ling_src:
            return
        if self.bub_shown or self.menu is not None or self.pomo_working() or self.letter_unread() is not None or g["why"] == "pickup":
            g["turn"] = now + 3
            return
        if self.is_sitting() and self.sit_until - self.sit_t0 < 70 and now > self.read_until and not self.needy():
            self.sit_until = now                  # 自己坐下的：先站起來再一起轉（從選單叫她坐的會坐很久，不打擾）
            self.until = now + SIT_MOVE
            g["stand"], g["turn"] = True, now + SIT_MOVE + 0.7
            return
        if self.state == "idle" and self.sit_t0 and not self.is_sitting():      # 正好在站起來：等她站好再一起轉
            g["stand"], g["turn"] = True, now + SIT_MOVE + 0.5
            return
        if self.guest_sync() and (self.state != "idle" or self.sit_t0 or self.lie_t0 or self.needy() or now < self.read_until or now < self.shut_until):
            g["turn"] = now + 2                   # 叫來的：等這隻也能轉的時候再一起轉
            return
        end = now + random.uniform(4.2, 5.4)
        g["back"], g["turn"] = (now, end), end + random.uniform(22, 38)
        g["chat"], g["until"] = max(g["chat"], end + 2), max(g["until"], end + 1.5)
        if (self.state == "idle" and not self.sit_t0 and not self.lie_t0 and not self.needy() and now > self.read_until
                and now > self.shut_until and BACK and "背面站1" in self.frames):
            self.back_t0, self.back_until, self.until = now, end, max(self.until, end)

    def guest_due(self, now):
        """沒有客人的時候，每兩秒看一次：該來拿信、送回信、還是來玩"""
        if now < self.guest_check:
            return
        self.guest_check = now + 2
        if not self.ling_on():
            return
        if self.send_t and now > self.send_t and self.state not in ("drag", "air", "crouch", "act"):
            self.send_t = 0
            self.guest_start("pickup")
            return
        g = self.cfg["ling"]
        free = (self.state in ("idle", "walk", "happy") and not self.bub_shown and self.menu is None
                and not self.pomo_working() and not self.send_t and not self.bond_pending)
        if not free:
            return
        if g.get("reply") and now > g["reply"] and self.unlocked("letter"):
            g["reply"] = 0
            self.letter_add("ling", self.letter_pick())
            self.guest_start("deliver")
        elif self.unlocked("visit"):
            if not g.get("visit"):
                g["visit"] = now + random.uniform(600, 1800)          # 剛到等級：過一會兒就第一次來
                self.save()
            elif now > g["visit"]:                                # 餓了趴著也會來，不然沒空照顧時就永遠等不到她
                g["visit"] = now + random.uniform(*VISIT_EVERY)
                self.save()
                self.guest_start("visit")

    # ---------- 動作同步（2026-12-31 使用者）：從選單叫來的那隻，會跟著這隻一起走路、坐下、吃喝、跳、睡覺 ----------
    def guest_sync(self):
        g = self.guest
        return bool(g and g["why"] == "call" and g["phase"] == "stay")

    def pair_clamp(self, tx):
        """一起走路時，目的地要留位置給旁邊那隻，才不會走到一半換邊"""
        l, t, r, b = work_area()
        m, gap = PAD * self.scale, GUEST_GAP * self.scale
        return min(tx, max(l, r - self.w + m - gap)) if self.guest["side"] == 1 else max(tx, min(r - self.w, l - m + gap))

    def pair_next(self, up):
        """她在旁邊的時候，下一個動作做什麼"""
        g, now = self.guest, time.time()
        if g["plan"] or g["say"] or self.bub_shown or self.menu is not None or now > g["until"]:      # 先把話說完
            self.go_idle(1.5, 3)
            return
        if up:                                                        # 剛站起來：兩隻都站好了再做下一件事
            self.go_idle(1, 2.5)
            return
        p, rush = random.random(), self.speed_mode() == "rush"
        if p < (0.65 if rush else 0.35) and self.roam_mode() != "stay" and self.pair_walk(3 if rush else 1):
            return
        if p < 0.6:
            self.go_sit(12, 25)
        elif 0.6 <= p < 0.66 and not rush and not g.get("nap") and now > g["since"] + 60:             # 一次來訪最多自己睡一次
            g["nap"] = True
            self.go_sleep()
            self.until = now + random.uniform(30, 50)
        elif 0.66 <= p < 0.74:
            self.jump(0.9)
        else:
            self.go_idle(2, 6)

    def pair_walk(self, far):
        """一起散步一小段；沒有位置就回傳 False"""
        l, t, r, b = work_area()
        try:
            px, py = self.root.winfo_pointerxy()
        except Exception:
            px, py = -9999, -9999
        free = self.roam_mode() == "screen"
        for _ in range(12):
            tx = self.x + random.choice((-1, 1)) * random.uniform(60, 160) * self.scale * far
            tx = self.pair_clamp(min(max(tx, l), r - self.w))
            ty = min(max(self.y + random.uniform(-90, 90) * self.scale, t), b - self.h) if free else self.y
            if abs(tx - self.x) < 40 * self.scale:
                continue
            if free and abs(tx + self.w / 2 - px) < 300 and abs(ty + self.h / 2 - py) < 300:         # 不要走到滑鼠那裡擋住
                continue
            self.target, self.target_y = tx, ty
            self.face = 1 if tx > self.x else -1
            self.state = "walk"
            return True
        return False

    def guest_echo(self, now):
        """記下這隻現在的動作，回傳 PAIR_LAG 秒前的 (圖名, 離地多高)。站、笑、坐下由她自己呼吸和眨眼"""
        g, s, n = self.guest, self.state, getattr(self, "shown", "")
        g["hop"] = s == "crouch" or (s == "air" and g.get("hop", False))      # 只跟著跳，被放開掉下來不算
        q = g.setdefault("echo", collections.deque())
        name, high = "站", 0
        if s in ("crouch", "sleep", "act") and n.startswith(("跳1", "坐下", "睡覺") if s == "sleep" else ("跳1", "吃東西", "喝水")):
            name = n
        elif s == "air" and g["hop"]:
            name, high = n if n + "_左" in self.ling_src else "跳2騰空", max(0, self.floor() - self.y)
        elif s in ("act", "happy"):                                   # 這隻在玩球：她在旁邊看著笑
            name = "笑"
        elif s == "idle" and not self.needy() and not self.lie_t0:    # 餓了趴著的時候，她站著陪
            if n.startswith(("坐下", "讀書")):
                name = "坐下"
            elif n == "跳1蓄力":
                name = n
            elif n.startswith("跳") and q and q[-1][1].startswith("跳"):      # 剛落地
                name = "跳3落地"
        q.append((now, name, high))
        while len(q) > 1 and q[1][0] <= now - PAIR_LAG:
            q.popleft()
        return q[0][1:] if q[0][0] <= now - PAIR_LAG else ("站", 0)

    def guest_shift(self, name, now):
        """站著和坐著、睡著之間，中間蹲一下"""
        g = self.guest
        if name != "跳1蓄力":
            low = name.startswith(("坐下", "睡覺"))
            if low != g.get("low", False) and g.get("prev") != "跳1蓄力":
                g["rise"] = now + SIT_MOVE
            g["low"] = low
            if now < g.get("rise", 0):
                return "跳1蓄力"                                       # prev 不改：下一格才不會又重來
        g["prev"] = name
        return name

    def guest_tick(self, now):
        g = self.guest
        if not g:
            self.guest_due(now)
            return
        sync = self.guest_sync()
        if self.state == "sleep" and (g["why"] == "visit" or (g["why"] == "call" and g["phase"] == "bye")):
            self.guest_leave(quiet=True)                              # Orm喵睡著了：玲玲輕輕走掉
        if sync and self.state in ("act", "sleep", "walk") and (g["plan"] or g["say"]):      # 開始做動作了：話先不說
            g["plan"], g["say"], g["smile"] = [], None, 0
            g["chat"] = max(g["chat"], now + 6)
        if sync and self.state == "sleep":                            # 一起睡：醒來再待一下才走
            g["until"] = max(g["until"], now + 12)
        echo, high = self.guest_echo(now) if sync else ("", 0)
        pair = sync and self.state == "walk" and not g["walk"]
        # 走路
        l, t, r, b = work_area()
        if g["phase"] == "out":
            mid = g["x"] + self.w / 2
            g.setdefault("exit", 1 if r - mid < mid - l else -1)
            tx, ty = float(r if g["exit"] == 1 else l - self.w), g["y"]
        else:
            tx, ty = self.guest_spot()
        dx, dy = tx - g["x"], ty - g["y"]
        dist, step = math.hypot(dx, dy), GUEST_STEP * self.scale * self.walk_rate()
        near = (WALK_STEP * PAIR_STRIDE / WALK_STRIDE * self.walk_rate() + 1) * self.scale      # 一起走的時候一下最多移這麼多
        if pair and dist <= near + 8 * self.scale:
            k = min(1.0, near / dist) if dist else 1.0
            g["x"], g["y"] = g["x"] + dx * k, g["y"] + dy * k
        elif g["phase"] != "out" and self.state in ("drag", "air", "crouch"):
            g["walk"] = False                                         # Orm喵被抓著或在跳：等她站好再跟過去
        elif not g["walk"]:
            g["walk"] = g["phase"] in ("in", "out") or dist > 8 * self.scale
        if g["walk"]:
            if dist <= step:
                g["x"], g["y"], g["walk"] = tx, ty, False
                if g["phase"] == "out":
                    self.guest_close()
                    return
                if g["phase"] == "in":
                    self.guest_arrive(now)
            else:
                g["walked"] = g.get("walked", 0) + step / self.scale
                g["x"] += dx / dist * step
                g["y"] += dy / dist * step
                if abs(dx) > 2:
                    g["face"] = 1 if dx > 0 else -1
        # 說話、聊天、道別
        while g["plan"] and now >= g["plan"][0][0]:
            _t, who, text = g["plan"].pop(0)
            if who == "ling":
                if self.state != "sleep":
                    self.hush()
                g["say"] = (self.ling_call(text), now + 2.6)
                g["smile"] = now + 2.6
            elif self.state not in ("sleep", "act", "drag"):
                g["say"] = None
                self.say(self.ling_call(text), 2.8)
        if g["phase"] == "stay" and not g["walk"]:
            if sync and self.state not in ("idle", "happy"):          # 正在一起做動作：做完再說話、再走
                pass
            elif now > g["until"] and not g["plan"]:
                self.guest_leave()
            elif (now > g["chat"] and g["why"] in ("visit", "call") and not self.bub_shown
                  and not self.pomo_working() and self.state != "act"):
                self.guest_talk("chat")
        elif g["phase"] == "bye" and now > g["until"]:
            g["phase"] = "out"
        self.guest_turn_round(now)
        # 畫出來
        if not g["walk"]:
            g["face"] = self.face if pair else -g["side"]
        if now > g["blink"] + 0.24:
            g["blink"] = now + random.uniform(2, 6)
        left = g["blink"] + 0.24 - now
        if g["walk"]:
            name = "走路%d" % (1 + int(g.get("walked", 0) / GUEST_STRIDE) % 8)
        elif g["back"]:
            name = GUEST_BACK(now, g["back"][0])
        elif pair and self.shown.startswith(("走路", "背面走")):       # 一起走：跟這隻同一步
            name = self.shown.split("眨眼")[0]
            if name not in self.ling_src and name + "_左" not in self.ling_src:
                name = name.replace("背面走", "走路")
        elif echo == "坐下":
            name = "坐下眨眼%d" % (2 if 0.07 < left < 0.17 else 1) if 0 < left < 0.24 else "坐下%d" % (1 + int(now / 0.9) % 2)
        elif echo not in ("", "站", "笑"):
            name = echo
        elif now < g["smile"] or echo == "笑":
            name = "笑%d" % (1 + int(now * 2.5) % 2)
        elif 0 < left < 0.24:
            name = "眨眼%d" % (2 if 0.07 < left < 0.17 else 1)
        else:
            name = "站%d" % (1 + int(now / 0.9) % 2)
        if not g["walk"] and not pair:
            name = self.guest_shift(name, now)
        else:
            g["low"], g["prev"] = False, name
        im = self.ling_frame(name, g["face"])
        if im is not g["img"]:
            g["img"] = im
            self.g_label.config(image=im)
        self.gw.geometry("%dx%d+%d+%d" % (self.w, self.h, int(g["x"]), int(g["y"] - high)))
        self.guest_card(now)

    def guest_card(self, now):
        """頭上的小牌子：說話，或只有一封信（送信來、拿信走）"""
        g = self.guest
        if g["say"] and now > g["say"][1]:
            g["say"] = None
        letter = (g["why"] == "deliver" and self.letter_unread() is not None) or (g["why"] == "pickup" and g["phase"] == "out")
        want = None
        if g["say"]:
            want = g["say"][0]
        elif letter and (not self.bub_shown or self.state == "sleep" or g["phase"] == "out"):
            want = ""
        if want is None:
            if g["card"] is not None:
                self.gc.withdraw()
                g["card"] = None
            return
        new = (want, letter) != g["card"]
        if new:
            self.g_icon.config(image=self.bub_icons["letter" if letter else "heart"])
            self.g_text.pack_forget()
            if want:
                self.g_text.config(text=T(want))
                self.g_text.pack(side="left", padx=(0, 10))
            self.gc.update_idletasks()
        cw, ch = self.g_card.winfo_reqwidth(), self.g_card.winfo_reqheight()
        l, t, r, b = work_area()
        x = min(max(int(g["x"] + self.w / 2 - cw / 2), l + 2), r - cw - 2)
        self.gc.geometry("+%d+%d" % (x, max(int(g["y"] + GUEST_HEAD * self.scale - ch), t + 2)))
        if new:
            g["card"] = (want, letter)
            self.gc.deiconify()
            self.gc.lift()

    def guest_click(self, _e=None):
        g = self.guest
        self.close_menu()
        if self.letter_unread() is not None:
            self.letter_view(self.letter_unread())
        elif self.guest_sync() and self.state == "sleep":             # 兩隻在睡覺，點她：一起醒來
            self.wake(3, 6)
            self.say("嗯？醒了", 2.5)
        elif g and g["phase"] == "stay" and not g["plan"] and not (self.guest_sync() and self.state not in ("idle", "happy")):
            self.guest_talk("chat")

    def ling_flip(self):
        """系統設定的總開關「鄺玲玲」"""
        g = self.cfg["ling"]
        on = g["on"] = not self.ling_on()
        g["visit"] = time.time() + random.uniform(20, 60) if on else 0      # 打開後很快就會來一次
        if not on:
            self.send_t = 0
            self.guest_close()
            w = getattr(self, "letter_win", None)
            if w is not None and w.winfo_exists():
                w.destroy()
        self.save()
        self.say(self.ling_call(GUEST_TEXT["on"]) if on else GUEST_TEXT["off"], 3)

    def guest_call(self):
        """選單「找鄺玲玲來」；她在的時候變成「跟鄺玲玲說再見」"""
        g = self.guest
        if g and g["phase"] in ("in", "stay"):
            self.guest_leave()
        elif g:                                # 正要走：叫住她
            g.update(why="call", phase="in", walk=True, plan=[])
            g.pop("exit", None)
        else:
            self.guest_start("call")
            self.say(self.ling_call(GUEST_TEXT["come"]), 2.5)

    # ---------- 拍照（Lv15，2026-12-30）：把她今天的樣子存成一張圖；來玩的那隻在旁邊就一起入鏡 ----------
    def photo_pic(self, name, side):
        """她的動作圖（原始大小）；side：-1 朝左、1 朝右、0 正對前面"""
        im = self.frames_r.get(name) if side == 1 else self.front_frame(name) if side == 0 else None
        if im is None:
            im = self.frames.get(name, self.src)
            if side == 1:
                im = mirror_frame(im)
        return im

    def photo_make(self):
        g = self.guest
        two = bool(g and g["phase"] in ("stay", "bye") and not g["walk"])
        n = self.photo_n = getattr(self, "photo_n", -1) + 1           # 每拍一張換一個姿勢和背景
        if self.state == "sleep":
            pose = ("睡覺1", 0, "站1")
        elif two:
            back = ("背面搖2", "背面站1")[::g["side"]]                  # 背影：Orm喵的尾巴甩向外面，才不會擋到旁邊的
            pose = (("開心1", g["side"], "笑1"), (back[0], -1, back[1]), ("開心2", g["side"], "笑2"))[n % 3]
        else:
            pose = (("開心1", 0), ("開心2", -1), ("坐下1", 0), ("跳2騰空", 0), ("開心2", 1), ("背面站1", -1))[n % 6]
        z = 7 if two else 8                                           # 900×828 的照片，先用小圖拼好再整張放大，每一格才會一樣大
        w, h = 900 // z, 828 // z
        sky, ground = PHOTO_BG[n % len(PHOTO_BG)]
        side = 60                                                     # 左右先多留一點再裁掉，圖才不會超出去
        im = Image.new("RGBA", (w + 2 * side, h), sky + (255,))
        base = h - (12 if two else 9)                                 # 腳踩的地方
        ImageDraw.Draw(im).rectangle((0, base - 5, w + 2 * side, h), fill=ground + (255,))
        feet = self.frames["發呆1"].getbbox()[3]
        x = side + (w - 96) // 2 - (g["side"] * GUEST_GAP // 2 if two else 0)
        if two:
            pal = self.ling_src.get(pose[2]) or self.ling_src["%s_%s" % (pose[2], "左" if g["side"] == 1 else "右")]
            im.alpha_composite(pal, (x + g["side"] * GUEST_GAP + (96 - pal.width) // 2, base - pal.getbbox()[3]))
        im.alpha_composite(self.photo_pic(pose[0], pose[1]), (x, base - feet))
        deco = [("star", .1, .12)] + [("heart", .8, .2)] * (not pose[0].startswith("開心"))      # 開心的圖自己有一顆愛心
        for icon, u, v in deco if not two else ([("heart", .46, .05)] if pose[0].startswith("背面") else []):
            im.alpha_composite(icon_image(icon, 1).convert("RGBA"), (side + int(w * u), int(h * v)))
        im = im.crop((side, 0, side + w, h)).resize((w * z, h * z), Image.NEAREST).convert("RGB")
        card = Image.new("RGB", (980, 1060), (255, 252, 246))
        d = ImageDraw.Draw(card)
        d.rectangle((0, 0, 979, 1059), outline=ICON_COLORS["D"], width=8)
        px, py = (980 - im.width) // 2, 44
        d.rectangle((px - 8, py - 8, px + im.width + 7, py + im.height + 7), fill=ICON_COLORS["D"])
        card.paste(im, (px, py))
        who = self.letter_name()
        if two:
            pair = (who, self.guest_name())
            who = " & ".join(pair if g["side"] == 1 else pair[::-1])
        size = 50
        while size > 22 and d.textlength(who, font=photo_font(size)) > 860:
            size -= 2
        d.text((490, 938), who, font=photo_font(size), fill=ICON_COLORS["D"], anchor="mm")
        d.text((490, 1000), time.strftime("%Y.%m.%d"), font=photo_font(30), fill=(166, 140, 126), anchor="mm")
        return card

    def photo_take(self):
        card = self.photo_make()
        name = DEFAULT_NAME_EN if LANG == "en" else DEFAULT_NAME
        folder = os.path.join(pictures_dir(), name)
        try:
            os.makedirs(folder, exist_ok=True)
            path = base = os.path.join(folder, "%s_%s" % (name, time.strftime("%Y-%m-%d_%H%M%S")))
            k = 1
            while os.path.exists(path + ".png"):
                k += 1
                path = "%s (%d)" % (base, k)
            card.save(path + ".png")
        except Exception:
            self.say("照片存不起來，等一下再試試看", 4)
            return
        self.photo_window(card, folder, name)
        if self.state in ("idle", "walk", "happy") and not self.is_sitting():
            self.state = "happy"
            self.until = time.time() + 2.4
        if self.state != "sleep":
            self.say(random.choice(("拍好了", "我有笑喔", "這張要留著")), 2.5)

    def photo_window(self, card, folder, name):
        """拍好的照片：看一下，可以再拍一張（換姿勢）或打開資料夾"""
        old, pos = getattr(self, "photo_win", None), None
        if old is not None and old.winfo_exists():
            pos = (old.winfo_x(), old.winfo_y())
            old.destroy()
        win, panel = self.card_window("拍照", "camera")
        self.photo_win = win
        win.geometry("+-4000+-4000")                      # 排版好之前先放在螢幕外面，才不會閃一下
        win.pic = ImageTk.PhotoImage(card.reduce(2 if win.winfo_fpixels("1i") > 130 else 3))
        tk.Label(panel, image=win.pic, bg=MENU_COLORS[0], bd=0).pack()
        self.cute_label(panel, T("存在「圖片」的%s資料夾") % name, small=True).pack(pady=(10, 0))
        row = tk.Frame(panel, bg=MENU_COLORS[0])
        row.pack(pady=(10, 2))
        self.cute_button(row, "再拍一張", self.photo_take, True).pack(side="left", padx=5)
        self.cute_button(row, "打開資料夾", lambda: open_folder(folder)).pack(side="left", padx=5)
        if pos:
            win.geometry("+%d+%d" % pos)
        else:
            self.card_place(win)

    # ---------- 情書 ----------
    def letter_add(self, who, text):
        self.cfg["letters"] = (self.cfg["letters"] + [{"who": who, "text": text, "t": time.time(), "new": who == "ling"}])[-200:]
        if not self.selftest:
            self.save()

    def letter_unread(self):
        if not self.unlocked("letter"):
            return None
        return next((i for i, x in enumerate(self.cfg["letters"]) if x.get("new")), None)

    def letter_pick(self):
        """挑一封回信：寄的是「幫我想一句」的內容，就回那一封的話；自己寫的信，全部輪過一遍才會重複"""
        g = self.cfg["ling"]
        text = LETTER_REPLY.get(g.pop("ask", None))
        if text and text not in [x["text"] for x in self.cfg["letters"] if x["who"] == "ling"][-5:]:      # 最近才回過一樣的：改用一般的回信
            return text
        used = [s for s in g.get("used") or [] if s in LING_LETTERS]
        rest = [s for s in LING_LETTERS if s not in used]
        if not rest:
            used = used[-1:]
            rest = [s for s in LING_LETTERS if s not in used]
        text = random.choice(rest)
        g["used"] = used + [text]
        return text

    def letter_open(self):
        i = self.letter_unread()
        if i is None:
            self.letter_write()
        else:
            self.letter_view(i)

    def letter_head(self, win, parent, who, note=""):
        """信紙上面：寫信的人的小圖、給誰"""
        BG, EDGE, FG = MENU_COLORS[:3]
        top = tk.Frame(parent, bg=BG)
        top.pack(fill="x")
        im = self.frames.get("開心1", self.src) if who == "orm" else self.ling_src.get("笑1_左", self.src)
        im = im.crop(im.getbbox())
        tile = Image.new("RGBA", im.size, BG_RGB + (255,))
        tile.alpha_composite(im)
        z = max(1, round(win.winfo_fpixels("1i") / 96))
        win.face = ImageTk.PhotoImage(tile.convert("RGB").resize((im.width * z, im.height * z), Image.NEAREST))
        tk.Label(top, image=win.face, bg=BG, bd=0).pack(side="left")
        info = tk.Frame(top, bg=BG)
        info.pack(side="left", padx=12)
        to = self.guest_name() if who == "orm" else self.letter_name()
        tk.Label(info, text=T("給%s") % to, bg=BG, fg=FG, font=(UI_FONT, 12, "bold")).pack(anchor="w")
        if note:
            tk.Label(info, text=note, bg=BG, fg="#8f7a6d", font=(UI_FONT, 10)).pack(anchor="w")

    def letter_name(self):
        n = self.pet_name()
        return n.replace(DEFAULT_NAME, DEFAULT_NAME_EN) if LANG == "en" else n

    def letter_paper(self, parent):
        BG, EDGE, FG, HOVER, PINK, SOFT, LINE = MENU_COLORS
        return tk.Text(parent, font=(UI_FONT, 12), width=28, height=6, wrap="word" if LANG == "en" else "char", undo=True,
                       bd=0, relief="flat", bg="#fffdf8", fg=FG, insertbackground=FG, padx=12, pady=8, spacing1=3, spacing3=3,
                       highlightthickness=2, highlightbackground=LINE, highlightcolor=PINK,
                       selectbackground=HOVER, selectforeground=FG)

    def letter_window(self, title):
        """寫信和看信共用一個視窗；換上一封、下一封時留在原來的地方"""
        old = getattr(self, "letter_win", None)
        pos = None
        if old is not None and old.winfo_exists():
            pos = (old.winfo_x(), old.winfo_y())
            old.destroy()
        win, panel = self.card_window(title, "letter")
        win.geometry("+-4000+-4000")                 # 排版好之前先放在螢幕外面，才不會閃一下
        self.letter_win = win

        def place():
            self.card_place(win)
            if pos:
                l, t, r, b = work_area()
                win.geometry("+%d+%d" % (min(max(pos[0], l), r - win.winfo_reqwidth()),
                                         min(max(pos[1], t), b - win.winfo_reqheight())))
        return win, panel, place

    def letter_write(self):
        limit = 240 if LANG == "en" else 100
        win, panel, place = self.letter_window("寫情書")
        self.letter_head(win, panel, "orm")
        box = self.letter_paper(panel)
        box.pack(pady=(8, 0))
        box.insert("1.0", self.letter_draft)
        counter = self.cute_label(panel, "", small=True)
        counter.pack(anchor="e", pady=(4, 0))
        idea = {"last": None}

        def get():
            return box.get("1.0", "end").strip()

        def count(_e=None):
            n = len(get())
            self.letter_draft = box.get("1.0", "end-1c")      # 沒寄就關掉：下次打開還在
            counter.config(text=T("%d / %d 字") % (n, limit), fg="#d9645a" if n > limit else "#8f7a6d")
        box.bind("<KeyRelease>", count)
        count()

        def suggest():
            """空白或還沒改過上一個建議：整個換掉；自己寫了東西：接在後面"""
            sent = "\n".join(x["text"] for x in self.cfg["letters"][-12:] if x["who"] == "orm")      # 最近寄過的先不要再建議
            s = random.choice([x for x in LETTER_REPLY if T(x) != idea["last"] and x not in sent and T(x) not in sent]
                              or [x for x in LETTER_REPLY if T(x) != idea["last"]])
            if get() in ("", idea["last"]):
                box.delete("1.0", "end")
            else:
                box.insert("end", "\n")
            box.insert("end", T(s))
            box.see("end")
            idea["last"] = T(s)
            count()

        def send():
            count()
            text = "\n".join(s.rstrip() for s in get().splitlines())
            if not text or len(text) > limit:
                box.focus_force()
                return
            win.destroy()
            self.letter_draft = ""
            self.letter_send(text)
        win.send, win.box, win.suggest = send, box, suggest
        row = tk.Frame(panel, bg=MENU_COLORS[0])
        row.pack(pady=(8, 2))
        self.cute_button(row, "寄出去", send, True).pack(side="left", padx=5)
        self.cute_button(row, "幫我想一句", suggest).pack(side="left", padx=5)
        if self.cfg["letters"]:
            self.cute_button(row, "以前的信", lambda: self.letter_view(len(self.cfg["letters"]) - 1)).pack(side="left", padx=5)
        place()
        box.focus_force()

    def letter_send(self, text):
        now = time.time()
        g = self.cfg["ling"]
        if not g.get("reply"):
            g["reply"] = now + random.uniform(*REPLY_AFTER)
        ask = [s for s in LETTER_REPLY if s in text or T(s) in text]      # 信裡有「幫我想一句」的內容（還沒回就又寫一封：回最新的）
        if ask:
            g["ask"] = ask[0]
        self.letter_add("orm", text)
        if self.guest and self.guest["phase"] in ("in", "stay"):      # 玲玲剛好在旁邊：直接給她
            self.guest["why"] = "pickup"
            if self.guest["phase"] == "stay":
                self.guest_arrive(now)
            return
        if self.state == "sleep":
            self.hush()
            self.go_idle()
        if self.state in ("idle", "walk", "happy") and not self.pomo_working():
            self.go_sit(9, 10)                                        # 坐下來等玲玲來拿
        self.say(self.ling_call(GUEST_TEXT["wait"]), 4, icon="letter")
        self.send_t = now + 5

    def letter_view(self, i):
        ls = self.cfg["letters"]
        x = ls[i]
        mine = x["who"] == "orm"
        win, panel, place = self.letter_window(T(GUEST_TEXT["mine" if mine else "reply"]) % self.guest_name())
        self.letter_head(win, panel, x["who"], time.strftime("%Y-%m-%d", time.localtime(x["t"])))
        box = self.letter_paper(panel)
        box.pack(pady=(8, 0))
        box.insert("1.0", x["text"] if mine else T(x["text"]))
        f = tkfont.Font(font=box.cget("font"))       # 信紙高度照內容：至少 4 行、最多 10 行
        room = f.measure("0") * 28 * (0.85 if LANG == "en" else 0.95)
        n = sum(max(1, math.ceil(f.measure(line) / room)) for line in box.get("1.0", "end-1c").split("\n"))
        box.config(state="disabled", cursor="arrow", height=min(10, max(4, n)))
        tk.Label(panel, text=self.letter_name() if mine else self.cfg["ling"].get("name") or T(GUEST_TEXT["short"]), bg=MENU_COLORS[0], fg=MENU_COLORS[4],
                 font=(UI_FONT, 12, "bold")).pack(anchor="e", pady=(4, 0))
        row = tk.Frame(panel, bg=MENU_COLORS[0])
        row.pack(pady=(8, 2))
        if i > 0:
            self.cute_button(row, "上一封", lambda: self.letter_view(i - 1)).pack(side="left", padx=5)
        self.cute_button(row, "寫信" if mine else "寫回信", self.letter_write, True).pack(side="left", padx=5)
        if i < len(ls) - 1:
            self.cute_button(row, "下一封", lambda: self.letter_view(i + 1)).pack(side="left", padx=5)
        if x.get("new"):
            x["new"] = False
            if not self.selftest:
                self.save()
            if self.guest and self.guest["why"] == "deliver":
                self.guest["smile"] = time.time() + 4
        place()

    # ---------- 番茄鐘 ----------
    def pomo_working(self):
        return bool(self.pomo) and self.pomo["phase"] == "work"

    def pomo_mins(self, kind):
        """使用者自己設定的分鐘數（kind：work 專心／break 休息／long 長休息），沒設定就用預設值"""
        v = self.cfg.get("pomo_" + kind)
        if isinstance(v, (int, float)) and 1 <= v <= 180:
            return int(v)
        return {"work": POMO_WORK, "break": POMO_BREAK, "long": POMO_LONG}[kind]

    def set_pomo(self):
        self.cfg["pomo_on"] = bool(self.v_pomo.get())
        if not self.cfg["pomo_on"] and self.pomo:
            self.pomo_stop(quiet=True)
        self.save()
        self.say("好，番茄鐘打開了" if self.cfg["pomo_on"] else "好，番茄鐘收起來了", 3, icon="tomato")


    # ---------- 可愛風小視窗（取名字、說說話、番茄鐘時間、定時提醒共用）----------
    def card_window(self, title, icon="heart"):
        """跟右鍵選單同一套：奶油色卡片、棕色外框、像素缺角；上面是圖示＋標題＋✕，拖著標題可以移動"""
        BG, EDGE, FG, HOVER, PINK, SOFT, LINE = MENU_COLORS
        win = tk.Toplevel(self.root)
        borderless(win, typing=True)
        win.attributes("-topmost", True)
        see_through(win)
        edge = tk.Frame(win, bg=EDGE)
        edge.pack()
        body = tk.Frame(edge, bg=BG)
        body.pack(padx=3, pady=3)
        zoom = max(2, round(win.winfo_fpixels("1i") / 96 * 1.5))
        pics = {}

        def img(key, z=None):
            z = z or zoom
            if (key, z) not in pics:
                pics[(key, z)] = ImageTk.PhotoImage(icon_image(key, z))
            return pics[(key, z)]
        win.img = img

        head = tk.Frame(body, bg=BG)
        head.pack(fill="x", padx=14, pady=(10, 4))
        pic = tk.Label(head, image=img(icon), bg=BG, bd=0)
        pic.pack(side="left")
        ttl = tk.Label(head, text=T(title), bg=BG, fg=FG, font=(UI_FONT, 12, "bold"))
        ttl.pack(side="left", padx=8)
        close = tk.Label(head, image=img("bye"), bg=BG, bd=0, cursor="hand2")
        close.pack(side="right", padx=(24, 0))
        close.bind("<Button-1>", lambda _e: win.destroy())
        drag = {}

        def press(e):
            drag["o"] = (e.x_root - win.winfo_x(), e.y_root - win.winfo_y())

        def move(e):
            if "o" in drag:
                win.geometry("+%d+%d" % (e.x_root - drag["o"][0], e.y_root - drag["o"][1]))
        for w in (head, pic, ttl):
            w.bind("<ButtonPress-1>", press)
            w.bind("<B1-Motion>", move)
        tk.Frame(body, bg=LINE, height=2).pack(fill="x", padx=14, pady=(2, 8))
        content = tk.Frame(body, bg=BG)
        content.pack(padx=18, pady=(0, 8))
        for rx, ry, anchor in ((0, 0, "nw"), (1, 0, "ne"), (0, 1, "sw"), (1, 1, "se")):
            tk.Frame(win, bg=KEY, width=3, height=3).place(relx=rx, rely=ry, anchor=anchor)
        win.bind("<Escape>", lambda e: win.destroy())
        return win, content

    def wear_thumb(self, wid, z):
        """衣櫃裡的小圖：那套衣服站著的樣子"""
        key = (wid, z)
        cache = self.__dict__.setdefault("wear_thumbs", {})
        if key not in cache:
            try:
                if wid:
                    im = Image.open(os.path.join(WEAR_DIR, WEAR_FILE % wid)).convert("RGBA").crop((0, 0, 96, 96))
                else:
                    im = Image.open(THUMB_PIC).convert("RGBA")
            except Exception:
                im = self.src
            im = im.crop(THUMB)
            tile = Image.new("RGBA", im.size, BG_RGB + (255,))
            tile.alpha_composite(im)
            cache[key] = ImageTk.PhotoImage(tile.convert("RGB").resize((im.width * z, im.height * z), Image.NEAREST))
        return cache[key]

    def wear_window(self):
        """衣櫃：一頁 10 套，點一下就換上；新解鎖的有 NEW"""
        if getattr(self, "wear_win", None) is not None and self.wear_win.winfo_exists():
            self.wear_win.lift()
            return
        win, panel = self.card_window("衣櫃", "shirt")
        self.wear_win = win
        BG, EDGE, FG, HOVER, PINK, SOFT, LINE = MENU_COLORS
        items = self.wear_list()
        seen = int(self.cfg.get("wear_seen") or 0)
        self.cfg["wear_seen"] = len(items) - 1
        self.save()
        z = max(1, round(win.winfo_fpixels("1i") / 96))
        per, cols = 10, 5
        pages = (len(items) + per - 1) // per
        ids = [w[0] for w in items]
        cur = int(self.cfg.get("wear") or 0)
        st = {"page": ids.index(cur) // per if cur in ids else 0}
        grid = tk.Frame(panel, bg=BG)
        grid.pack()
        name_lbl = tk.Label(panel, text="", bg=BG, fg=FG, font=(UI_FONT, 11, "bold"))
        name_lbl.pack(pady=(10, 0))
        at_lbl = tk.Label(panel, text="", bg=BG, fg="#b39a8c", font=(UI_FONT, 10))
        at_lbl.pack()

        def label_of(w):
            return (w[4], w[5]) if LANG == "en" else (w[1], w[3])

        def info(w):
            n, at = label_of(w)
            name_lbl.config(text=n)
            at_lbl.config(text="%s・%s" % (w[2], at) if w[2] else at)

        def pick(w):
            if w[0] != int(self.cfg.get("wear") or 0):
                self.set_wear(w[0])
                if self.state in ("idle", "walk", "happy") and not self.is_sitting():
                    self.say(label_of(w)[0], 2.5)
                    self.state = "happy"
                    self.until = time.time() + 2
            draw()

        def draw():
            for c in grid.winfo_children():
                c.destroy()
            now_id = int(self.cfg.get("wear") or 0)
            p = st["page"]
            for k, w in enumerate(items[p * per:(p + 1) * per]):
                on = w[0] == now_id
                cell = tk.Frame(grid, bg=PINK if on else SOFT, cursor="hand2")
                cell.grid(row=k // cols, column=k % cols, padx=4, pady=4)
                pic = tk.Label(cell, image=self.wear_thumb(w[0], z), bg=BG, bd=0, cursor="hand2")
                pic.pack(padx=3, pady=3)
                parts = [cell, pic]
                if p * per + k > seen:          # 這次新解鎖的
                    new = tk.Label(cell, text="NEW", bg=PINK, fg="white", font=(UI_FONT, 8, "bold"))
                    new.place(x=3, y=3)
                    parts.append(new)
                for wdg in parts:
                    wdg.bind("<Enter>", lambda _e, w=w, c=cell, on=on: (info(w), c.config(bg=PINK if on else HOVER)))
                    wdg.bind("<Leave>", lambda _e, c=cell, on=on: (show_now(), c.config(bg=PINK if on else SOFT)))
                    wdg.bind("<Button-1>", lambda _e, w=w: pick(w))
            page_lbl.config(text=T("%d / %d 頁") % (p + 1, pages))
            show_now()

        def show_now():
            now_id = int(self.cfg.get("wear") or 0)
            info(next((w for w in items if w[0] == now_id), items[0]))

        def turn(d):
            st["page"] = (st["page"] + d) % pages
            draw()
        nav = tk.Frame(panel, bg=BG)
        nav.pack(pady=(8, 0))
        page_lbl = tk.Label(nav, text="", bg=BG, fg=FG, font=(UI_FONT, 10))
        if pages > 1:
            self.cute_button(nav, "上一頁", lambda: turn(-1)).pack(side="left")
            page_lbl.pack(side="left", padx=12)
            self.cute_button(nav, "下一頁", lambda: turn(1)).pack(side="left")
        if len(items) - 1 < len(WEARS):
            tk.Label(panel, text=T("升級會解鎖更多衣服" if len(items) - 1 < wear_count(OPEN_LV) else "之後更新會有更多衣服"), bg=BG, fg="#b39a8c", font=(UI_FONT, 9)).pack(pady=(8, 0))
        draw()
        win.update_idletasks()
        mx, my = self.root.winfo_pointerx(), self.root.winfo_pointery()
        l, t, rr, b = work_area()
        win.geometry("+%d+%d" % (min(max(l, mx - win.winfo_width() // 2), rr - win.winfo_width()),
                                 min(max(t, my - win.winfo_height() - 20), b - win.winfo_height())))

    def help_window(self):
        if getattr(self, "help_win", None) is not None and self.help_win.winfo_exists():
            self.help_win.lift()
            return
        win, panel = self.card_window("使用說明", "help")
        self.help_win = win
        BG, EDGE, FG, HOVER, PINK, SOFT, LINE = MENU_COLORS
        z = max(1, round(win.winfo_fpixels("1i") / 96 * 1.5) - 1)
        cols = tk.Frame(panel, bg=BG)
        cols.pack()

        def fill(n_cols):
            for w in cols.winfo_children():
                w.destroy()
            per = -(-len(HELP) // n_cols)
            for c in range(n_cols):
                col = tk.Frame(cols, bg=BG)
                col.pack(side="left", anchor="n", padx=(0 if c == 0 else 24, 0))
                for i, (icon, title, text) in enumerate(HELP[c * per:(c + 1) * per]):
                    head = tk.Frame(col, bg=BG)
                    head.pack(anchor="w", pady=(10 if i else 0, 2))
                    tk.Label(head, image=win.img(icon, z), bg=BG, bd=0).pack(side="left", padx=(0, 6))
                    tk.Label(head, text=T(title), bg=BG, fg=PINK,
                             font=(UI_FONT, 11, "bold")).pack(side="left")
                    self.cute_label(col, text, small=True, justify="left", anchor="w").pack(anchor="w", padx=(2, 0))
        fill(1)
        win.update_idletasks()
        l, t, r, b = work_area()
        if win.winfo_reqheight() + 60 > b - t:      # 螢幕比較矮（例如筆電）：改成左右兩欄，才不會超出畫面
            fill(2)
        row = tk.Frame(panel, bg=BG)
        row.pack(pady=(14, 2))
        self.cute_button(row, "知道了", win.destroy, True).pack()
        self.card_place(win)
        win.focus_force()

    # ---------- 備份（換電腦、重灌時用）----------
    def backup_save(self):
        from tkinter import filedialog
        self.save()
        name = self.pet_name()
        path = filedialog.asksaveasfilename(
            parent=self.root, title=T("備份紀錄"), defaultextension=".json",
            initialfile=T("%s-Lv%d-%s備份.json") % (name, self.bond_level(), time.strftime("%Y-%m-%d")),   # 跟讀取時顯示的一樣（使用者 2026-11-27）
            filetypes=[(T("備份檔"), "*.json")])
        if not path:
            return
        try:
            data = dict(self.cfg, backup_of=BACKUP_TAG, backup_t=time.strftime("%Y-%m-%d %H:%M"))
            with open(path, "w", encoding="utf-8") as f:
                json.dump(data, f, ensure_ascii=False, indent=1)
            self.say("備份好了！換電腦時記得帶著它", 4, icon="star")
        except Exception:
            self.say("備份失敗了，換個地方存存看", 4)

    def backup_load(self):
        from tkinter import filedialog
        path = filedialog.askopenfilename(parent=self.root, title=T("讀取備份"), filetypes=[(T("備份檔"), "*.json")])
        if not path:
            return
        try:
            with open(path, encoding="utf-8") as f:
                data = json.load(f)
            if not isinstance(data, dict) or data.get("backup_of") != BACKUP_TAG:
                raise ValueError
            data = clean_cfg(data)          # 型態不對的設定丟掉，不會讓程式當掉
        except Exception:
            self.say("這不是我的備份檔喔", 4)
            return
        who = (data.get("name") or "").strip() or T("沒有名字的")
        lv = self.bond_level(float((data.get("bond") or {}).get("pts") or 0))
        win, box = self.card_window("讀取備份", "load")
        self.cute_label(box, T("要換成這份備份嗎？\n\n%s-Lv%d-%s備份\n\n現在的名字、等級、待辦會被取代。")
                        % (who, lv, (data.get("backup_t") or "")[:10]), justify="left").pack(anchor="w")   # 只留日期（使用者 2026-11-27）
        row = tk.Frame(box, bg=MENU_COLORS[0])
        row.pack(pady=(12, 2))

        def ok():
            win.destroy()
            keep = {k: self.cfg[k] for k in ("x", "pad") if k in self.cfg}   # 位置照這台電腦的
            for k in ("backup_of", "backup_t"):
                data.pop(k, None)
            cfg = load_cfg_defaults()
            cfg.update(data)
            cfg.update(keep)
            self.cfg = cfg
            self.apply_lang()
            self.care_init()
            self.remind_init()
            self.todo_init()
            self.bond_init()
            self.ling_init()
            self.v_care.set(bool(self.cfg.get("care", True)))
            self.v_remind_on.set(bool(self.cfg.get("remind_on")))
            want = min(max(int(self.cfg.get("scale") or 2), SIZES[0][1]), SIZES[-1][1])   # 舊備份是特大的變成大
            self.cfg["scale"] = want
            if want != self.scale:
                self.v_scale.set(want)
                self.set_scale()
            self.last_line = None
            self.save()
            self.say(T("我回來了！%s記得你喔") % self.pet_name(), 4)

        self.cute_button(row, "確定", ok, True).pack(side="left", padx=5)
        self.cute_button(row, "取消", win.destroy).pack(side="left", padx=5)
        self.card_place(win)

    def card_place(self, win):
        win.update_idletasks()
        l, t, r, b = work_area()
        ww, wh = win.winfo_reqwidth(), win.winfo_reqheight()
        wx = min(max(int(self.x + self.w / 2 - ww / 2), l + 10), r - ww - 10)
        wy = max(int(self.y - wh - 60), t + 10)
        win.geometry("+%d+%d" % (wx, wy))

    def cute_label(self, parent, text, small=False, **kw):
        BG, EDGE, FG = MENU_COLORS[0], MENU_COLORS[1], MENU_COLORS[2]
        return tk.Label(parent, text=T(text), bg=BG, fg=kw.pop("fg", FG),
                        font=(UI_FONT, 10 if small else 11), **kw)

    def cute_button(self, parent, text, cmd, primary=False):
        BG, EDGE, FG, HOVER, PINK, SOFT, LINE = MENU_COLORS
        base, hov = (PINK, "#f2a198") if primary else (SOFT, HOVER)
        b = tk.Label(parent, text=T(text), bg=base, fg="white" if primary else FG, cursor="hand2",
                     font=(UI_FONT, 10), padx=14, pady=4)
        b.bind("<Enter>", lambda _e: b.config(bg=hov))
        b.bind("<Leave>", lambda _e: b.config(bg=base))
        b.bind("<Button-1>", lambda _e: cmd())
        return b

    def cute_entry(self, parent, var, width=16, justify="left"):
        BG, EDGE, FG, HOVER, PINK, SOFT, LINE = MENU_COLORS
        return tk.Entry(parent, textvariable=var, width=width, justify=justify, bd=0, relief="flat",
                        font=(UI_FONT, 11), bg="#fffdf8", fg=FG, insertbackground=FG,
                        highlightthickness=2, highlightbackground=LINE, highlightcolor=PINK,
                        selectbackground=HOVER, selectforeground=FG)

    def cute_check(self, parent, win, var, text=""):
        """像素風勾選框：點方框或文字都可以切換"""
        BG, EDGE, FG = MENU_COLORS[0], MENU_COLORS[1], MENU_COLORS[2]
        row = tk.Frame(parent, bg=BG, cursor="hand2")
        box = tk.Label(row, image=win.img("box_on" if var.get() else "box_off"), bg=BG, bd=0)
        box.pack(side="left")
        parts = [row, box]
        if text:
            lbl = tk.Label(row, text=T(text), bg=BG, fg=FG, font=(UI_FONT, 11))
            lbl.pack(side="left", padx=(8, 0))
            parts.append(lbl)
        var.trace_add("write", lambda *_: box.config(image=win.img("box_on" if var.get() else "box_off")))
        for w in parts:
            w.config(cursor="hand2")
            w.bind("<Button-1>", lambda _e: var.set(not var.get()))
        return row

    def cute_stepper(self, parent, var, lo, hi):
        """數字＋左右的 −／＋ 小按鈕（也可以直接打數字）"""
        BG, EDGE, FG, HOVER, PINK, SOFT, LINE = MENU_COLORS
        row = tk.Frame(parent, bg=BG)

        def nudge(d):
            try:
                v = int(float(var.get().strip()))
            except ValueError:
                v = lo
            var.set(str(min(hi, max(lo, v + d))))

        def chip(text, d):
            c = tk.Label(row, text=text, bg=SOFT, fg=FG, width=2, cursor="hand2",
                         font=(UI_FONT, 11, "bold"))
            c.bind("<Enter>", lambda _e: c.config(bg=HOVER))
            c.bind("<Leave>", lambda _e: c.config(bg=SOFT))
            c.bind("<Button-1>", lambda _e: nudge(d))
            return c
        chip("−", -1).pack(side="left")
        entry = self.cute_entry(row, var, width=4, justify="center")
        entry.pack(side="left", padx=4, ipady=2)
        chip("＋", 1).pack(side="left")
        return row

    def pomo_settings(self):
        if getattr(self, "pomo_win", None) is not None and self.pomo_win.winfo_exists():
            self.pomo_win.lift()
            return
        win, box = self.card_window("番茄鐘時間", "tomato")
        self.pomo_win = win
        self.cute_label(box, "每一段要幾分鐘呢？").grid(row=0, column=0, columnspan=3, pady=(0, 8))
        rows = (("work", "專心"), ("break", "休息"), ("long", T("長休息 (每 %d 顆一次)") % POMO_LONG_EVERY))
        boxes = {}
        for i, (kind, label) in enumerate(rows, start=1):
            self.cute_label(box, label, anchor="w").grid(row=i, column=0, sticky="w", padx=(0, 14), pady=4)
            var = tk.StringVar(value=str(self.pomo_mins(kind)))
            self.cute_stepper(box, var, 1, 180).grid(row=i, column=1, pady=4)
            self.cute_label(box, "分鐘").grid(row=i, column=2, sticky="w", padx=(8, 0))
            boxes[kind] = var
        btns = tk.Frame(box, bg=MENU_COLORS[0])
        btns.grid(row=len(rows) + 1, column=0, columnspan=3, pady=(12, 2))

        def ok(_e=None):
            vals = {}
            for kind, var in boxes.items():
                try:
                    vals[kind] = min(180, max(1, int(float(var.get().strip()))))
                except ValueError:
                    vals[kind] = self.pomo_mins(kind)     # 填了不是數字的東西就維持原本的
            win.destroy()
            for kind, v in vals.items():
                self.cfg["pomo_" + kind] = v
            self.save()
            self.say(T("好，專心 %d 分、休息 %d 分") % (vals["work"], vals["break"]), 3.5, icon="tomato")

        def reset():
            for kind, d in (("work", POMO_WORK), ("break", POMO_BREAK), ("long", POMO_LONG)):
                boxes[kind].set(str(d))

        self.cute_button(btns, "確定", ok, True).pack(side="left", padx=5)
        self.cute_button(btns, "恢復預設", reset).pack(side="left", padx=5)
        self.cute_button(btns, "取消", win.destroy).pack(side="left", padx=5)
        win.bind("<Return>", ok)
        self.card_place(win)
        win.focus_force()

    def pomo_today(self):
        p = self.cfg.get("pomo")
        today = time.strftime("%Y-%m-%d")
        if not isinstance(p, dict) or p.get("date") != today:
            p = self.cfg["pomo"] = {"date": today, "n": 0}
        return p

    def pomo_left(self):
        left = max(0, int(self.pomo["end"] - time.time() + 0.999)) if self.pomo else 0
        return "%02d:%02d" % (left // 60, left % 60)

    def pomo_show(self):
        self.pchip_icon.config(image=self.bub_icons["tomato" if self.pomo["phase"] == "work" else "rest"])
        self.pchip_label.config(text=self.pomo_left())
        self.pchip.update_idletasks()
        self.place_chip()
        self.pchip.deiconify()
        self.pchip.lift()

    def pomo_start(self, minutes=None):
        minutes = minutes or self.pomo_mins("work")
        self.pomo = {"phase": "work", "end": time.time() + minutes * 60, "long": False}
        if self.state == "sleep":
            self.hush()
            self.go_idle(3, 6)
        elif self.state == "walk":
            self.go_idle()
        self.pomo_show()
        self.say(T("開始專心 %d 分鐘，加油！") % minutes, 3.5, icon="tomato")

    def pomo_stop(self, quiet=False):
        was = self.pomo
        self.pomo = None
        self.pchip.withdraw()
        if was and not quiet:
            self.say("好，先停下來" if was["phase"] == "work" else "好，休息結束", 3, icon="tomato")
        if self.bub_shown:
            self.place_bubble()

    def pomo_tick(self, now):
        if not self.pomo:
            return
        if now < self.pomo["end"]:
            text = self.pomo_left()
            if self.pchip_label.cget("text") != text:
                self.pchip_label.config(text=text)
            return
        if self.state == "sleep":
            self.hush()
            self.go_idle(3, 6)
        if self.pomo["phase"] == "work":           # 專心結束 → 記一顆番茄、開始休息
            p = self.pomo_today()
            p["n"] += 1
            self.bond_add("pomo")
            long = p["n"] % POMO_LONG_EVERY == 0
            mins = self.pomo_mins("long" if long else "break")
            self.pomo = {"phase": "break", "end": now + mins * 60, "long": long}
            if not self.selftest:
                self.save()
            self.pomo_show()
            line = random.choice(POMO_DONE_LINES)
            self.say(T(line).format(n=p["n"], m=mins), 15, icon="tomato")
        else:                                       # 休息結束 → 停下來，等使用者自己再開始
            self.pomo_stop(quiet=True)
            self.say(random.choice(POMO_BACK_LINES), 15, icon="tomato")
        self.cheer = 3                              # 開心跳三下、最後冒愛心（使用者 2026-11-26 選的）
        self.jump()

    # ---------- 滑鼠 ----------
    def on_press(self, e):
        self.close_menu()
        self.drag = (e.x_root, e.y_root, self.x, self.y, False)

    def on_motion(self, e):
        if not self.drag:
            return
        x0, y0, px, py, moved = self.drag
        dx, dy = e.x_root - x0, e.y_root - y0
        if not moved and abs(dx) + abs(dy) < 6:
            return
        self.drag = (x0, y0, px, py, True)
        if self.state == "sleep":
            self.hush()
        self.state = "drag"
        self.x, self.y = px + dx, py + dy
        self.place()

    def on_release(self, e):
        if not self.drag:
            return
        moved = self.drag[4]
        self.drag = None
        self.front = True                                   # 點她、放開她：轉過來正對你
        if moved:
            l, t, r, b = work_area()
            self.x = min(max(self.x, l), r - self.w)
            if self.roam_mode() == "screen":            # 全螢幕模式：放開的地方就是新的位置，不會掉到最底下
                self.y = min(max(self.y, t), b - self.h)
                self.rest_y = self.y
            self.state = "air"
            self.vy = 0.0
            self.save()
        elif self.state == "sleep":
            self.wake(3, 6)
            self.say("嗯？醒了", 2.5)
        elif self.state == "act":
            pass                                            # 正在吃東西、喝水：讓它好好吃完，不打斷
        elif self.pomo_working():
            self.shut_until = time.time() + 1.5             # 專心中被點：不說話、閉眼一下（使用者 2026-11-25：不要搖頭，閉眼就好）
        elif self.letter_unread() is not None and not self.guest:
            self.say(self.ling_call(GUEST_TEXT["news"]), 4, icon="letter")
        elif self.poke():
            pass                                            # 一直被點：轉過去鬧脾氣
        elif self.is_sitting():
            text = self.pick_line()
            if text:
                self.say(text, 3)                           # 坐著被點：坐著說話，不用站起來
        else:
            text = self.pick_line()
            if text:                                        # 台詞全部刪光：不說話，只開心一下
                self.say(text, 3)
            if self.state in ("idle", "walk", "happy"):
                self.state = "happy"
                self.until = time.time() + 1.6
            else:
                self.jump()

    # ---------- 選單 ----------
    def build_menu(self):
        self.menu = None
        self.menu_face = None
        self.v_scale = tk.IntVar(value=self.scale)
        self.v_remind_on = tk.BooleanVar(value=bool(self.cfg.get("remind_on")))
        self.v_care = tk.BooleanVar(value=bool(self.cfg.get("care", True)))
        self.v_pomo = tk.BooleanVar(value=bool(self.cfg.get("pomo_on", True)))
        self.v_auto = tk.BooleanVar(value=auto_on())

    def close_menu(self, _e=None):
        if getattr(self, "menu_after", None):      # 舊選單的 20 秒計時要取消，不然會影響後來打開的選單
            self.root.after_cancel(self.menu_after)
            self.menu_after = None
        if self.menu is not None:
            try:
                self.menu.destroy()
            except Exception:
                pass
            self.menu = None

    def on_menu(self, e, sys_open=False, look_open=False):
        """自己畫的右鍵選單：奶油色小卡片、像素風缺角、粉紅色小圖示"""
        self.close_menu()
        if self.state == "walk" and self.speed_mode() == "rush":      # 暴走時按到她：先停下來，不要丟下選單跑走
            self.go_idle(1, 2)
        self.v_auto.set(auto_on())
        BG, EDGE, FG, HOVER, PINK, SOFT, LINE = MENU_COLORS
        font = (UI_FONT, 11)
        small = (UI_FONT, 10)
        win = self.menu = tk.Toplevel(self.root)
        borderless(win)
        win.attributes("-topmost", True)
        see_through(win)
        edge = tk.Frame(win, bg=EDGE)
        edge.pack()
        body = tk.Frame(edge, bg=BG)
        body.pack(padx=3, pady=3)

        def run(cmd):
            self.close_menu()
            cmd()

        # ---- 最上面：娃娃的臉和名字 ----
        head = tk.Frame(body, bg=BG)
        head.pack(fill="x", padx=12, pady=(10, 6))
        # 電腦的「顯示比例」(125%、150%…) 會把字放大，頭像和進度條也要跟著放大，不然會顯得又小又短
        dpi = win.winfo_fpixels("1i") / 96

        def px(v):
            return max(1, round(v * dpi))

        face = self.frames.get("開心1", self.src).crop(FACE_BOX)
        face.paste((0, 0, 0, 0), (face.width - 5, 0, face.width, 3))      # 右上角會切到愛心的尖尖，看起來像雜點
        tile = Image.new("RGBA", face.size, BG_RGB + (255,))
        tile.alpha_composite(face)
        tile = tile.convert("RGB")
        if dpi > 1.05:      # 像素圖先用整數倍放大保持清楚，再縮到剛好的大小
            k = -(-dpi // 1)
            big = tile.resize((int(tile.width * k), int(tile.height * k)), Image.NEAREST)
            tile = big if k == dpi else big.resize((px(tile.width), px(tile.height)), Image.LANCZOS)
        self.menu_face = ImageTk.PhotoImage(tile)
        tk.Label(head, image=self.menu_face, bg=BG, bd=0).pack(side="left")
        name = self.pet_name()
        info = tk.Frame(head, bg=BG)
        info.pack(side="left", padx=10)
        zoom = max(2, round(win.winfo_fpixels("1i") / 96 * 1.5))
        self.menu_icons = {}

        def ico(key, z=None):
            z = z or zoom
            if (key, z) not in self.menu_icons:
                self.menu_icons[(key, z)] = ImageTk.PhotoImage(icon_image(key, z))
            return self.menu_icons[(key, z)]

        def pencil(parent, cmd):
            """小鉛筆：表示旁邊的東西可以改，按下去就開修改視窗"""
            b = tk.Label(parent, image=ico("edit"), bg=BG, bd=0, cursor="hand2", padx=3, pady=3)
            b.bind("<Button-1>", lambda _e: run(cmd))
            return b

        name_row = tk.Frame(info, bg=BG)
        name_row.pack(anchor="w")
        name_lbl = tk.Label(name_row, text=name, bg=BG, fg=FG, anchor="w", cursor="hand2", bd=0, padx=0,
                            font=(UI_FONT, 13, "bold"))
        name_lbl.pack(side="left")
        name_lbl.bind("<Button-1>", lambda _e: run(self.ask_name))
        pencil(name_row, self.ask_name).pack(side="left", padx=(6, 0))

        sub = tk.Frame(info, bg=BG)
        sub.pack(anchor="w")
        tk.Label(sub, image=ico("crown", max(1, zoom - 1)), bg=BG, bd=0).pack(side="left", padx=(0, 4))
        if True:      # 親密度：等級、到下一級的小進度條；按一下她會說還差多少（有預設名字，一開始就顯示）
            lv, pts = self.bond_level(), self.cfg["bond"]["pts"]
            bl = tk.Label(sub, text="Lv%d" % lv, bg=BG, fg=PINK,
                          font=small, anchor="w", cursor="hand2")
            bl.pack(side="left")
            track = tk.Frame(sub, bg=SOFT, width=px(120), height=px(8), cursor="hand2")
            track.pack(side="left", padx=(8, 0))
            track.pack_propagate(False)
            lo, hi = bond_need(lv), bond_need(lv + 1)
            frac = (pts - lo) / (hi - lo)
            if frac > 0:
                fill = tk.Frame(track, bg=PINK, cursor="hand2")
                fill.place(x=0, y=0, relheight=1, relwidth=min(1.0, frac))
                fill.bind("<Button-1>", lambda _e: run(self.bond_say))
            for w in (bl, track):
                w.bind("<Button-1>", lambda _e: run(self.bond_say))

        def line():
            tk.Frame(body, bg=LINE, height=2).pack(fill="x", padx=12, pady=5)

        def item(icon, text, cmd, state=None, edit=None, bar=None, note=None):
            row = tk.Frame(body, bg=BG, cursor="hand2")
            row.pack(fill="x", padx=6)
            parts = [row,
                     tk.Label(row, image=ico(icon), bg=BG, bd=0),
                     tk.Label(row, text=T(text), fg=FG, bg=BG, font=font, anchor="w")]
            parts[1].pack(side="left", padx=(8, 8), pady=4)
            parts[2].pack(side="left", pady=4)
            pen = None
            extra = []
            if edit is not None:       # 文字旁邊的小鉛筆：按它是修改，按文字是原本的功能
                pen = pencil(row, edit)
                pen.pack(side="left", padx=(8, 0))
            pill = None
            if state is not None:      # 開關：右邊顯示「開／關」
                pill = tk.Label(row, text=T("開" if state else "關"), font=small, padx=8,
                                bg=PINK if state else SOFT, fg="white" if state else FG)
                pill.pack(side="right", padx=(18, 8))
            elif note is not None:     # 右邊的小字說明（例如番茄鐘剩下的時間）
                nl = tk.Label(row, text=note, font=small, fg=PINK, bg=BG)
                nl.pack(side="right", padx=(18, 10))
                parts.append(nl)
            elif bar is not None:      # 養成數值：右邊畫一條狀態條
                val, col = bar
                track = tk.Frame(row, bg=SOFT, width=px(84), height=px(12))
                track.pack(side="right", padx=(18, 10))
                track.pack_propagate(False)
                extra.append(track)
                if val >= 1:
                    fill = tk.Frame(track, bg=col)
                    fill.place(x=0, y=0, relheight=1, relwidth=min(1.0, val / 100))
                    extra.append(fill)
            else:
                tk.Label(row, text="", bg=BG, width=2).pack(side="right")
                parts.append(row.winfo_children()[-1])

            def hover(on):
                for w in parts + ([pen] if pen else []):
                    w.config(bg=HOVER if on else BG)
            if pen is not None:        # 鉛筆的底色跟著整列一起變，自己被指到時再深一點
                pen.bind("<Enter>", lambda _e: hover(True))
                pen.bind("<Leave>", lambda _e: hover(False))
            for w in parts + ([pill] if pill else []) + extra:
                w.config(cursor="hand2")
                w.bind("<Enter>", lambda _e: hover(True))
                w.bind("<Leave>", lambda _e: hover(False))
                w.bind("<Button-1>", lambda _e: run(cmd))

        def chips(icon, text, options, current, cmd):
            row = tk.Frame(body, bg=BG)
            row.pack(fill="x", padx=6)
            tk.Label(row, image=ico(icon), bg=BG, bd=0).pack(side="left", padx=(8, 8), pady=4)
            tk.Label(row, text=T(text), fg=FG, bg=BG, font=font, anchor="w").pack(side="left", pady=4)
            box = tk.Frame(row, bg=BG)
            box.pack(side="right", padx=(18, 8))
            for label, value in options:
                on = value == current
                chip = tk.Label(box, text=T(label), font=small, padx=7, pady=1, cursor="hand2",
                                bg=PINK if on else SOFT, fg="white" if on else FG)
                chip.pack(side="left", padx=2)
                if not on:
                    chip.bind("<Enter>", lambda _e, c=chip: c.config(bg=HOVER))
                    chip.bind("<Leave>", lambda _e, c=chip: c.config(bg=SOFT))
                chip.bind("<Button-1>", lambda _e, v=value: run(lambda: cmd(v)))

        def pick_scale(v):
            self.v_scale.set(v)
            self.set_scale()

        def flip(var, fn):
            var.set(not var.get())
            fn()

        # 排列：照顧她 → 番茄鐘 → 日常互動與提醒 → 最後一列「系統設定」（點一下展開語言、開機自動出現、離開）
        line()
        # 照顧她：標題列本身就是開關；打開時下面才有餵食／喝水／玩球（按一下就照顧她，右邊是目前的數值）
        item("heart", "照顧我", lambda: flip(self.v_care, self.set_care), state=bool(self.v_care.get()))
        if self.cfg.get("care", True):
            for k, c in CARE.items():
                item(c["icon"], c["label"], lambda k=k: self.care_do(k), bar=(self.cfg["stats"][k], c["color"]))
        line()
        # 番茄鐘（不再有開關，一直都在；鉛筆＝調整時間），下面接定時提醒
        n_today = self.pomo_today()["n"]
        if not self.pomo:
            item("tomato", "開始專心", self.pomo_start, edit=self.pomo_settings,
                 note=(T("今天 %d 顆・") % n_today if n_today else "") + T("%d 分鐘") % self.pomo_mins("work"))
        elif self.pomo["phase"] == "work":
            item("tomato", "停止專心", self.pomo_stop, note=T("剩 ") + self.pomo_left())
        else:
            item("rest", "結束休息", self.pomo_stop, note=T("休息 ") + self.pomo_left())
        self.v_remind_on.set(bool(self.cfg.get("remind_on")))
        item("bell", "定時提醒", lambda: flip(self.v_remind_on, self.set_remind_on),
             state=bool(self.v_remind_on.get()), edit=self.remind_settings)
        n_left, n_all = len(self.todo_left()), len(self.cfg["todos"])
        item("note", "待辦事項", self.todo_say, edit=self.todo_window,
             note=(T("還有 %d 件") % n_left) if n_left else (T("都做完了！") if n_all else ""))
        line()
        item("talk", "說說話", self.introduce, edit=self.edit_intro)
        if wear_count(self.bond_level()):        # 衣櫃：第一批衣服解鎖了才出現
            n_wear = len(self.wear_list())
            item("shirt", "衣櫃", self.wear_window,
                 note=T("有新衣服") if n_wear - 1 > int(self.cfg.get("wear_seen") or 0) else T("%d 套") % n_wear)
        if self.has("photo"):
            item("camera", "拍照", self.photo_take)
        if self.unlocked("call"):
            here = self.guest and self.guest["phase"] in ("in", "stay")
            item("ling", T(GUEST_TEXT["bye" if here else "call"]) % self.guest_name(), self.guest_call, edit=lambda: self.ask_name(True))
        if self.unlocked("letter"):
            item("letter", "寫情書", self.letter_open, note=T("有回信") if self.letter_unread() is not None else None)
        line()
        # 變換姿勢、面向、活動範圍、大小收成一類，點一下才展開（2026-12-21 使用者要求）；和「系統設定」一次只展開一個，選單才不會太長
        item("cat", "我的樣子", lambda: self.on_menu(e, False, not look_open), note=T("收起" if look_open else "展開"))
        if look_open:
            # 坐下、睡覺合成一列「變換姿勢」（2026-11-22 使用者要求）
            # 正在睡覺：「睡覺」那格變成「起床」；正在坐著：「坐下」那格變成「站起來」（按下去就恢復站著）
            sleeping, sitting = self.state == "sleep", self.is_sitting()
            pose = "wake" if sleeping else "rise" if sitting else "stand"
            chips("cushion", "變換姿勢", (("站著", "stand"),          # 「走路」使用者 2026-11-22 決定拿掉
                                        ("站起來", "rise") if sitting else ("坐下", "sit"),
                                        ("起床", "wake") if sleeping else ("睡覺", "sleep")),
                  pose, self.set_pose)
            chips("eye", "面向", (("左", "left"), ("右", "right"), ("正面", "front"), ("隨意", "auto")),
                  self.cfg.get("face") or "auto", self.set_face)
            chips("paw", "活動範圍", (("原地", "stay"), ("底部", "bottom"), ("全螢幕", "screen")),
                  self.roam_mode(), self.set_roam)
            chips("shoe", "走路速度", [s for s in SPEEDS if s[1] != "rush" or self.has("rush")], self.speed_mode(), self.set_speed)
            if self.has("pink"):
                chips("bubble", "泡泡顏色", [s for s in BUBBLES if s[1] == "cream" or self.has(s[1])], self.bubble_mode(), self.set_bubble)
            chips("star", "大小", SIZES, self.scale, pick_scale)
            line()
        item("gear", "系統設定", lambda: self.on_menu(e, not sys_open), note=T("收起" if sys_open else "展開"))
        if sys_open:
            chips("globe", "Language 語言", LANG_OPTIONS, LANG, self.set_lang)   # 兩種語言都寫，選錯了也找得到
            item("sun", "開機自動出現", lambda: flip(self.v_auto, self.set_auto), state=bool(self.v_auto.get()))
            if self.has("visit"):      # 鄺玲玲的總開關（預設開）
                item("ling", self.guest_name(), self.ling_flip, state=self.ling_on(), edit=lambda: self.ask_name(True))
            item("save", "備份紀錄", self.backup_save)
            item("load", "讀取備份", self.backup_load)
            if SHOW_HELP:
                item("help", "使用說明", self.help_window)
            item("bye", "離開", self.quit)
        # 版權：按下去會開作者的 Threads
        line()
        credit = tk.Label(body, text="%s  v%s" % (COPYRIGHT_TEXT, APP_VERSION), bg=BG, fg="#b39a8c", cursor="hand2",
                          font=(UI_FONT, 9))
        credit.pack(pady=(0, 2))
        credit.bind("<Enter>", lambda _e: credit.config(fg=PINK, font=(UI_FONT, 9, "underline")))
        credit.bind("<Leave>", lambda _e: credit.config(fg="#b39a8c", font=(UI_FONT, 9)))
        credit.bind("<Button-1>", lambda _e: run(lambda: open_link(COPYRIGHT_URL)))
        tk.Frame(body, bg=BG, height=6).pack()

        # 四個角切掉一小格，像素風的圓角
        for rx, ry, anchor in ((0, 0, "nw"), (1, 0, "ne"), (0, 1, "sw"), (1, 1, "se")):
            tk.Frame(win, bg=KEY, width=3, height=3).place(relx=rx, rely=ry, anchor=anchor)

        win.update_idletasks()
        l, t, r, b = work_area()
        ww, wh = win.winfo_reqwidth(), win.winfo_reqheight()
        # 選單放在娃娃旁邊（優先右邊，放不下才放左邊；使用者 2026-11-19 要求），不要跟娃娃重疊，才不會被娃娃遮住
        m = PAD * self.scale        # 視窗左右的透明邊不算，從娃娃本身的邊緣算起
        px, py, dw = int(self.x) + m, int(self.y), self.w - 2 * m
        x = px + dw + 6
        if x + ww > r - 4:
            x = px - ww - 6
        if x < l + 4:               # 兩邊都放不下：改放娃娃正上方
            x = min(max(px + (dw - ww) // 2, l + 4), r - ww - 4)
            y = py - wh - 6
        else:
            y = py + self.h - wh
        y = max(t + 4, min(y, b - wh - 4))
        win.geometry("+%d+%d" % (x, y))
        self.menu_t = time.time()
        self.menu_after = self.root.after(20000, lambda: self.menu is win and self.close_menu())   # 放著不管 20 秒自動收起來

    def say_seq(self, lines, each=2.6):
        """一句接一句說"""
        self.seq_id = getattr(self, "seq_id", 0) + 1
        sid = self.seq_id
        for i, text in enumerate(lines):
            self.root.after(int(i * each * 1000),
                            lambda t=text: sid == self.seq_id and self.say(t, each))

    def intro_lines(self):
        """使用者自己寫的話（最多 INTRO_MAX 句），{名字} 換成娃娃的名字；還沒取名字就先叫「小娃娃」"""
        name = self.pet_name()
        intro = self.cfg.get("intro")
        if not isinstance(intro, list):      # 沒設定過才用預設；使用者刪光（空的）就是不說話
            intro = DEFAULT_INTRO
        src = [T(str(s)) for s in intro if str(s).strip()][:INTRO_MAX]
        return [s.replace("{名字}", name).replace("{name}", name) for s in src]

    def pick_line(self):
        """隨機挑一句，盡量不要連著兩次說一樣的"""
        lines = self.intro_lines()
        if not lines:                            # 使用者把台詞刪光了：不說話
            return None
        extra = self.bond_lines()
        if extra and random.random() < 0.35:     # 升級解鎖的話偶爾冒出來，主要還是說使用者寫的
            lines = extra
        last = getattr(self, "last_line", None)
        pool = [s for s in lines if s != last] or lines
        self.last_line = random.choice(pool)
        return self.last_line

    def introduce(self, first=None):
        """按「說說話」：從使用者寫的話裡隨機說一句（剛取完名字時會先打聲招呼）"""
        if self.state == "sleep":
            self.hush()
        lines = ([first] if first else []) + [t for t in [self.pick_line()] if t]
        if self.state in ("idle", "walk", "sleep", "happy") and not self.is_sitting():
            self.state = "happy"
            self.until = time.time() + len(lines) * 2.6
        self.say_seq(lines)


    def edit_intro(self):
        if getattr(self, "intro_win", None) is not None and self.intro_win.winfo_exists():
            self.intro_win.lift()
            return
        win, panel = self.card_window("修改想說的話", "talk")
        self.intro_win = win
        BG, EDGE, FG, HOVER, PINK, SOFT, LINE = MENU_COLORS
        self.cute_label(panel, T("一行寫一句話，最多 %d 句。\n點娃娃或按「說說話」時，會隨機挑一句說。\n"
                        "寫 {名字} 的地方會自動換成娃娃的名字。") % INTRO_MAX,
                        small=True, justify="left", fg="#8f7a6d").pack(anchor="w", pady=(0, 8))
        box = tk.Text(panel, font=(UI_FONT, 11), width=30, height=8, wrap="word", undo=True,
                      bd=0, relief="flat", bg="#fffdf8", fg=FG, insertbackground=FG, padx=8, pady=6,
                      highlightthickness=2, highlightbackground=LINE, highlightcolor=PINK,
                      selectbackground=HOVER, selectforeground=FG)
        box.pack()
        cur = self.cfg.get("intro")
        box.insert("1.0", "\n".join(T(s) for s in (cur if isinstance(cur, list) else DEFAULT_INTRO)[:INTRO_MAX]))
        counter = self.cute_label(panel, "", small=True)
        counter.pack(anchor="e", pady=(4, 0))

        def count(_e=None):
            n = len([s for s in box.get("1.0", "end").splitlines() if s.strip()])
            if n == 0:
                counter.config(text=T("一句都沒有：點我時就不說話"), fg="#8f7a6d")
            elif n > INTRO_MAX:
                counter.config(text=T("已經 %d 句，只會用前 %d 句") % (n, INTRO_MAX), fg="#d9645a")
            else:
                counter.config(text=T("已寫 %d / %d 句") % (n, INTRO_MAX), fg="#8f7a6d")
        box.bind("<KeyRelease>", count)
        count()
        row = tk.Frame(panel, bg=BG)
        row.pack(pady=(10, 2))

        def ok():
            lines = [s.strip()[:40] for s in box.get("1.0", "end").splitlines() if s.strip()][:INTRO_MAX]
            win.destroy()
            self.cfg["intro"] = lines                 # 可以是空的：全部刪光就不說話
            self.last_line = None
            self.save()
            if lines:
                self.introduce()

        def reset():
            box.delete("1.0", "end")
            box.insert("1.0", "\n".join(T(s) for s in DEFAULT_INTRO))
            count()

        self.cute_button(row, "確定", ok, True).pack(side="left", padx=5)
        self.cute_button(row, "恢復預設", reset).pack(side="left", padx=5)
        self.cute_button(row, "取消", win.destroy).pack(side="left", padx=5)
        self.card_place(win)
        box.focus_force()


    def ask_name(self, guest=False):
        """取名字；guest＝幫來玩的那隻取（清空再按確定就變回原本的名字）"""
        if getattr(self, "name_win", None) is not None and self.name_win.winfo_exists():
            if self.name_guest == guest:
                self.name_win.lift()
                return
            self.name_win.destroy()
        home = T(GUEST_TEXT["name"])
        win, box = self.card_window(T("幫%s取名字") % home if guest else "取名字", "heart")
        self.name_win, self.name_guest = win, guest
        self.cute_label(box, "你想叫她什麼名字呢？" if guest else "要叫我什麼名字呢？").pack(pady=(0, 8))
        var = tk.StringVar(value=self.guest_name() if guest else self.pet_name())
        entry = self.cute_entry(box, var, width=18, justify="center")
        entry.pack(ipady=4)
        row = tk.Frame(box, bg=MENU_COLORS[0])
        row.pack(pady=(12, 2))

        def ok(_e=None):
            name = var.get().strip()[:12]
            win.destroy()
            if guest:
                if name in ("", home, GUEST_TEXT["name"]):
                    self.cfg["ling"].pop("name", None)
                else:
                    self.cfg["ling"]["name"] = name
                self.save()
                self.say(T("好，以後就叫%s") % self.guest_name(), 3)
                return
            if name == DEFAULT_NAME_EN:          # 英文版沒改預設名字就按確定：存成 Orm喵，中文版才不會變英文
                name = DEFAULT_NAME
            if name:
                self.cfg["name"] = name
                self.save()
                self.introduce(first=T("好，以後我就叫%s！") % name)

        self.cute_button(row, "確定", ok, True).pack(side="left", padx=5)
        self.cute_button(row, "取消", win.destroy).pack(side="left", padx=5)
        entry.bind("<Return>", ok)
        self.card_place(win)
        entry.focus_force()
        entry.select_range(0, "end")

    def toggle_sleep(self):
        if self.state == "sleep":
            self.hush()
            self.go_idle(3, 6)
        elif self.state in ("idle", "walk", "happy"):
            self.go_sleep()

    def set_pose(self, v):
        """選單「變換姿勢」：stand 站著／walk 走路／sit 坐下／sleep 睡覺；wake 起床、rise 站起來＝回到站著"""
        if v in ("wake", "rise"):
            v = "stand"
        sleeping, sitting = self.state == "sleep", self.is_sitting()
        if v == "stand":
            if sleeping:
                self.toggle_sleep()
            elif sitting:
                self.toggle_sit()
            elif self.state == "walk":
                self.go_idle(6, 12)
        elif v == "walk" and self.state != "walk":
            if sleeping:
                self.hush()
            if self.state in ("idle", "sleep", "happy"):
                self.sit_t0 = 0
                l, t, r, b = work_area()
                # 往比較空的那一邊走一段（就算活動範圍是「原地」，你叫她走她也會走，走到就停在那裡）
                room_l, room_r = self.x - l, r - self.w - self.x
                if room_r >= room_l:
                    self.target = min(r - self.w, self.x + random.uniform(200, max(220, room_r)))
                else:
                    self.target = max(l, self.x - random.uniform(200, max(220, room_l)))
                if self.guest_sync():
                    self.target = self.pair_clamp(self.target)
                self.target_y = self.y
                self.face = 1 if self.target > self.x else -1
                self.state = "walk"
        elif v == "sit" and not sitting:
            self.toggle_sit()                       # 睡覺中也會醒來坐好
        elif v == "sleep" and not sleeping:
            if sitting:
                self.sit_t0 = 0
                self.state = "idle"
            self.toggle_sleep()
    def set_scale(self):
        bottom, cx = self.y + self.h, self.x + self.w / 2
        self.scale = self.v_scale.get()
        self.w = (CROP[2] - CROP[0]) * self.scale
        self.h = (CROP[3] - CROP[1]) * self.scale
        self.x, self.y = cx - self.w / 2, bottom - self.h
        self.rest_y = self.y
        self.cache.clear()
        self.cur = None
        self.cfg["scale"] = self.scale
        self.save()
        self.place()

    def speed_mode(self):
        """走路速度：normal 原速／fast 快／rush 暴走"""
        v = self.cfg.get("speed")
        if v == "rush" and not self.has("rush"):
            return "normal"
        return v if v in SPEED_RATE else "normal"

    def walk_rate(self):
        return SPEED_RATE[self.speed_mode()]

    def set_speed(self, v):
        self.cfg["speed"] = v
        self.rush_left = random.randint(3, 5)
        self.save()
        if self.roam_mode() == "stay":
            self.say("記住了，不過我現在待在原地喔", 3)
            return
        if self.state in ("idle", "happy") and not self.is_sitting() and not self.needy() and not self.pomo_working():
            self.set_pose("walk")                           # 馬上走一段，選了就看得到差別
        self.say({"normal": "好，照平常的速度走", "fast": "好，我走快一點", "rush": "我要暴走了！"}[v], 3)

    def set_roam(self, mode):
        """活動範圍：stay 原地／bottom 螢幕底部左右走／screen 整個螢幕到處晃"""
        self.cfg["roam"] = mode
        self.cfg["walk"] = mode != "stay"                  # 舊欄位也同步，免得舊版設定對不上
        if mode == "screen":
            self.rest_y = self.y
        if self.state == "walk":
            self.go_idle()
        if mode != "screen" and abs(self.y - self.floor()) > 2 and self.state not in ("drag", "air", "crouch"):
            self.state = "air"                              # 離開全螢幕模式：從現在的高度落回螢幕底下
            self.vy = 0.0
        self.save()
        self.say({"stay": "好，我乖乖待在這裡", "bottom": "好，我在螢幕底下走走",
                  "screen": "好，整個螢幕都是我的地盤！"}[mode], 3)

    # ---------- 定時提醒 ----------
    def remind_init(self):
        now = time.time()
        old = int(self.cfg.get("remind") or 0)          # 舊版只有「每幾分鐘提醒喝水」，沿用成喝水那一項
        rs = self.cfg.get("reminders")
        rs = rs if isinstance(rs, dict) else {}
        for k, d in REMINDERS.items():
            r = rs.get(k) if isinstance(rs.get(k), dict) else {}
            on, mins = r.get("on"), r.get("mins")
            if on is None:
                on = (k == "water" and old > 0)
            if not (isinstance(mins, (int, float)) and 1 <= mins <= 480):
                mins = old if (k == "water" and old > 0) else d["mins"]
            rs[k] = {"on": bool(on), "mins": int(mins)}
            if k == "custom":
                rs[k]["text"] = str(r.get("text") or d["text"])[:30]
        self.cfg["reminders"] = rs
        if "remind_on" not in self.cfg:
            self.cfg["remind_on"] = old > 0
        self.rem_next = {k: now + r["mins"] * 60 for k, r in rs.items()}

    def remind_tick(self, now):
        if not self.cfg.get("remind_on"):
            return
        rs = self.cfg["reminders"]
        for k, r in rs.items():
            if not r["on"] or now < self.rem_next.get(k, now + 1):
                continue
            self.rem_next[k] = now + r["mins"] * 60
            if self.pomo_working():                     # 專心的時候不打擾，這一次直接略過
                continue
            for o in rs:                                # 剛好同時到時間的，錯開一下，不要兩個泡泡互相蓋掉
                if o != k and self.rem_next.get(o, 0) < now + 15:
                    self.rem_next[o] = now + 15
            if self.state == "sleep":
                self.go_idle()
            text = r.get("text") if k == "custom" else REMINDERS[k]["text"]
            self.say(text, 8, icon=REMINDERS[k]["icon"])
            self.jump()
            break

    def set_remind_on(self):
        on = bool(self.v_remind_on.get())
        rs = self.cfg["reminders"]
        if on and not any(r["on"] for r in rs.values()):    # 還沒選要提醒什麼，直接開設定視窗
            self.v_remind_on.set(False)
            self.say("先選要提醒什麼吧", 3, icon="bell")
            self.remind_settings()
            return
        self.cfg["remind_on"] = on
        now = time.time()
        self.rem_next = {k: now + r["mins"] * 60 for k, r in rs.items()}
        self.save()
        self.say("好，我會準時提醒你" if on else "好，先不提醒了", 3, icon="bell")


    def remind_settings(self):
        if getattr(self, "rem_win", None) is not None and self.rem_win.winfo_exists():
            self.rem_win.lift()
            return
        win, box = self.card_window("定時提醒", "bell")
        self.rem_win = win
        BG = MENU_COLORS[0]
        self.cute_label(box, "要提醒哪些事？每隔幾分鐘提醒一次").grid(row=0, column=0, columnspan=3, pady=(0, 8))
        rs = self.cfg["reminders"]
        ons, mins, texts = {}, {}, {}
        for i, (k, d) in enumerate(REMINDERS.items(), start=1):
            ons[k] = tk.BooleanVar(value=rs[k]["on"])
            cell = tk.Frame(box, bg=BG)
            cell.grid(row=i, column=0, sticky="w", padx=(0, 14), pady=4)
            self.cute_check(cell, win, ons[k], T(d["label"]) + (T("：") if k == "custom" else "")).pack(side="left")
            if k == "custom":
                texts[k] = tk.StringVar(value=T(rs[k].get("text") or d["text"]))
                self.cute_entry(cell, texts[k], width=13 if LANG == "zh" else 19).pack(side="left", padx=(4, 0), ipady=2)
            mins[k] = tk.StringVar(value=str(rs[k]["mins"]))
            self.cute_stepper(box, mins[k], 1, 480).grid(row=i, column=1, pady=4)
            self.cute_label(box, "分鐘").grid(row=i, column=2, sticky="w", padx=(8, 0))
        btns = tk.Frame(box, bg=BG)
        btns.grid(row=len(REMINDERS) + 1, column=0, columnspan=3, pady=(12, 2))

        def ok(_e=None):
            new = {}
            for k in REMINDERS:
                try:
                    m = min(480, max(1, int(float(mins[k].get().strip()))))
                except ValueError:
                    m = rs[k]["mins"]                   # 填了不是數字的東西就維持原本的
                new[k] = {"on": bool(ons[k].get()), "mins": m}
                if k == "custom":
                    new[k]["text"] = (texts[k].get().strip() or REMINDERS[k]["text"])[:30]
            win.destroy()
            self.cfg["reminders"] = new
            self.cfg["remind_on"] = any(r["on"] for r in new.values())
            now = time.time()
            self.rem_next = {k: now + r["mins"] * 60 for k, r in new.items()}
            self.save()
            if self.cfg["remind_on"]:
                self.say(T("好，我會提醒你：") + T("、").join(T(REMINDERS[k]["label"]) for k, r in new.items() if r["on"]),
                         4, icon="bell")
            else:
                self.say("好，先不提醒了", 3, icon="bell")

        def reset():
            for k, d in REMINDERS.items():
                ons[k].set(k == "water")
                mins[k].set(str(d["mins"]))
            texts["custom"].set(T(REMINDERS["custom"]["text"]))

        self.cute_button(btns, "確定", ok, True).pack(side="left", padx=5)
        self.cute_button(btns, "恢復預設", reset).pack(side="left", padx=5)
        self.cute_button(btns, "取消", win.destroy).pack(side="left", padx=5)
        win.bind("<Return>", ok)
        self.card_place(win)
        win.focus_force()

    # ---------- 待辦事項 ----------
    # 每一件：{"text": 要做的事, "done": 做完了沒, "day": 做完那天}
    def todo_init(self):
        items = self.cfg.get("todos")
        self.cfg["todos"] = [t for t in items if isinstance(t, dict) and str(t.get("text", "")).strip()] \
            if isinstance(items, list) else []
        self.todo_nudge_t = time.time() + random.uniform(20, 40) * 60     # 剛打開先不要馬上講

    def todo_left(self):
        return [t for t in self.cfg["todos"] if not t.get("done")]

    def todo_tick(self, now):
        free = (self.state in ("idle", "walk") and self.menu is None and not self.bub_shown
                and not self.pomo_working())             # 專心的時候不打擾，等休息再說
        if not free:
            return
        if now > self.todo_nudge_t:                     # 偶爾提一下還沒做完的事，不會一直吵
            self.todo_nudge_t = now + random.uniform(60, 120) * 60
            left = self.todo_left()
            if left:
                if len(left) == 1 or random.random() < 0.5:
                    self.say(T("別忘了：") + random.choice(left)["text"], 6, icon="note")
                else:
                    self.say(T("還有 %d 件事沒做喔") % len(left), 5, icon="note")

    def todo_say(self):
        """按選單上的「待辦事項」：請它把還沒做的事念一遍（修改清單用旁邊的鉛筆）"""
        left = self.todo_left()
        if self.state == "sleep":
            self.go_idle()
        if left:
            names = T("、").join(t["text"] for t in left[:3]) + (T("等") if len(left) > 3 else "")
            self.say(T("還有 %d 件事：%s") % (len(left), names), 6, icon="note")
        elif self.cfg["todos"]:
            self.say("今天的事都做完了，好棒", 3, icon="star")
        else:
            self.say("目前沒有待辦事項，按鉛筆可以新增", 4, icon="note")

    def todo_done(self, t, done):
        t["done"] = done
        t["day"] = time.strftime("%Y-%m-%d")
        if done and not t.get("bonded"):                   # 同一件取消再勾回來不會重複加
            t["bonded"] = True
            self.bond_add("todo")
        self.save()
        if not done:
            return
        if self.state == "sleep":
            self.go_idle()
        if not self.todo_left():
            self.say("今天的事都做完了，辛苦了", 4, icon="star")
        else:
            self.say(random.choice(("好棒！完成了", "做完一件了，好厲害", "太好了，又少一件")), 3, icon="star")
        self.jump()

    def todo_window(self):
        if getattr(self, "todo_win", None) is not None and self.todo_win.winfo_exists():
            self.todo_win.lift()
            return
        BG, EDGE, FG, HOVER, PINK, SOFT, LINE = MENU_COLORS
        win, box = self.card_window("待辦事項", "note")
        self.todo_win = win
        lst = tk.Frame(box, bg=BG)
        lst.pack(fill="x")
        font = (UI_FONT, 11)

        def draw():
            for w in lst.winfo_children():
                w.destroy()
            items = sorted(self.cfg["todos"], key=lambda t: bool(t.get("done")))   # 做完的排到最後面
            if not items:
                self.cute_label(lst, "目前沒有待辦事項，在下面加一件吧", small=True, fg="#b39a8c").pack(pady=(2, 8))
            for t in items:
                done = bool(t.get("done"))
                row = tk.Frame(lst, bg=BG)
                row.pack(fill="x", pady=2)
                chk = tk.Label(row, image=win.img("box_on" if done else "box_off"), bg=BG, bd=0, cursor="hand2")
                chk.pack(side="left")
                txt = tk.Label(row, text=t["text"], bg=BG, fg="#b39a8c" if done else FG, cursor="hand2",
                               font=font + (("overstrike",) if done else ()), anchor="w", wraplength=260,
                               justify="left")
                txt.pack(side="left", padx=(8, 0))
                for w in (chk, txt):
                    w.bind("<Button-1>", lambda _e, t=t: (self.todo_done(t, not t.get("done")), draw()))
                rm = tk.Label(row, text="✕", bg=BG, fg="#c9b5a8", cursor="hand2", font=(UI_FONT, 10))
                rm.pack(side="right", padx=(10, 0))
                rm.bind("<Enter>", lambda _e, w=rm: w.config(fg=PINK))
                rm.bind("<Leave>", lambda _e, w=rm: w.config(fg="#c9b5a8"))
                rm.bind("<Button-1>", lambda _e, t=t: (self.cfg["todos"].remove(t), self.save(), draw()))

        draw()
        tk.Frame(box, bg=LINE, height=2).pack(fill="x", pady=(8, 8))
        add = tk.Frame(box, bg=BG)
        add.pack(fill="x")
        v_text = tk.StringVar()
        e_text = self.cute_entry(add, v_text, width=24)
        e_text.pack(side="left", ipady=3)

        def do_add(_e=None):
            text = v_text.get().strip()[:40]
            if not text:
                e_text.focus_set()
                return
            self.cfg["todos"].append({"text": text, "done": False})
            self.save()
            v_text.set("")
            e_text.focus_set()
            draw()

        self.cute_button(add, "加入", do_add, True).pack(side="left", padx=(10, 0))
        e_text.bind("<Return>", do_add)
        btns = tk.Frame(box, bg=BG)
        btns.pack(pady=(12, 2))

        def clear_done():
            self.cfg["todos"] = [t for t in self.cfg["todos"] if not t.get("done")]
            self.save()
            draw()

        self.cute_button(btns, "清除已完成", clear_done).pack(side="left", padx=5)
        self.cute_button(btns, "關閉", win.destroy).pack(side="left", padx=5)
        self.card_place(win)
        win.focus_force()
        e_text.focus_set()

    def apply_lang(self):
        global LANG
        LANG = self.cfg.get("lang") if self.cfg.get("lang") in ("zh", "en") else system_lang()

    def pet_name(self):
        """她的名字：沒取過就用預設（中文 Orm喵、英文 Orm Meow）；名字是 Orm喵 時，英文版也叫 Orm Meow（使用者 2026-11-22 要求）"""
        n = (self.cfg.get("name") or "").strip() or DEFAULT_NAME
        return DEFAULT_NAME_EN if LANG == "en" and n == DEFAULT_NAME else n

    def set_lang(self, v):
        self.cfg["lang"] = v
        self.apply_lang()
        self.save()
        self.say("好，我說中文" if v == "zh" else "OK, I'll speak English", 3)

    def set_auto(self):
        want = bool(self.v_auto.get())
        try:
            now = auto_turn(want)
            self.v_auto.set(now)
            if want and now:
                self.say("以後開機我就會出現", 3)
            elif want:                                     # 商店版：使用者在工作管理員關掉的，程式不能自己打開
                self.say("請到工作管理員的「啟動應用程式」\n把我打開", 6)
        except Exception:
            self.v_auto.set(auto_on())
            self.say("設定失敗了", 3)

    def save(self):
        self.cfg["x"] = int(self.x)
        self.cfg["care_t"] = time.time()
        st = self.cfg.get("stats")
        if isinstance(st, dict):
            # 原地四捨五入，不要換成新的字典：餵食時會先存檔（加親密度）再加數值，換掉的話加的那份就不見了（2026-11-22 修正）
            for k in st:
                st[k] = round(float(st[k]), 2)
        try:
            os.makedirs(DATA_DIR, exist_ok=True)
            tmp = CFG + ".tmp"                  # 先寫到旁邊再換過去：存到一半關機，原本的紀錄也不會壞掉
            with open(tmp, "w", encoding="utf-8") as f:
                json.dump(self.cfg, f, ensure_ascii=False)
            os.replace(tmp, CFG)
        except Exception:
            pass

    def quit(self):
        if not self.selftest:
            self.save()
        self.root.destroy()

    # ---------- 自我測試（開發用） ----------
    def run_selftest(self):
        combos = sorted(self.frames) or ["doll"]
        print("frames:", len(self.frames), flush=True)
        sheet = Image.new("RGB", (len(combos) * (self.w + 6), 2 * (self.h + 6)), (90, 140, 200))
        for row, face in enumerate((-1, 1)):
            for col, kw in enumerate(combos):
                self.face, self.front = face, False
                im = ImageTk.getimage(self.frame(kw)).convert("RGB")
                sheet.paste(im, (col * (self.w + 6) + 3, row * (self.h + 6) + 3))
        self.face = -1
        out = [a for a in sys.argv if a.lower().endswith(".png")]
        if out:
            sheet.save(out[0])
        def fake_click():
            self.drag = (0, 0, self.x, self.y, False)
            self.on_release(None)

        def fake_drag():
            self.state = "drag"
            self.root.after(200, lambda: setattr(self, "state", "air"))
        def fake_name():
            self.cfg["name"] = "測試"
            self.ask_name()
            self.root.after(150, self.name_win.destroy)
            self.edit_intro()
            self.root.after(200, self.intro_win.destroy)
            self.introduce()
            got = []
            for _ in range(40):                       # 測試：隨機挑句不會連續重複、也不會超過 INTRO_MAX 句
                got.append(self.pick_line())
            print("pick_line:", len(set(got)), "kinds,", "no repeat:", all(a != b for a, b in zip(got, got[1:])),
                  "max lines:", len(self.intro_lines()), flush=True)

        def fake_menu():
            class E:
                x_root, y_root = 500, 900
            try:
                want_sys = any(a.lower().endswith("sysmenu.png") for a in sys.argv)   # 測試用：檔名含 sys 就把「系統設定」展開
                self.on_menu(E)
                if want_sys:
                    self.on_menu(E, True)
            except Exception:
                import traceback
                print(traceback.format_exc(), flush=True)
            shot =[a for a in sys.argv if a.lower().endswith("menu.png")]

            def grab():
                print("menu test:", bool(shot), self.menu is not None, flush=True)
                if shot and self.menu is not None:
                    from PIL import ImageGrab
                    m = self.menu
                    x, y = m.winfo_rootx(), m.winfo_rooty()
                    ImageGrab.grab((x - 6, y - 6, x + m.winfo_width() + 6, y + m.winfo_height() + 6)).save(shot[0])
                self.close_menu()
            self.root.after(400, grab)
            self.root.after(800, self.quit)
        def grab_bubble():
            shot = [a for a in sys.argv if a.lower().endswith("bubble.png")]
            if shot:
                from PIL import ImageGrab
                if self.state != "sleep":
                    self.say("今天工作辛苦啦", 5)
                self.bub.update()
                x, y = self.bub.winfo_rootx(), self.bub.winfo_rooty()
                ImageGrab.grab((x - 20, y - 12, x + self.bub.winfo_width() + 20, int(self.y + self.h))).save(shot[0])
        self.root.after(2350 if any(a.endswith("sleepbubble.png") for a in sys.argv) else 1200, grab_bubble)
        def fake_remind():
            dlg = [a for a in sys.argv if a.lower().endswith("remindset.png")]
            if not dlg:
                return
            self.cfg["reminders"]["eyes"]["on"] = True       # 測試用：讓截圖看得出有勾選
            self.remind_settings()
            def grab_dlg():
                from PIL import ImageGrab
                w = self.rem_win
                w.update()
                x, y = w.winfo_rootx(), w.winfo_rooty()
                ImageGrab.grab((x - 12, y - 12, x + w.winfo_width() + 12, y + w.winfo_height() + 12)).save(dlg[0])
                w.destroy()
                self.cfg["reminders"]["eyes"]["on"] = False
            self.root.after(500, grab_dlg)
        self.root.after(1300, fake_remind)

        def fake_name_intro():                  # 測試用：分別截取取名字、說說話視窗
            from PIL import ImageGrab
            for tag, opener, attr in (("nameset.png", self.ask_name, "name_win"),
                                      ("introset.png", self.edit_intro, "intro_win"),
                                      ("todoset.png", self.todo_window, "todo_win")):
                dlg = [a for a in sys.argv if a.lower().endswith(tag)]
                if not dlg:
                    continue
                opener()
                w = getattr(self, attr)

                def grab(w=w, out=dlg[0]):
                    w.update()
                    x, y = w.winfo_rootx(), w.winfo_rooty()
                    ImageGrab.grab((x - 12, y - 12, x + w.winfo_width() + 12, y + w.winfo_height() + 12)).save(out)
                    w.destroy()
                self.root.after(500, grab)
        self.root.after(1300, fake_name_intro)

        def fake_remind_fire():
            import copy
            saved = copy.deepcopy((self.cfg["remind_on"], self.cfg["reminders"]))
            self.cfg["remind_on"] = True
            for k in self.cfg["reminders"]:
                self.cfg["reminders"][k]["on"] = True
                self.rem_next[k] = 0
            texts = []
            orig = self.say
            self.say = lambda text, secs=3.0, icon=None: texts.append((text, icon))
            t0 = time.time()
            for i in range(5):
                self.remind_tick(t0 + i * 16)
            self.say = orig
            print("remind fired:", texts, flush=True)
            self.cfg["remind_on"], self.cfg["reminders"] = saved
        self.root.after(900, fake_remind_fire)

        def fake_care():
            self.cfg["stats"] = {"food": 62.0, "water": 24.0, "play": 88.0}
            before = dict(self.cfg["stats"])
            self.care_do("water")
            self.care_t -= 3600                 # 假裝過了一小時
            self.care_ask_t = 0
            self.care_tick(time.time())
            print("care:", before, "->", {k: round(v) for k, v in self.cfg["stats"].items()}, flush=True)
        self.root.after(1500, fake_care)

        def fake_pomo():
            shot = [a for a in sys.argv if a.lower().endswith("pomo.png")]
            dlg = [a for a in sys.argv if a.lower().endswith("pomoset.png")]
            if dlg:                                         # 截時間設定視窗
                self.pomo_settings()
                def grab_dlg():
                    from PIL import ImageGrab
                    w = self.pomo_win
                    w.update()
                    x, y = w.winfo_rootx(), w.winfo_rooty()
                    ImageGrab.grab((x - 12, y - 12, x + w.winfo_width() + 12, y + w.winfo_height() + 12)).save(dlg[0])
                    w.destroy()
                self.root.after(500, grab_dlg)
            if not shot:
                return
            self.pomo_start()
            self.pomo["end"] = time.time() + 1.2            # 假裝專心時間快到了
            def grab(tag):
                from PIL import ImageGrab
                self.root.update()
                x0 = min(self.bub.winfo_rootx(), self.pchip.winfo_rootx(), int(self.x)) - 10
                x1 = max(self.bub.winfo_rootx() + self.bub.winfo_width(), int(self.x + self.w)) + 10
                y0 = (self.bub.winfo_rooty() if self.bub_shown else self.pchip.winfo_rooty()) - 10
                ImageGrab.grab((x0, y0, x1, int(self.y + self.h))).save(shot[0][:-4] + tag + ".png")
                print("pomo:", tag, self.pomo and self.pomo["phase"], self.pomo_left(), self.pomo_today()["n"], flush=True)
            self.root.after(400, lambda: grab("_1"))
            self.root.after(1800, lambda: grab("_2"))
            self.root.after(2500, lambda: grab("_3"))
        self.root.after(100, fake_pomo)
        self.root.after(2650, fake_menu)
        steps = [(300, lambda: self.jump()), (700, fake_name), (1000, fake_click), (1300, fake_drag),
                 (1700, lambda: self.choose_next()),
                 (2000, self.go_sleep), (2600, self.toggle_sleep),
                 (3000, lambda: print("selftest ok", self.state, len(self.cache), flush=True)),
                 ]
        for ms, fn in steps:
            self.root.after(ms, fn)


_LOCK = []


def single_instance():
    """同時只能開一隻：Windows 用 Mutex，Mac 鎖住資料夾裡的一個小檔案"""
    if IS_WIN:
        ctypes.windll.kernel32.CreateMutexW(None, False, "DesktopPet_Ling_Mutex" if LING else "DesktopPet_Orm_Mutex")
        return ctypes.windll.kernel32.GetLastError() != 183
    try:
        import fcntl
        os.makedirs(DATA_DIR, exist_ok=True)
        f = open(os.path.join(DATA_DIR, ".lock"), "w")
        fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
        _LOCK.append(f)
        return True
    except OSError:
        return False
    except Exception:
        return True


def main():
    if IS_WIN:
        try:
            ctypes.windll.shcore.SetProcessDpiAwareness(1)
        except Exception:
            pass
    selftest = "--selftest" in sys.argv
    if IS_WIN and not selftest and running_inside_zip():
        # 在 zip 裡直接雙擊：Windows 只是暫時解到暫存資料夾，「開機自動出現」會記到會被清掉的位置 → 請先解壓縮
        zh = (ctypes.windll.kernel32.GetUserDefaultUILanguage() & 0x3FF) == 0x04
        msg = ("請先把 zip 解壓縮，再打開裡面的 OrmMeow.exe。\n\n在 zip 檔上按右鍵 →「解壓縮全部」。" if zh else
               "Please extract the zip first, then open OrmMeow.exe inside it.\n\nRight-click the zip file → \"Extract All\".")
        ctypes.windll.user32.MessageBoxW(None, msg, "Orm喵" if zh else "Orm Meow", 0x40)
        return
    if not selftest and not single_instance():   # 已經有一隻在跑了
        return
    Pet(selftest=selftest).root.mainloop()


if __name__ == "__main__":
    main()
