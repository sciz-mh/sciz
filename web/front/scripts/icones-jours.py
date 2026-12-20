# Dessins des icônes des jours particuliers, en coordonnées du logo (480x288) :
# chaque icône = (fond, dessus), fond sous le logo, dessus par-dessus.
# python3 scripts/icones-jours.py > /tmp/jours.json && node scripts/icones-jours.mjs /tmp/jours.json
D = '#6b2b2b'
LEGS_W = lambda xl, yl, xr, yr: (f'<path d="M228,220 L{xl},{yl} M252,220 L{xr},{yr}" stroke="{D}" stroke-width="7" stroke-linecap="round" fill="none"/>'
                                f'<circle cx="{xl}" cy="{yl}" r="7" fill="{D}"/><circle cx="{xr}" cy="{yr}" r="7" fill="{D}"/>')

ICONS = {
'mundi_a': ('', f'''<polygon points="210,84 270,84 240,-6" fill="#e4572e" stroke="{D}" stroke-width="9" stroke-linejoin="round"/>
<path d="M226,50 L254,50 M219,70 L261,70" stroke="#f2c14e" stroke-width="7"/>
<circle cx="240" cy="-12" r="12" fill="#f2c14e" stroke="{D}" stroke-width="7"/>
<rect x="110" y="0" width="14" height="22" rx="3" fill="#2e86de" transform="rotate(25 117 11)"/>
<rect x="360" y="-10" width="14" height="22" rx="3" fill="#1b998b" transform="rotate(-30 367 1)"/>
<circle cx="70" cy="50" r="8" fill="#e4572e"/><circle cx="420" cy="42" r="8" fill="#f2c14e"/>
<rect x="150" y="-30" width="12" height="18" rx="3" fill="#c2185b" transform="rotate(-20 156 -21)"/>
<rect x="320" y="-34" width="12" height="18" rx="3" fill="#5c8001" transform="rotate(35 326 -25)"/>'''),
'mundi_b': ('', LEGS_W(212, 262, 268, 262) + f'''
<rect x="190" y="258" width="100" height="96" rx="8" fill="#ffffff" stroke="{D}" stroke-width="7"/>
<path d="M190,266 a8,8 0 0 1 8,-8 h84 a8,8 0 0 1 8,8 v18 h-100 Z" fill="#e4572e" stroke="{D}" stroke-width="7" stroke-linejoin="round"/>
<text x="240" y="344" font-size="58" font-weight="800" fill="{D}" text-anchor="middle" font-family="Inter, sans-serif">1</text>'''),
'mundi_c': ('', f'''<path d="M322,98 C318,60 300,40 300,20 M322,98 C330,60 348,30 352,0 M322,98 C346,70 380,50 398,30" stroke="{D}" stroke-width="4" fill="none"/>
<ellipse cx="300" cy="-6" rx="24" ry="30" fill="#e4572e" stroke="{D}" stroke-width="6"/>
<ellipse cx="352" cy="-26" rx="24" ry="30" fill="#f2c14e" stroke="{D}" stroke-width="6"/>
<ellipse cx="400" cy="6" rx="24" ry="30" fill="#2e86de" stroke="{D}" stroke-width="6"/>
<path d="M292,-22 q-6,8 -4,16 M344,-42 q-6,8 -4,16 M392,-10 q-6,8 -4,16" stroke="#ffffff" stroke-width="5" fill="none" stroke-linecap="round"/>'''),

'cycle_a': ('', f'''<path d="M240,82 C240,60 240,36 240,10" stroke="#3f6d1e" stroke-width="10" fill="none" stroke-linecap="round"/>
<path d="M240,44 C212,44 196,26 198,4 C222,6 238,22 240,44 Z" fill="#7fb24a" stroke="#3f6d1e" stroke-width="7" stroke-linejoin="round"/>
<path d="M240,26 C268,26 286,8 284,-16 C258,-14 242,4 240,26 Z" fill="#7fb24a" stroke="#3f6d1e" stroke-width="7" stroke-linejoin="round"/>'''),
'cycle_b': ('<g stroke="#e8a317" stroke-width="12" stroke-linecap="round">' + ''.join(
    f'<line x1="{240+135*c:.0f}" y1="{110-135*s:.0f}" x2="{240+175*c:.0f}" y2="{110-175*s:.0f}"/>'
    for c, s in [(__import__("math").cos(a), __import__("math").sin(a)) for a in [__import__("math").radians(d) for d in (10, 35, 60, 90, 120, 145, 170)]])
    + '</g><circle cx="240" cy="110" r="118" fill="#f6c445" stroke="#e8a317" stroke-width="8"/>', ''),
'cycle_c': (f'''<path d="M118,250 A170,170 0 1 1 362,250" stroke="#3f8f3a" stroke-width="16" fill="none" stroke-linecap="round"/>
<polygon points="340,232 392,240 366,286" fill="#3f8f3a"/>''', ''),

'malch_a': ('', f'''<ellipse cx="335" cy="6" rx="30" ry="20" fill="#5b5560" stroke="#3a3540" stroke-width="7"/>
<ellipse cx="370" cy="-4" rx="42" ry="26" fill="#5b5560" stroke="#3a3540" stroke-width="7"/>
<polygon points="356,22 340,60 358,58 347,92 382,46 363,48 374,22" fill="#f2c14e" stroke="{D}" stroke-width="5" stroke-linejoin="round"/>
<circle cx="100" cy="0" r="32" fill="#2b2525" stroke="{D}" stroke-width="7"/>
<text x="100" y="11" font-size="32" font-weight="800" fill="#ffffff" text-anchor="middle" font-family="Inter, sans-serif">13</text>'''),
'malch_b': ('', LEGS_W(226, 262, 254, 262) + f'''
<path d="M196,360 L196,306 A44,44 0 0 1 284,306 L284,360" stroke="{D}" stroke-width="30" fill="none"/>
<path d="M196,360 L196,306 A44,44 0 0 1 284,306 L284,360" stroke="#9aa0a8" stroke-width="18" fill="none"/>
<g fill="{D}"><circle cx="196" cy="322" r="3.5"/><circle cx="196" cy="342" r="3.5"/><circle cx="284" cy="322" r="3.5"/><circle cx="284" cy="342" r="3.5"/><circle cx="212" cy="282" r="3.5"/><circle cx="268" cy="282" r="3.5"/></g>'''),
'malch_c': ('', f'''<ellipse cx="200" cy="-18" rx="44" ry="28" fill="#5b5560" stroke="#3a3540" stroke-width="7"/>
<ellipse cx="270" cy="-28" rx="56" ry="34" fill="#5b5560" stroke="#3a3540" stroke-width="7"/>
<ellipse cx="318" cy="-10" rx="36" ry="24" fill="#5b5560" stroke="#3a3540" stroke-width="7"/>
<g fill="#5aa9e6" stroke="#2f6f9f" stroke-width="3">
<path d="M196,22 c-6,10 -6,16 0,18 c6,-2 6,-8 0,-18 Z"/><path d="M236,30 c-6,10 -6,16 0,18 c6,-2 6,-8 0,-18 Z"/>
<path d="M276,18 c-6,10 -6,16 0,18 c6,-2 6,-8 0,-18 Z"/><path d="M314,30 c-6,10 -6,16 0,18 c6,-2 6,-8 0,-18 Z"/>
<path d="M170,50 c-6,10 -6,16 0,18 c6,-2 6,-8 0,-18 Z"/><path d="M336,58 c-6,10 -6,16 0,18 c6,-2 6,-8 0,-18 Z"/></g>
<path d="M226,146 Q240,136 254,146" stroke="{D}" stroke-width="5" fill="none" stroke-linecap="round"/>'''),

'jeun_a': ('', f'''<path d="M168,246 L312,246 C306,300 174,300 168,246 Z" fill="#c9a46a" stroke="{D}" stroke-width="8" stroke-linejoin="round"/>
<path d="M190,262 C210,270 270,270 290,262" stroke="#a7814a" stroke-width="5" fill="none"/>'''),
'jeun_b': ('', f'''<rect x="202" y="172" width="76" height="24" rx="6" fill="#8a5a2b" stroke="{D}" stroke-width="6"/>
<rect x="228" y="166" width="24" height="36" rx="4" fill="none" stroke="#e0b84e" stroke-width="7"/>
<g fill="{D}"><circle cx="262" cy="184" r="3"/><circle cx="270" cy="184" r="3"/></g>
<path d="M188,176 l-14,-6 M188,192 l-14,6 M292,176 l14,-6 M292,192 l14,6" stroke="{D}" stroke-width="5" stroke-linecap="round"/>'''),
'jeun_c': ('', LEGS_W(218, 268, 262, 268) + f'''
<circle cx="240" cy="318" r="50" fill="#ffffff" stroke="#c0162c" stroke-width="9"/>
<g transform="translate(0 20) rotate(-35 240 298) translate(240 298) scale(1.25) translate(-240 -298)">
<rect x="244" y="292" width="34" height="11" rx="5" fill="#f4ead8" stroke="{D}" stroke-width="4"/>
<circle cx="281" cy="292" r="7" fill="#f4ead8" stroke="{D}" stroke-width="4"/><circle cx="281" cy="304" r="7" fill="#f4ead8" stroke="{D}" stroke-width="4"/>
<ellipse cx="226" cy="298" rx="26" ry="19" fill="#b5651d" stroke="{D}" stroke-width="5"/></g>
<line x1="205" y1="283" x2="275" y2="353" stroke="#c0162c" stroke-width="9" stroke-linecap="round"/>'''),

'sang': ('', f'''<path d="M222,134 Q240,146 258,134" stroke="{D}" stroke-width="5" fill="none" stroke-linecap="round"/>
<polygon points="223,137 237,142 229,166" fill="#ffffff" stroke="{D}" stroke-width="4" stroke-linejoin="round"/>
<polygon points="243,142 257,137 251,166" fill="#ffffff" stroke="{D}" stroke-width="4" stroke-linejoin="round"/>
<path d="M229,170 c-5,9 -5,14 0,16 c5,-2 5,-7 0,-16 Z M251,170 c-5,9 -5,14 0,16 c5,-2 5,-7 0,-16 Z" fill="#c0162c" stroke="{D}" stroke-width="3"/>
<path d="M240,262 C228,284 225,298 240,302 C255,298 252,284 240,262 Z" fill="#c0162c" stroke="{D}" stroke-width="6"/>
<path d="M176,246 C170,258 168,266 176,268 C184,266 182,258 176,246 Z M304,246 C298,258 296,266 304,268 C312,266 310,258 304,246 Z" fill="#c0162c" stroke="{D}" stroke-width="5"/>'''),
'pahak': ('', LEGS_W(212, 266, 268, 266) + f'''
<ellipse cx="240" cy="306" rx="40" ry="50" fill="#f7e3a1" stroke="{D}" stroke-width="8"/>
<path d="M202,304 L214,292 L227,304 L240,292 L253,304 L266,292 L278,304" stroke="#2e86de" stroke-width="7" fill="none" stroke-linejoin="round"/>
<circle cx="224" cy="330" r="6" fill="#e4572e"/><circle cx="256" cy="330" r="6" fill="#1b998b"/><circle cx="240" cy="272" r="6" fill="#c2185b"/>'''),
'paquerette': ('', f'''<path d="M233,236 L240,224 L247,236" stroke="{D}" stroke-width="7" fill="none" stroke-linecap="round" stroke-linejoin="round"/>
<path d="M240,232 L240,292" stroke="#3f6d1e" stroke-width="7" stroke-linecap="round"/>
<path d="M240,264 C252,254 266,256 270,262 C264,270 250,270 240,264 Z" fill="#7fb24a" stroke="#3f6d1e" stroke-width="4"/>
<circle cx="233" cy="236" r="6" fill="{D}"/><circle cx="247" cy="236" r="6" fill="{D}"/>
<g transform="translate(240 322) scale(1.2)" stroke="{D}" stroke-width="5" fill="#ffffff">
<ellipse cx="0" cy="-22" rx="9" ry="17"/><ellipse cx="0" cy="22" rx="9" ry="17"/><ellipse cx="-22" cy="0" rx="17" ry="9"/><ellipse cx="22" cy="0" rx="17" ry="9"/>
<ellipse cx="-15" cy="-15" rx="9" ry="17" transform="rotate(-45 -15 -15)"/><ellipse cx="15" cy="15" rx="9" ry="17" transform="rotate(-45 15 15)"/>
<ellipse cx="15" cy="-15" rx="9" ry="17" transform="rotate(45 15 -15)"/><ellipse cx="-15" cy="15" rx="9" ry="17" transform="rotate(45 -15 15)"/>
<circle cx="0" cy="0" r="11" fill="#f2c14e"/></g>'''),
'alouine': ('', LEGS_W(233, 252, 247, 252) + f'''
<rect x="235" y="248" width="10" height="24" rx="3" fill="#3f6d1e" stroke="{D}" stroke-width="3"/>
<ellipse cx="240" cy="308" rx="60" ry="42" fill="#e87722" stroke="{D}" stroke-width="8"/>
<path d="M222,270 C206,296 206,320 224,346 M258,270 C274,296 274,320 256,346" stroke="{D}" stroke-width="5" fill="none"/>
<polygon points="212,302 230,302 221,286" fill="#2b2525"/><polygon points="250,302 268,302 259,286" fill="#2b2525"/>
<path d="M210,320 L220,328 L230,320 L240,328 L250,320 L260,328 L270,320" stroke="#2b2525" stroke-width="5" fill="none" stroke-linejoin="round"/>'''),
'noel': ('', f'''<path d="M190,90 C186,40 212,4 256,0 C294,-2 326,16 342,46 L322,56 C314,42 304,34 294,32 C298,52 296,72 294,90 Z" fill="#c62828" stroke="{D}" stroke-width="8" stroke-linejoin="round"/>
<path d="M214,60 C220,34 236,20 254,16" stroke="#e35151" stroke-width="6" fill="none" stroke-linecap="round"/>
<rect x="180" y="80" width="120" height="28" rx="14" fill="#ffffff" stroke="{D}" stroke-width="7"/>
<circle cx="336" cy="60" r="17" fill="#ffffff" stroke="{D}" stroke-width="7"/>'''),
'silence': ('', f'''<rect x="208" y="141" width="62" height="18" rx="7" fill="#ecd9bc" stroke="{D}" stroke-width="6" transform="rotate(18 239 150)"/>
<rect x="208" y="141" width="62" height="18" rx="7" fill="#ecd9bc" stroke="{D}" stroke-width="6" transform="rotate(-18 239 150)"/>'''),
'obscurite': ('<circle cx="240" cy="130" r="160" fill="#2b2540"/>', f'''<circle cx="372" cy="-4" r="30" fill="#f2e7c9"/><circle cx="388" cy="-14" r="27" fill="#2b2540"/>
<circle cx="130" cy="-6" r="4" fill="#f2e7c9"/><circle cx="96" cy="40" r="3" fill="#f2e7c9"/><circle cx="170" cy="-24" r="3" fill="#f2e7c9"/>'''),
'folie': ('', f'''<g stroke="{D}" stroke-width="4" fill="#ffffff"><circle cx="223" cy="115" r="15"/><circle cx="251" cy="115" r="15"/></g>
<path d="M223,115 a3,3 0 1,1 3,3 a6,6 0 1,1 -6,-6 a9,9 0 1,1 9,9" stroke="{D}" stroke-width="3.5" fill="none"/>
<path d="M251,115 a3,3 0 1,0 -3,3 a6,6 0 1,0 6,-6 a9,9 0 1,0 -9,9" stroke="{D}" stroke-width="3.5" fill="none"/>
<path d="M160,10 l6,14 l14,6 l-14,6 l-6,14 l-6,-14 l-14,-6 l14,-6 Z" fill="#f2c14e" stroke="{D}" stroke-width="4" stroke-linejoin="round"/>
<path d="M330,-10 l5,11 l11,5 l-11,5 l-5,11 l-5,-11 l-11,-5 l11,-5 Z" fill="#c2185b" stroke="{D}" stroke-width="4" stroke-linejoin="round"/>'''),
}

