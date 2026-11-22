from pathlib import Path
import random
out=Path(__file__).resolve().parent.parent/'static'
rng=random.Random(7)

def wrap(bg,body):
    return f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 420 280"><defs><filter id="shadow"><feDropShadow dx="0" dy="7" stdDeviation="8" flood-color="#284236" flood-opacity=".12"/></filter><pattern id="grain" width="14" height="14" patternUnits="userSpaceOnUse"><path d="M3 4l3 2M9 11l2-3" stroke="#e1ddbd" stroke-width="2.1" stroke-linecap="round"/></pattern></defs><rect width="420" height="280" fill="{bg}"/><circle cx="410" cy="-10" r="150" fill="#fff" opacity=".26"/><path d="M-30 254Q25 190 108 241T172 290H-30" fill="#fff" opacity=".3"/>{body}</svg>'''

def plate(content):
    return '<g filter="url(#shadow)"><ellipse cx="218" cy="148" rx="117" ry="110" fill="#fbfaf1"/><ellipse cx="218" cy="148" rx="105" ry="99" fill="#efeddf"/><ellipse cx="218" cy="148" rx="99" ry="93" fill="#fffdf5"/>'+content+'</g><path d="M58 71v120M49 66v33q9 14 18 0V66M58 98v93" stroke="#708377" stroke-width="5" stroke-linecap="round" fill="none"/><path d="M372 66q-18 36 0 57v69M372 66v57" stroke="#708377" stroke-width="5" stroke-linecap="round" fill="none"/>'

def cucumber(x,y):
    return f'<g transform="translate({x} {y}) rotate(-20)"><ellipse rx="24" ry="17" fill="#507d3e"/><ellipse rx="20" ry="14" fill="#bfdaa0"/><path d="M-12-2L0 0 10-4M-10 5L0 0 10 5" stroke="#e7f2d3" stroke-width="4"/></g>'

rice='<ellipse cx="214" cy="123" rx="62" ry="56" fill="#fcf9dc"/><ellipse cx="214" cy="123" rx="62" ry="56" fill="url(#grain)"/>'
chicken='<path d="M255 145q18-22 38-10l15 22q15 24-3 43-22 20-49-1l-23-13q-9-15 7-25Z" fill="#b85e23"/><path d="M257 148q15-17 30-8l15 18q12 19-4 32-19 12-37-5l-18-8q-8-9 8-18Z" fill="#d78a34"/>'
for _ in range(35):
    x=rng.randint(252,298);y=rng.randint(147,186)
    chicken+=f'<circle cx="{x}" cy="{y}" r="{rng.uniform(1,2.6):.1f}" fill="#f1b453"/>'
egg='<ellipse cx="177" cy="186" rx="36" ry="30" fill="#f8f6d9" transform="rotate(-25 177 186)"/><ellipse cx="175" cy="188" rx="20" ry="19" fill="#efba35"/><ellipse cx="170" cy="182" rx="11" ry="9" fill="#f5cf4e"/>'
sambal='<ellipse cx="160" cy="140" rx="27" ry="23" fill="#9f3e24"/><path d="M145 135q14-12 27 1M146 145q13-10 25 0" stroke="#c65c2f" stroke-width="4" fill="none"/>'
body=rice+chicken+egg+sambal+cucumber(270,97)+cucumber(289,112)
body+='<path d="M195 67l-8-21M195 67l18-18" stroke="#647c33" stroke-width="4" stroke-linecap="round"/>'
(out/'food-nasi.svg').write_text(wrap('#e4eadc',plate(body)))
noodles='<ellipse cx="217" cy="148" rx="87" ry="78" fill="#a65e2c"/>'
for i in range(36):
    x=rng.randint(148,268);y=rng.randint(90,201)
    noodles+=f'<path d="M{x} {y}q20-15 30 4t-12 15" stroke="{rng.choice(["#cf8e3a","#e1a14b","#b77a31"])}" fill="none" stroke-width="5" stroke-linecap="round"/>'
noodles+='<path d="M175 113l30 22M240 155l26-30M183 184l30-17M220 103l18 9M253 195l20-13" stroke="#65914a" stroke-width="8" stroke-linecap="round"/><path d="M170 150l18 8M236 178l16 5M226 123l14 4" stroke="#f3d78a" stroke-width="11" stroke-linecap="round"/><path d="M145 105l23-23 25 30Z" fill="#7a9d48"/><path d="M150 106l18-19 20 24Z" fill="#d1df87"/>'
(out/'food-mee.svg').write_text(wrap('#f0e3ce',plate(noodles+egg.replace('177','278').replace('175','276').replace('170','271').replace('186','190').replace('188','192').replace('182','186'))))
red='<ellipse cx="244" cy="162" rx="64" ry="60" fill="#9e3d25"/>'
for i in range(10):
    x=rng.randint(208,273); y=rng.randint(125,193)
    red+=f'<rect x="{x}" y="{y}" rx="12" width="29" height="27" fill="{rng.choice(["#bb5131","#d56d3c","#c26134"])}" transform="rotate({rng.randint(-20,30)} {x+14} {y+14})"/>'
