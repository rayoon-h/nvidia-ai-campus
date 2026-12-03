# 캐릭터 12종 × 색 3가지의 SVG를 만들어 JS 배열로 출력합니다(public/index.html에 넣는 용도).
import json
O='#3A2A20'
BODY='M20 6c8 0 13 6 13 14v7c0 5-5 8-13 8S7 32 7 27v-7C7 12 12 6 20 6z'
def feet(c): return f'<ellipse cx="14" cy="35.5" rx="4.2" ry="2.4" fill="{c}" stroke="{O}" stroke-width="1.6"/><ellipse cx="26" cy="35.5" rx="4.2" ry="2.4" fill="{c}" stroke="{O}" stroke-width="1.6"/>'
def body(c, d=BODY): return f'<path d="{d}" fill="{c}" stroke="{O}" stroke-width="1.6" stroke-linejoin="round"/>'
def eyes(y=20): return f'<circle cx="14.5" cy="{y}" r="1.9" fill="#2B1D14"/><circle cx="25.5" cy="{y}" r="1.9" fill="#2B1D14"/><circle cx="15.1" cy="{y-0.6:.1f}" r="0.6" fill="#fff"/><circle cx="26.1" cy="{y-0.6:.1f}" r="0.6" fill="#fff"/>'
def cheeks(y=24, col='#FF8FA3'): return f'<ellipse cx="10.8" cy="{y}" rx="2.3" ry="1.4" fill="{col}" opacity="0.7"/><ellipse cx="29.2" cy="{y}" rx="2.3" ry="1.4" fill="{col}" opacity="0.7"/>'
def line(d, col=O, w=1.4): return f'<path d="{d}" fill="none" stroke="{col}" stroke-width="{w}" stroke-linecap="round" stroke-linejoin="round"/>'
def shape(d, c, w=1.6): return f'<path d="{d}" fill="{c}" stroke="{O}" stroke-width="{w}" stroke-linejoin="round"/>'
def tail(d, c): return line(d, O, 6.2) + line(d, c, 3.4)
W='M17.8 23.6q1.1 1.1 2.2 0q1.1 1.1 2.2 0'