# Objets portés : dessinés DERRIÈRE le logo, le haut caché sous le corps, sans pattes.
ICONS.update({
'pahak': (f"""<defs><clipPath id="oeuf"><ellipse cx="240" cy="286" rx="44" ry="56"/></clipPath></defs>
<ellipse cx="240" cy="286" rx="44" ry="56" fill="#fbe8a6"/>
<g clip-path="url(#oeuf)">
<rect x="190" y="256" width="100" height="22" fill="#5aa9e6"/>
<path d="M190,267 l10,-8 l10,8 l10,-8 l10,8 l10,-8 l10,8 l10,-8 l10,8 l10,-8 l10,8" stroke="#ffffff" stroke-width="4" fill="none"/>
<rect x="190" y="292" width="100" height="20" fill="#f08bb4"/>
<circle cx="212" cy="302" r="4" fill="#ffffff"/><circle cx="232" cy="302" r="4" fill="#ffffff"/><circle cx="252" cy="302" r="4" fill="#ffffff"/><circle cx="272" cy="302" r="4" fill="#ffffff"/>
<rect x="190" y="322" width="100" height="10" fill="#7fb24a"/></g>
<ellipse cx="240" cy="286" rx="44" ry="56" fill="none" stroke="{D}" stroke-width="8"/>
<path d="M216,250 C222,240 230,236 236,236" stroke="#ffffff" stroke-width="5" fill="none" stroke-linecap="round" opacity="0.8"/>""", ''),
'paquerette': (f"""<path d="M240,200 C244,232 236,256 240,276" stroke="#3f6d1e" stroke-width="8" fill="none" stroke-linecap="round"/>
<path d="M241,246 C254,232 272,234 278,242 C270,254 252,256 241,246 Z" fill="#7fb24a" stroke="#3f6d1e" stroke-width="4"/>
<path d="M239,258 C226,246 208,248 202,256 C210,268 228,268 239,258 Z" fill="#7fb24a" stroke="#3f6d1e" stroke-width="4"/>
<g transform="translate(240 304)">""" + ''.join(
    f'<ellipse cx="0" cy="-26" rx="9" ry="20" transform="rotate({a})" fill="#ffffff" stroke="{D}" stroke-width="4"/>' for a in range(0, 360, 30))
    + f"""<circle r="15" fill="#f2c14e" stroke="{D}" stroke-width="5"/><circle cx="-5" cy="-4" r="2.5" fill="#d99a1e"/><circle cx="5" cy="3" r="2.5" fill="#d99a1e"/><circle cx="-2" cy="6" r="2.5" fill="#d99a1e"/></g>""", ''),
'alouine': (f"""<path d="M238,232 C236,214 246,204 258,206" stroke="#3f6d1e" stroke-width="10" fill="none" stroke-linecap="round"/>
<ellipse cx="204" cy="290" rx="36" ry="44" fill="#d9641a" stroke="{D}" stroke-width="7"/>
<ellipse cx="276" cy="290" rx="36" ry="44" fill="#d9641a" stroke="{D}" stroke-width="7"/>
<ellipse cx="240" cy="288" rx="38" ry="48" fill="#f28c28" stroke="{D}" stroke-width="7"/>
<g fill="#ffd23f" stroke="{D}" stroke-width="4" stroke-linejoin="round">
<polygon points="210,282 230,282 220,264"/><polygon points="250,282 270,282 260,264"/>
<path d="M206,300 L218,300 L222,308 L230,300 L250,300 L258,308 L262,300 L274,300 C270,318 210,318 206,300 Z"/></g>""", ''),

'mun_a': ('<circle cx="240" cy="96" r="104" fill="#fff1b8"/><g stroke="#f2c14e" stroke-width="8" stroke-linecap="round">' + ''.join(
    f'<line x1="{240+112*__import__("math").cos(__import__("math").radians(a)):.0f}" y1="{96-112*__import__("math").sin(__import__("math").radians(a)):.0f}" x2="{240+140*__import__("math").cos(__import__("math").radians(a)):.0f}" y2="{96-140*__import__("math").sin(__import__("math").radians(a)):.0f}"/>' for a in (20, 45, 70, 110, 135, 160)) + '</g>',
    f"""<ellipse cx="240" cy="20" rx="50" ry="13" fill="none" stroke="{D}" stroke-width="18"/>
<ellipse cx="240" cy="20" rx="50" ry="13" fill="none" stroke="#f2c14e" stroke-width="9"/>"""),
'mun_b': (f"""<polygon points="30,250 150,60 205,10 240,-34 282,14 330,58 450,250" fill="#9a8574" stroke="{D}" stroke-width="7" stroke-linejoin="round"/>
<polygon points="240,-34 260,-10 248,-6 226,-14" fill="#ffffff" opacity="0.7"/>""",
    f"""<g stroke="#ffb627" stroke-width="7" fill="none" stroke-linecap="round" stroke-linejoin="round">
<path d="M206,24 l8,10 l-6,8 l8,10"/><path d="M228,-2 l6,12 l-6,10 l6,12"/><path d="M252,-4 l-6,12 l6,10 l-6,12"/><path d="M274,22 l-8,10 l6,8 l-8,10"/></g>"""),
'mun_c': ('<circle cx="240" cy="130" r="196" fill="#efe6ff" stroke="#8e6cd8" stroke-width="9"/><path d="M110,30 C140,-10 190,-30 240,-30" stroke="#ffffff" stroke-width="12" fill="none" stroke-linecap="round" opacity="0.9"/>',
    f"""<path d="M110,240 l6,14 l14,6 l-14,6 l-6,14 l-6,-14 l-14,-6 l14,-6 Z" fill="#8e6cd8"/>
<path d="M372,-6 l6,14 l14,6 l-14,6 l-6,14 l-6,-14 l-14,-6 l14,-6 Z" fill="#f2c14e" stroke="{D}" stroke-width="3"/>
<path d="M392,236 l4,9 l9,4 l-9,4 l-4,9 l-4,-9 l-9,-4 l9,-4 Z" fill="#8e6cd8"/>
<path d="M96,60 l4,9 l9,4 l-9,4 l-4,9 l-4,-9 l-9,-4 l9,-4 Z" fill="#f2c14e" stroke="{D}" stroke-width="3"/>"""),

'mal_a': ('', f"""<g transform="rotate(-16 100 12)"><rect x="70" y="-18" width="60" height="60" rx="11" fill="#ffffff" stroke="{D}" stroke-width="7"/><circle cx="100" cy="12" r="8" fill="#c0162c"/></g>
<g transform="rotate(14 382 4)"><rect x="352" y="-26" width="60" height="60" rx="11" fill="#ffffff" stroke="{D}" stroke-width="7"/>
<circle cx="367" cy="-11" r="6.5" fill="{D}"/><circle cx="382" cy="4" r="6.5" fill="{D}"/><circle cx="397" cy="19" r="6.5" fill="{D}"/></g>
<path d="M140,40 q14,-6 26,2 M326,36 q-14,-6 -26,2" stroke="{D}" stroke-width="4" fill="none" stroke-linecap="round"/>"""),
'mal_b': ('', f"""<g fill="#1f1b24" stroke="{D}" stroke-width="3">
<path d="M388,84 C412,74 420,48 404,30 C398,24 392,30 398,36 C408,48 402,66 384,72 Z"/>
<ellipse cx="364" cy="58" rx="25" ry="31"/>
<circle cx="364" cy="18" r="20"/>
<polygon points="347,8 346,-16 360,2"/><polygon points="381,8 382,-16 368,2"/></g>
<ellipse cx="357" cy="16" rx="5" ry="6" fill="#f2c14e"/><ellipse cx="371" cy="16" rx="5" ry="6" fill="#f2c14e"/>
<rect x="356" y="12" width="2" height="9" fill="#1f1b24"/><rect x="370" y="12" width="2" height="9" fill="#1f1b24"/>"""),
'mal_c': ('', f"""<line x1="240" y1="-60" x2="240" y2="-24" stroke="#8a6a44" stroke-width="5"/>
<path d="M168,-24 L304,-24 L304,-8 L272,-2 L272,10 L290,22 L190,22 L208,10 L208,-2 C188,-4 174,-12 168,-24 Z" fill="#4a4f57" stroke="{D}" stroke-width="6" stroke-linejoin="round"/>
<path d="M180,-18 L296,-18" stroke="#7d848e" stroke-width="4"/>
<path d="M226,146 Q240,138 254,146" stroke="{D}" stroke-width="5" fill="none" stroke-linecap="round"/>
<path d="M286,84 c-6,10 -6,15 0,17 c6,-2 6,-7 0,-17 Z" fill="#5aa9e6" stroke="#2f6f9f" stroke-width="3"/>"""),

'jeu_a': ('', f"""<path d="M229,146 v-10 a11,11 0 0 1 22,0 v10" stroke="{D}" stroke-width="9" fill="none"/>
<path d="M229,146 v-10 a11,11 0 0 1 22,0 v10" stroke="#9aa0a8" stroke-width="4" fill="none"/>
<rect x="219" y="144" width="42" height="32" rx="6" fill="#e0b84e" stroke="{D}" stroke-width="6"/>
<circle cx="240" cy="156" r="4.5" fill="{D}"/><rect x="238" y="157" width="4" height="10" fill="{D}"/>"""),
'jeu_b': (f"""<g transform="translate(240 262) scale(1.3) translate(-240 -262)"><g transform="rotate(-32 240 280)"><rect x="234" y="226" width="12" height="80" rx="6" fill="#c9ced6" stroke="{D}" stroke-width="5"/>
<path d="M226,306 L254,306 L254,334 L248,334 L248,316 L243,316 L243,336 L237,336 L237,316 L232,316 L232,334 L226,334 Z" fill="#c9ced6" stroke="{D}" stroke-width="4" stroke-linejoin="round"/></g>
<g transform="rotate(32 240 280)"><rect x="234" y="226" width="12" height="74" rx="6" fill="#8a5a2b" stroke="{D}" stroke-width="5"/>
<path d="M234,300 L246,300 L246,344 C238,340 234,328 234,300 Z" fill="#c9ced6" stroke="{D}" stroke-width="4" stroke-linejoin="round"/></g></g>""",
    f"""<g transform="translate(240 262) scale(1.3) translate(-240 -262)" fill="#c0162c" stroke="{D}" stroke-width="4" stroke-linejoin="round"><polygon points="240,288 210,272 212,304"/><polygon points="240,288 270,272 268,304"/><circle cx="240" cy="288" r="9"/></g>"""),
'jeu_c': (f"""<path d="M164,248 L316,248 C310,312 170,312 164,248 Z" fill="#c9a46a" stroke="{D}" stroke-width="8" stroke-linejoin="round"/>
<ellipse cx="240" cy="248" rx="76" ry="14" fill="#efe3cf" stroke="{D}" stroke-width="6"/>""",
    f"""<g stroke="#8c8c8c" stroke-width="2" fill="none"><path d="M170,248 L310,248 M188,240 L292,256 M188,256 L292,240 M240,235 L240,261"/>
<ellipse cx="240" cy="248" rx="24" ry="5"/><ellipse cx="240" cy="248" rx="48" ry="9"/></g>
<line x1="300" y1="252" x2="300" y2="292" stroke="#8c8c8c" stroke-width="2"/><circle cx="300" cy="296" r="6" fill="#1f1b24"/>
<path d="M292,290 l-6,-4 M292,296 l-7,0 M292,302 l-6,4 M308,290 l6,-4 M308,296 l7,0 M308,302 l6,4" stroke="#1f1b24" stroke-width="2.5"/>"""),
})