red+='<path d="M208 144q20-20 42-12M224 187q20-18 48-15" stroke="#ee9d64" stroke-width="5" fill="none"/><path d="M236 135l18 20M263 142l-22 15M250 170l-15 13" stroke="#537647" stroke-width="5" stroke-linecap="round"/>'
(out/'food-ayam.svg').write_text(wrap('#f1dfd3',plate(rice.replace('214','181').replace('123','126').replace('62','54')+red+cucumber(171,195)+cucumber(159,180))))
laksa='<ellipse cx="218" cy="148" rx="90" ry="84" fill="#cd853c"/><ellipse cx="218" cy="148" rx="80" ry="74" fill="#dda350"/>'
for i in range(18):
    x=rng.randint(166,245);y=rng.randint(100,185)
    laksa+=f'<path d="M{x} {y}q30-18 38 10t-20 15" stroke="#f4d48c" stroke-width="4" fill="none"/>'
laksa+='<path d="M158 132l28-13 17 26-29 16Z M244 172l29-11 17 29-34 11Z" fill="#edc477"/><path d="M211 97q-29-7-30 12 28 15 33-4M211 97q15-28 27-12 2 21-22 22" fill="#558143"/><path d="M221 158l22 12M189 184l20-7" stroke="#7d9b51" stroke-width="5"/>'
(out/'food-laksa.svg').write_text(wrap('#e7e1cb',plate(laksa+egg.replace('177','270').replace('175','268').replace('170','263').replace('186','119').replace('188','121').replace('182','115'))))
teh='''<g filter="url(#shadow)"><ellipse cx="216" cy="237" rx="65" ry="14" fill="#bfa582" opacity=".3"/><path d="M160 65h110l-12 164q-40 23-85 0Z" fill="#faf6e8"/><path d="M167 91h96l-10 131q-39 19-74 0Z" fill="#b97d4c"/><path d="M167 91h96l-4 64q-40 11-88-2Z" fill="#cf9e6b"/><ellipse cx="215" cy="90" rx="48" ry="10" fill="#e6c291"/><path d="M170 80l9 136" stroke="#fff" stroke-width="5" opacity=".5"/><g fill="#efdfc2" stroke="#fff" stroke-opacity=".5" opacity=".7"><rect x="179" y="105" width="29" height="27" rx="6" transform="rotate(12 179 105)"/><rect x="220" y="98" width="28" height="27" rx="6" transform="rotate(-12 220 98)"/><rect x="207" y="138" width="26" height="26" rx="6" transform="rotate(15 207 138)"/></g><path d="M237 151l6-118h34" stroke="#49755b" stroke-width="7" fill="none" stroke-linecap="round"/></g><path d="M98 225q0-45 42-47-3 34-42 47" fill="#6a8d5a"/><path d="M102 224l27-32" stroke="#c4d4b1" stroke-width="2"/>'''
(out/'food-teh.svg').write_text(wrap('#eee4d4',teh))
kuih='''<g filter="url(#shadow)"><ellipse cx="214" cy="182" rx="116" ry="58" fill="#faf8ed"/><path d="M130 157l64-35 62 35-62 38Z" fill="#e5ebc8"/><path d="M130 157l64 37v43l-64-36Z" fill="#ece8cd"/><path d="M194 194l62-37v44l-62 36Z" fill="#d9d4b5"/><path d="M130 142l64-35 62 35-62 38Z" fill="#91b67d"/><path d="M130 142l64 38v22l-64-36Z" fill="#77a666"/><path d="M194 180l62-38v22l-62 38Z" fill="#638d53"/><path d="M222 115l49-29 57 31-49 29Z" fill="#a1c58e"/><path d="M222 115v39l57 31v-39Z" fill="#eee9d0"/><path d="M279 146v39l49-31v-37Z" fill="#d8d2b4"/><path d="M222 115v20l57 31v-20Z" fill="#79a667"/><path d="M279 146v20l49-31v-18Z" fill="#638d53"/></g><path d="M82 140q-12-56 35-80 17 42-35 80" fill="#5e8956"/><path d="M83 140l25-61" stroke="#c4d4b1" stroke-width="3"/>'''
(out/'food-kuih.svg').write_text(wrap('#e3e9d6',kuih))
(out/'favicon.svg').write_text('''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64"><rect width="64" height="64" rx="18" fill="#245643"/><path d="M13 30h38c-1 14-9 22-19 22S14 44 13 30Z" fill="#dcf0c0"/><path d="M22 22q-5-5 0-10M32 22q-5-5 0-10M42 22q-5-5 0-10" stroke="#dcf0c0" stroke-width="3" fill="none" stroke-linecap="round"/></svg>''')