def cat(c, s): return tail('M32 29q7-1 5-9',c)+shape('M9 14L10 3l8 5z',c)+shape('M31 14L30 3l-8 5z',c)+feet(c)+body(c)+'<path d="M11.3 10l0.7-4 3.5 2.4z" fill="#FF9FB0"/><path d="M28.7 10l-0.7-4-3.5 2.4z" fill="#FF9FB0"/>'+line('M17 8.5v3M20 8v3.5M23 8.5v3',s,1.6)+eyes()+cheeks()+'<path d="M19.2 22h1.6l-0.8 1z" fill="#FF7E9A"/>'+line(W)+line('M7.5 21.5h3M7.5 24h3M29.5 21.5h3M29.5 24h3',O,0.9)
def dog(c, e): return f'<circle cx="33.5" cy="27" r="3" fill="{c}" stroke="{O}" stroke-width="1.6"/>'+feet(c)+body(c)+f'<ellipse cx="8.5" cy="16" rx="4" ry="7.5" fill="{e}" stroke="{O}" stroke-width="1.6" transform="rotate(12 8.5 16)"/><ellipse cx="31.5" cy="16" rx="4" ry="7.5" fill="{e}" stroke="{O}" stroke-width="1.6" transform="rotate(-12 31.5 16)"/>'+eyes()+cheeks()+'<ellipse cx="20" cy="22.8" rx="2" ry="1.4" fill="#2B1D14"/>'+line('M20 24.2v1.2M17.6 26q2.4 1.8 4.8 0')+f'<path d="M19 26.8h2v1.700a1 1 0 0 1-2 0z" fill="#FF7E9A" stroke="{O}" stroke-width="0.8"/>'
def rabbit(c, s): return f'<ellipse cx="14" cy="5.5" rx="3.6" ry="8" fill="{c}" stroke="{O}" stroke-width="1.6"/><ellipse cx="27" cy="7" rx="3.6" ry="8" fill="{c}" stroke="{O}" stroke-width="1.6" transform="rotate(28 27 12)"/><ellipse cx="14" cy="5.5" rx="1.5" ry="5" fill="#FFB7C8"/><circle cx="33" cy="29" r="2.6" fill="#fff" stroke="{O}" stroke-width="1.4"/>'+feet(c)+body(c)+eyes()+cheeks()+'<path d="M19.3 22h1.4l-0.7 0.9z" fill="#FF7E9A"/>'+line('M18.5 23.8q1.5 1.3 3 0')
def bear(c, s): return f'<circle cx="10" cy="9" r="4.6" fill="{c}" stroke="{O}" stroke-width="1.6"/><circle cx="30" cy="9" r="4.6" fill="{c}" stroke="{O}" stroke-width="1.6"/><circle cx="10" cy="9" r="2.1" fill="{s}"/><circle cx="30" cy="9" r="2.1" fill="{s}"/>'+feet(c)+body(c)+f'<ellipse cx="20" cy="24.5" rx="5.5" ry="4" fill="{s}"/>'+eyes(19.5)+cheeks(25)+'<ellipse cx="20" cy="23" rx="1.8" ry="1.2" fill="#2B1D14"/>'+line('M20 24.2v1.3M18.2 26q1.8 1.3 3.6 0')
def fox(c, s): return f'<ellipse cx="34" cy="27" rx="4" ry="6.5" fill="{c}" stroke="{O}" stroke-width="1.6" transform="rotate(-32 34 27)"/><circle cx="36.8" cy="22.3" r="2.2" fill="#FFF6EA"/>'+shape('M8 14L9 2l9 6z',c)+shape('M32 14L31 2l-9 6z',c)+f'<path d="M9 2l-0.4 4.5 3.6-2.2z" fill="{O}"/><path d="M31 2l0.4 4.5-3.6-2.2z" fill="{O}"/>'+feet(O)+body(c)+'<path d="M7.8 23.5c4-1.5 7.2 2.5 12.2 2.5s8.2-4 12.2-2.5V27c0 4.6-4.700 7.2-12.2 7.2S7.8 31.6 7.8 27z" fill="#FFF6EA"/>'+eyes(19.5)+'<ellipse cx="20" cy="24" rx="1.7" ry="1.2" fill="#2B1D14"/>'+line('M18.2 26.6q1.8 1.3 3.6 0')
def panda(c, d): return f'<circle cx="10" cy="9" r="4.6" fill="{d}"/><circle cx="30" cy="9" r="4.6" fill="{d}"/>'+feet(d)+body(c)+f'<ellipse cx="14.3" cy="20" rx="3.5" ry="4.3" fill="{d}" transform="rotate(14 14.3 20)"/><ellipse cx="25.7" cy="20" rx="3.5" ry="4.3" fill="{d}" transform="rotate(-14 25.7 20)"/><circle cx="14.8" cy="19.6" r="1.3" fill="#fff"/><circle cx="25.2" cy="19.6" r="1.3" fill="#fff"/>'+cheeks(26)+'<ellipse cx="20" cy="24.2" rx="1.6" ry="1.1" fill="#2B1D14"/>'+line('M18.3 26.3q1.7 1.2 3.4 0')
def hamster(c, s): return f'<circle cx="11" cy="8.5" r="3.5" fill="{s}" stroke="{O}" stroke-width="1.6"/><circle cx="29" cy="8.5" r="3.5" fill="{s}" stroke="{O}" stroke-width="1.6"/>'+feet('#FFD9B0')+body(c)+f'<path d="M20 6.8c7.5 0 12.2 5.5 12.2 12.700-4-3.2-7.700-4.2-12.2-4.2s-8.2 1-12.2 4.2C7.8 12.3 12.5 6.8 20 6.8z" fill="{s}"/><ellipse cx="11" cy="25" rx="4.3" ry="3.5" fill="#fff" opacity="0.9"/><ellipse cx="29" cy="25" rx="4.3" ry="3.5" fill="#fff" opacity="0.9"/>'+eyes(20.5)+cheeks(25.5)+'<path d="M19.3 22.6h1.4l-0.7 0.9z" fill="#FF7E9A"/>'+line(W.replace('23.6','24.3'))+f'<circle cx="17" cy="29.5" r="1.8" fill="#FFD9B0" stroke="{O}" stroke-width="1"/><circle cx="23" cy="29.5" r="1.8" fill="#FFD9B0" stroke="{O}" stroke-width="1"/>'
def dino(c, s): return tail('M32 30q7 1 6-6',c)+shape('M14.5 8l2.5-5 2 4.3zM18.5 6.5l2.5-5 2 4.8zM23 7.5l2.5-4.5 1.8 5z',s,1.4)+feet(c)+body(c)+'<ellipse cx="20" cy="29.5" rx="7" ry="4.6" fill="#fff" opacity="0.8"/>'+eyes()+cheeks()+'<circle cx="18.8" cy="22.3" r="0.5" fill="#2B1D14"/><circle cx="21.2" cy="22.3" r="0.5" fill="#2B1D14"/>'+line('M17.5 24.2q2.5 2 5 0')+f'<path d="M22.2 24.700l0.9 1.3 0.3-1.700z" fill="#fff" stroke="{O}" stroke-width="0.6"/>'
def pudding(c, s): return feet(c)+body(c)+f'<path d="M20 6.8c7.5 0 12.2 5.5 12.2 12.4-1.8 1.6-2.9-0.9-4.700 0.5s-3 1.1-4.8-0.3-3.4-1-5.2 0.4-3.5 1-5.3-0.5c-1.6-1.3-2.8 1-4.4-0.1C7.8 12.3 12.5 6.8 20 6.8z" fill="{s}"/>'+line('M20 6.5q0.5-3 3-4.5','#3F7A2E',1.3)+f'<circle cx="20" cy="6" r="2.700" fill="#F0425A" stroke="{O}" stroke-width="1.2"/><circle cx="19.2" cy="5.2" r="0.700" fill="#fff" opacity="0.8"/>'+eyes(24)+cheeks(27.5)+line('M18.5 27q1.5 1.3 3 0')
def rice(c, s): return feet(c)+body(c,'M20 5c3 0 5 2 7 5l6 12c2 5-1 13-13 13S5 27 7 22l6-12c2-3 4-5 7-5z')+f'<path d="M11.5 27.5h17v6q-8.5 2.3-17 0z" fill="{s}" stroke="{O}" stroke-width="1.2" stroke-linejoin="round"/>'+line('M12.8 19.5q1.700-1.8 3.4 0M23.8 19.5q1.700-1.8 3.4 0',O,1.6)+cheeks(22.5)+line('M18.8 23q1.2 1 2.4 0')
def berry(c, s): return feet(c)+body(c,'M20 8c9 0 14 5 13 13-1 8-6 14-13 14S8 29 7 21C6 13 11 8 20 8z')+shape('M20 9l-7-4.5 2.5 5.5-6.5 0.5 7 2.8zM20 9l7-4.5-2.5 5.5 6.5 0.5-7 2.8z','#5CC752',1.3)+line('M20 9V5','#3F7A2E',1.6)+''.join(f'<ellipse cx="{x}" cy="{y}" rx="0.700" ry="1.1" fill="{s}"/>' for x,y in [(11,17),(29,17),(20,15.5),(12,29),(28,29),(20,31.5),(9.5,23.5),(30.5,23.5)])+eyes(21)+cheeks(25,'#FFD0D8')+line('M18 24.5q2 1.8 4 0')
def cloud(c, s): return feet(c)+body(c,'M11 33.5c-5 0-8-3.5-8-7.5 0-3.5 2.5-6.5 6-7C9.5 12.5 14 8 20 8s10.5 4.5 11 11c3.5 0.5 6 3.5 6 7 0 4-3 7.5-8 7.5z')+line('M12 14q3-4 8-4','#fff',1.8)+eyes(22)+cheeks(26,'#FFB7C8')+line('M18.5 25.5q1.5 1.3 3 0')