# Recentrage sur la pointe du corps (x 236) et Jeûn à la toque.
for k in ('pahak', 'paquerette', 'alouine'):
    ICONS[k] = ('<g transform="translate(-4 0)">' + ICONS[k][0] + '</g>', ICONS[k][1])
ICONS.update({
'toq_a': ('', f"""<circle cx="204" cy="44" r="30" fill="#ffffff" stroke="{D}" stroke-width="7"/><circle cx="276" cy="44" r="30" fill="#ffffff" stroke="{D}" stroke-width="7"/>
<circle cx="240" cy="24" r="38" fill="#ffffff" stroke="{D}" stroke-width="7"/>
<path d="M190,52 C200,40 220,40 230,48 M250,48 C262,40 280,40 290,52" stroke="#ffffff" stroke-width="10"/>
<rect x="190" y="58" width="100" height="32" rx="6" fill="#ffffff" stroke="{D}" stroke-width="7"/>
<path d="M214,62 v24 M240,62 v24 M266,62 v24" stroke="#d6cfcf" stroke-width="4"/>"""),
'toq_b': (f"""<path d="M218,200 L206,252 M254,200 L266,252" stroke="#8a6a44" stroke-width="4"/>
<rect x="180" y="250" width="112" height="46" rx="6" fill="#c9a46a" stroke="{D}" stroke-width="7"/>
<text x="236" y="282" font-size="24" font-weight="800" fill="{D}" text-anchor="middle" font-family="Inter, sans-serif">FERMÉ</text>""", f"""<circle cx="204" cy="44" r="30" fill="#ffffff" stroke="{D}" stroke-width="7"/><circle cx="276" cy="44" r="30" fill="#ffffff" stroke="{D}" stroke-width="7"/>
<circle cx="240" cy="24" r="38" fill="#ffffff" stroke="{D}" stroke-width="7"/>
<path d="M190,52 C200,40 220,40 230,48 M250,48 C262,40 280,40 290,52" stroke="#ffffff" stroke-width="10"/>
<rect x="190" y="58" width="100" height="32" rx="6" fill="#ffffff" stroke="{D}" stroke-width="7"/>
<path d="M214,62 v24 M240,62 v24 M266,62 v24" stroke="#d6cfcf" stroke-width="4"/>"""),
'toq_c': (f"""<rect x="230" y="200" width="12" height="86" rx="6" fill="#9aa0a8" stroke="{D}" stroke-width="5"/>
<path d="M204,284 L268,284 A32,32 0 0 1 204,284 Z" fill="#c9ced6" stroke="{D}" stroke-width="7" stroke-linejoin="round"/>""", f"""<circle cx="204" cy="44" r="30" fill="#ffffff" stroke="{D}" stroke-width="7"/><circle cx="276" cy="44" r="30" fill="#ffffff" stroke="{D}" stroke-width="7"/>
<circle cx="240" cy="24" r="38" fill="#ffffff" stroke="{D}" stroke-width="7"/>
<path d="M190,52 C200,40 220,40 230,48 M250,48 C262,40 280,40 290,52" stroke="#ffffff" stroke-width="10"/>
<rect x="190" y="58" width="100" height="32" rx="6" fill="#ffffff" stroke="{D}" stroke-width="7"/>
<path d="M214,62 v24 M240,62 v24 M266,62 v24" stroke="#d6cfcf" stroke-width="4"/>"""),
})

