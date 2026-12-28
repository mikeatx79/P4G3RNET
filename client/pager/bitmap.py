"""Fixed-width 5x7 ASCII glyphs, adapted from the MIT-licensed pagerctl
bitmap table by brAinphreAk (see THIRD_PARTY.md).
Draws through the common Pager.fill_rect API, independent of TTF/font assets.
"""

FONT = bytes.fromhex(
    "000000000000005F00000007000700147F147F14242A7F2A12231308646236495522500005030000001C2241000041221C00"
    "082A1C2A0808083E080800503000000808080808006060000020100804023E5149453E00427F400042615149462141454B31"
    "1814127F1027454545393C4A49493001710905033649494936064949291E0036360000005636000000081422411414141414"
    "41221408000201510906324979413E7E1111117E7F494949363E414141227F4141221C7F494949417F090901013E41415132"
    "7F0808087F00417F41002040413F017F081422417F404040407F0204027F7F0408107F3E4141413E7F090909063E4151215E"
    "7F09192946464949493101017F01013F4040403F1F2040201F7F2018207F63140814630304780403615149454300007F4141"
    "020408102041417F000004020102044040404040000102040020545454787F484444383844444420384444487F3854545418"
    "087E090102081454543C7F0804047800447D40002040443D00007F10284400417F40007C041804787C080404783844444438"
    "7C14141408081414187C7C080404084854545420043F4440203C4040207C1C2040201C3C4030403C44281028440C5050503C"
    "4464544C44000836410000007F0000004136080008082A1C08081C2A0808"
)
assert len(FONT) == 96 * 5

TRANSLATE = str.maketrans({
    "┌": "+", "┐": "+", "└": "+", "┘": "+", "├": "+", "┤": "+",
    "╔": "+", "╗": "+", "╚": "+", "╝": "+", "╠": "+", "╣": "+",
    "─": "-", "═": "=", "│": "|", "║": "|", "░": "#", "▒": "#",
    "▓": "#", "█": "#", "…": ".", "—": "-", "–": "-", "’": "'",
})

def draw_text(pager, x, y, text, color, scale=1):
    for ch in text.translate(TRANSLATE):
        index = ord(ch)
        if not 32 <= index < 128:
            index = ord("?")
        start = (index - 32) * 5
        for col, bits in enumerate(FONT[start:start + 5]):
            row = 0
            while row < 7:
                if not bits & (1 << row):
                    row += 1
                    continue
                end = row + 1
                while end < 7 and bits & (1 << end):
                    end += 1
                pager.fill_rect(x + col * scale, y + row * scale,
                                scale, (end - row) * scale, color)
                row = end
        x += 6 * scale