TYPES=[
 ('치즈냥',cat,[('#FFB95E','#E08A2E'),('#B9C0CC','#8C95A3'),('#FFF6EA','#E3D2BC')]),
 ('멍뭉이',dog,[('#F3E3C3','#A9714B'),('#FFFFFF','#4A3A30'),('#D9A679','#7A4B2A')]),
 ('토실이',rabbit,[('#CDB8F5',''),('#FFC2D4',''),('#BDEBD9','')]),
 ('곰돌이',bear,[('#B9825A','#F1D3B0'),('#F2D6A8','#FFF1D6'),('#8E9AAF','#D5DBE6')]),
 ('여우비',fox,[('#FF8A3D',''),('#C9CED8',''),('#E0574F','')]),
 ('판다롱',panda,[('#FFFFFF','#2B1D14'),('#FFFFFF','#7A4B2A'),('#FFFFFF','#4D6FB3')]),
 ('볼빵이',hamster,[('#FFF1DC','#F6A95B'),('#FFF8F0','#B9B2A6'),('#FFF1F6','#E7A9CC')]),
 ('아기공룡',dino,[('#8FDCC0','#4FB894'),('#B7A6F2','#7C68D6'),('#FFC27A','#E8872E')]),
 ('푸딩이',pudding,[('#FFE08A','#B5672A'),('#FFC9DA','#D9567A'),('#C8E6A0','#5E8C3A')]),
 ('주먹밥',rice,[('#FFFDF6','#2F3B2F'),('#FFE9B8','#2F3B2F'),('#FFD6DE','#2F3B2F')]),
 ('딸기콩',berry,[('#FF6B81','#FFE9A8'),('#FFB347','#FFF3C4'),('#9B7BFF','#E6DCFF')]),
 ('몽실이',cloud,[('#DDF1FF',''),('#FFE1EC',''),('#FFF3B8','')]),
]
def all_looks():
    svgs=[]; cols=[]
    for name,fn,vs in TYPES:
        for c,s in vs:
            svgs.append(fn(c,s)); cols.append(c)
    return svgs, cols
if __name__=='__main__':
    svgs,cols=all_looks()
    print('  var CH = '+json.dumps(svgs,ensure_ascii=False)+';')
    print('  var CHC = '+json.dumps(cols)+';')
    print('  var CHN = '+json.dumps([t[0] for t in TYPES],ensure_ascii=False)+';')