# Toque : silhouette propre (contour épais dessous, blanc dessus), sans bandeau à plis.
def toque(bandeau, base):
    f = '<circle cx="202" cy="44" r="30"/><circle cx="278" cy="44" r="30"/><circle cx="240" cy="26" r="38"/>' + base
    h = f'<g fill="{D}" stroke="{D}" stroke-width="14" stroke-linejoin="round">{f}</g><g fill="#ffffff">{f}</g>'
    h += '<path d="M214,40 C220,30 230,28 236,32 M256,28 C264,24 272,28 276,34" stroke="#e3dcdc" stroke-width="5" fill="none" stroke-linecap="round"/>'
    if bandeau:
        h += f'<path d="M194,64 Q240,54 286,64 L284,84 Q240,94 196,84 Z" fill="#ffffff" stroke="{D}" stroke-width="7" stroke-linejoin="round"/>'
    return h
ICONS.update({
'toq_1': ('', toque(True, '<rect x="196" y="40" width="88" height="30"/>')),
'toq_2': ('', toque(False, '<ellipse cx="240" cy="70" rx="50" ry="17"/>')),
'toq_3': ('', '<g transform="rotate(-14 240 80) translate(8 0)">' + toque(True, '<rect x="196" y="40" width="88" height="30"/>') + '</g>'),
})

# Toques redessinées : bouffant en un seul tracé, plis doux, bandeau intégré.
PLI = '#ddd4d4'
ICONS.update({
'toq_haute': ('', f"""<path d="M198,92 L188,8 L292,8 L282,92 Q240,100 198,92 Z" fill="#ffffff" stroke="{D}" stroke-width="7" stroke-linejoin="round"/>
<path d="M212,16 L216,88 M228,16 L230,92 M240,16 L240,93 M252,16 L250,92 M268,16 L264,88" stroke="{PLI}" stroke-width="4" stroke-linecap="round"/>
<path d="M184,18 C162,14 162,-16 184,-22 C188,-44 220,-50 236,-36 C252,-54 286,-46 292,-24 C316,-22 320,12 296,18 C262,24 218,24 184,18 Z" fill="#ffffff" stroke="{D}" stroke-width="7" stroke-linejoin="round"/>
<path d="M198,-12 C204,-24 214,-28 224,-24 M250,-30 C262,-34 274,-30 280,-20" stroke="{PLI}" stroke-width="5" fill="none" stroke-linecap="round"/>"""),
'toq_bouffante': ('', f"""<path d="M196,60 L284,60 L282,90 Q240,98 198,90 Z" fill="#f4efef" stroke="{D}" stroke-width="7" stroke-linejoin="round"/>
<path d="M192,64 C164,62 156,30 176,16 C178,-8 208,-20 226,-8 C238,-30 272,-28 280,-6 C302,-16 326,6 314,28 C330,44 316,66 288,64 C258,70 222,70 192,64 Z" fill="#ffffff" stroke="{D}" stroke-width="7" stroke-linejoin="round"/>
<path d="M212,62 C206,44 210,26 220,14 M240,64 C238,42 242,22 252,8 M268,62 C274,44 272,28 264,16" stroke="{PLI}" stroke-width="4" fill="none" stroke-linecap="round"/>"""),
})

# Alouïne : une seule belle citrouille, glissée sous le corps.
ICONS['alouine'] = (f"""<path d="M262,236 C282,232 292,214 284,204 C278,198 270,204 276,210 C280,214 286,210 286,206" stroke="#3f6d1e" stroke-width="5" fill="none" stroke-linecap="round"/>
<path d="M266,236 C276,222 296,222 302,230 C294,242 276,244 266,236 Z" fill="#7fb24a" stroke="#3f6d1e" stroke-width="4"/>
<ellipse cx="236" cy="292" rx="66" ry="48" fill="#f28c28" stroke="{D}" stroke-width="8"/>
<path d="M236,246 C214,262 214,322 236,338 M236,246 C258,262 258,322 236,338" stroke="#d9641a" stroke-width="6" fill="none"/>
<path d="M208,252 C182,268 182,318 208,334 M264,252 C290,268 290,318 264,334" stroke="#d9641a" stroke-width="6" fill="none"/>
<path d="M190,276 C196,264 206,258 216,256" stroke="#ffb46b" stroke-width="6" fill="none" stroke-linecap="round"/>
<g fill="#ffd23f" stroke="{D}" stroke-width="4" stroke-linejoin="round">
<polygon points="204,288 226,288 215,270"/><polygon points="246,288 268,288 257,270"/><polygon points="230,302 242,302 236,292"/>
<path d="M196,308 L208,308 L212,318 L222,308 L250,308 L260,318 L264,308 L276,308 C270,332 202,332 196,308 Z"/></g>""", '')

# Folie : un entonnoir sur la tête.
ICONS['folie'] = ('', f"""<g transform="rotate(-20 236 84) translate(4 -8)"><rect x="228" y="-48" width="16" height="46" rx="3" fill="#b8bec6" stroke="{D}" stroke-width="6"/>
<path d="M166,90 L224,-4 L248,-4 L306,90 Q236,106 166,90 Z" fill="#b8bec6" stroke="{D}" stroke-width="7" stroke-linejoin="round"/>
<path d="M172,84 Q236,100 300,84" stroke="#8c939c" stroke-width="5" fill="none"/>
<path d="M206,70 L232,8" stroke="#eef1f4" stroke-width="7" stroke-linecap="round"/>
<path d="M232,-40 L232,-8" stroke="#eef1f4" stroke-width="4" stroke-linecap="round"/></g>""")

# Objets tenus DEVANT le ventre (premier plan), centrés sur la pointe du corps (x 236).
def oeuf(cx, cy, rx, ry, cid):
    k = ry / 56
    y = lambda v: cy + (v - 286) * k
    return (f'<defs><clipPath id="{cid}"><ellipse cx="{cx}" cy="{cy}" rx="{rx}" ry="{ry}"/></clipPath></defs>'
        f'<ellipse cx="{cx}" cy="{cy}" rx="{rx}" ry="{ry}" fill="#fbe8a6"/><g clip-path="url(#{cid})">'
        f'<rect x="{cx-60}" y="{y(256):.0f}" width="120" height="{22*k:.0f}" fill="#5aa9e6"/>'
        f'<path d="M{cx-60},{y(267):.0f} ' + ' '.join(f'l10,{-8*k:.0f} l10,{8*k:.0f}' for _ in range(6)) + '" stroke="#ffffff" stroke-width="4" fill="none"/>'
        f'<rect x="{cx-60}" y="{y(292):.0f}" width="120" height="{20*k:.0f}" fill="#f08bb4"/>'
        + ''.join(f'<circle cx="{cx+dx}" cy="{y(302):.0f}" r="{4*k:.1f}" fill="#ffffff"/>' for dx in (-30, -10, 10, 30)) +
        f'<rect x="{cx-60}" y="{y(322):.0f}" width="120" height="{12*k:.0f}" fill="#7fb24a"/></g>'
        f'<ellipse cx="{cx}" cy="{cy}" rx="{rx}" ry="{ry}" fill="none" stroke="{D}" stroke-width="7"/>'
        f'<path d="M{cx-rx*0.55:.0f},{cy-ry*0.6:.0f} C{cx-rx*0.4:.0f},{cy-ry*0.8:.0f} {cx-rx*0.2:.0f},{cy-ry*0.88:.0f} {cx-rx*0.05:.0f},{cy-ry*0.9:.0f}" stroke="#ffffff" stroke-width="5" fill="none" stroke-linecap="round" opacity="0.8"/>')

def citrouille(cx, cy, s=1.0):
    t = f'translate({cx} {cy}) scale({s})'
    lobes = [(-30, 32, 42, '#d9641a'), (30, 32, 42, '#d9641a'), (-14, 28, 46, '#ea7a22'), (14, 28, 46, '#ea7a22'), (0, 22, 47, '#f59a3a')]
    h = f'<g transform="{t}">'
    h += f'<path d="M0,-40 C-2,-52 4,-62 14,-64" stroke="{D}" stroke-width="13" fill="none" stroke-linecap="round"/>'
    h += f'<path d="M0,-40 C-2,-52 4,-62 14,-64" stroke="#6b7f2a" stroke-width="7" fill="none" stroke-linecap="round"/>'
    h += ''.join(f'<ellipse cx="{x}" cy="0" rx="{rx}" ry="{ry}" fill="{c}" stroke="{D}" stroke-width="5"/>' for x, rx, ry, c in lobes)
    h += '<path d="M-36,-14 C-34,-26 -26,-34 -16,-36" stroke="#ffb46b" stroke-width="5" fill="none" stroke-linecap="round"/>'
    h += (f'<g fill="#ffd23f" stroke="{D}" stroke-width="3.5" stroke-linejoin="round">'
          '<polygon points="-26,-4 -8,-4 -17,-20"/><polygon points="8,-4 26,-4 17,-20"/><polygon points="-5,8 5,8 0,0"/>'
          '<path d="M-30,14 L-20,14 L-16,22 L-8,14 L8,14 L16,22 L20,14 L30,14 C24,36 -24,36 -30,14 Z"/></g></g>')
    return h

def paquerette(cx, cy):
    h = (f'<path d="M{cx},{cy+20} C{cx+4},{cy+40} {cx-4},{cy+54} {cx},{cy+68}" stroke="#3f6d1e" stroke-width="7" fill="none" stroke-linecap="round"/>'
         f'<path d="M{cx+1},{cy+50} C{cx+12},{cy+38} {cx+28},{cy+40} {cx+33},{cy+47} C{cx+26},{cy+57} {cx+11},{cy+59} {cx+1},{cy+50} Z" fill="#7fb24a" stroke="#3f6d1e" stroke-width="4"/>'
         f'<g transform="translate({cx} {cy})">')
    h += ''.join(f'<ellipse cx="0" cy="-25" rx="9" ry="19" transform="rotate({a})" fill="#ffffff" stroke="{D}" stroke-width="4"/>' for a in range(0, 360, 30))
    return h + f'<circle r="14" fill="#f2c14e" stroke="{D}" stroke-width="5"/><circle cx="-5" cy="-4" r="2.5" fill="#d99a1e"/><circle cx="5" cy="3" r="2.5" fill="#d99a1e"/><circle cx="-2" cy="6" r="2.5" fill="#d99a1e"/></g>'

ICONS.update({
'pahak': ('', oeuf(236, 214, 36, 46, 'oeuf_devant')),
'paquerette': ('', paquerette(236, 204)),
'alouine': ('', citrouille(236, 218, 1.05)),
'pl_dessous': (oeuf(236, 286, 40, 52, 'oeuf_dessous'), ''),
'pl_devant': ('', oeuf(236, 214, 36, 46, 'oeuf_devant2')),
'pl_aile': (oeuf(404, 200, 30, 40, 'oeuf_aile'), ''),
'folie': ('', f"""<rect x="230" y="-26" width="14" height="34" rx="3" fill="#b8bec6" stroke="{D}" stroke-width="6"/>
<path d="M174,90 C186,60 214,24 226,6 L248,6 C260,24 288,60 300,90 Q237,104 174,90 Z" fill="#b8bec6" stroke="{D}" stroke-width="7" stroke-linejoin="round"/>
<path d="M180,85 Q237,98 294,85" stroke="#8c939c" stroke-width="5" fill="none"/>
<path d="M210,68 C218,46 226,30 232,16" stroke="#eef1f4" stroke-width="6" fill="none" stroke-linecap="round"/>"""),

})


JOURS = {'mundidey': 'mun_a', 'cycle': 'cycle_b', 'malchance': 'mal_a', 'sang': 'sang', 'pahak': 'pahak', 'paquerette': 'paquerette',
         'alouine': 'alouine', 'noel': 'noel', 'silence': 'silence', 'obscurite': 'obscurite', 'jeun': 'toq_bouffante', 'folie': 'folie'}

if __name__ == '__main__':
    import json
    print(json.dumps({k: ICONS[v] for k, v in JOURS.items()}))
