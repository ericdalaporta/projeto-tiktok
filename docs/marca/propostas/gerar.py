import sys, pathlib
OUT = pathlib.Path(sys.argv[1])
G = 6.0  # espaço entre letras
def L(ch, x):
    """devolve (svg, largura) de uma letra em traço único, altura-x de 6 a 22, centro em y=14"""
    if ch == "a": return (f'<circle cx="{x+8}" cy="14" r="8"/><path d="M{x+16} 6v16"/>', 16)
    if ch == "c": return (f'<path d="M{x+13.66} 8.34A8 8 0 1 0 {x+13.66} 19.66"/>', 14)
    if ch == "e": return (f'<path d="M{x} 14H{x+16}A8 8 0 1 0 {x+13.66} 19.66"/>', 16)
    if ch == "n": return (f'<path d="M{x} 22V11a5 5 0 0 1 10 0v11"/>', 10)
    if ch == "r": return (f'<path d="M{x} 22V11a5 5 0 0 1 5-5h2"/>', 7)
    if ch == "u": return (f'<path d="M{x} 6v11a5 5 0 0 0 10 0V6M{x+10} 6v16"/>', 10)
    if ch == "v": return (f'<path d="M{x} 6l7 16 7-16"/>', 14)
    if ch == "i": return (f'<path d="M{x} 10v12"/><circle cx="{x}" cy="3.4" r="2.1" fill="currentColor" stroke="none"/>', 0)
    if ch == "t": return (f'<path d="M{x+2} 1v16a5 5 0 0 0 5 5M{x-2} 8h9"/>', 7)
    raise KeyError(ch)
def palavra(txt):
    x, partes = 2.0, []
    for ch in txt:
        s, w = L(ch, x); partes.append(s); x += w + G
    return "".join(partes), x - G + 2
SIMBOLOS = {
  # 1. Cenara: o quadro 9:16 aberto (um "c" de cena) com o assunto no centro (o símbolo atual, mantido)
  "cenara": '<path d="M24 11.5V7a5 5 0 0 0-5-5h-6a5 5 0 0 0-5 5v18a5 5 0 0 0 5 5h6a5 5 0 0 0 5-5v-4.5" stroke="currentColor" stroke-width="3.4" stroke-linecap="round" fill="none"/><circle cx="16" cy="16" r="3.4" fill="currentColor"/>',
  # 2. Auvra: o quadro vertical com um arco nascendo da base (aurora: o produto "acende" na cena)
  "auvra": '<rect x="7" y="2" width="18" height="28" rx="5" stroke="currentColor" stroke-width="3.2" fill="none"/><path d="M9.5 22a6.5 6.5 0 0 1 13 0z" fill="currentColor"/>',
  # 3. Vitrena: uma vitrine vertical (a prateleira e o produto em destaque)
  "vitrena": '<rect x="7" y="2" width="18" height="28" rx="5" stroke="currentColor" stroke-width="3.2" fill="none"/><path d="M7 21h18" stroke="currentColor" stroke-width="3.2"/><rect x="13" y="11" width="6" height="7" rx="1.6" fill="currentColor"/>',
}
def assinatura(nome, cor="#15171B"):
    p, w = palavra(nome)
    W = 40 + w * 1.0 + 4
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W:.1f} 32" width="{W*3:.0f}" height="96" role="img" aria-label="{nome.capitalize()}" style="color:{cor}">'
            f'<title>{nome.capitalize()} (proposta)</title><g>{SIMBOLOS[nome]}</g>'
            f'<g transform="translate(40 2)" stroke="currentColor" stroke-width="3.6" stroke-linecap="round" stroke-linejoin="round" fill="none">{p}</g></svg>')
def icone(nome, fundo, frente):
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64" width="192" height="192" style="color:{frente}">'
            f'<title>{nome.capitalize()}: ícone (proposta)</title><rect width="64" height="64" rx="15" fill="{fundo}"/>'
            f'<g transform="translate(16 16)">{SIMBOLOS[nome]}</g></svg>')
for i, n in enumerate(["cenara", "auvra", "vitrena"], 1):
    (OUT / f"{i}-{n}-assinatura.svg").write_text(assinatura(n), encoding="utf-8")
    (OUT / f"{i}-{n}-icone.svg").write_text(icone(n, "#202226", "#FFFFFF"), encoding="utf-8")
# prancha de comparação: claro e escuro lado a lado
linhas = []
for i, n in enumerate(["cenara", "auvra", "vitrena"]):
    y = 40 + i * 150
    p, w = palavra(n)
    for fx, fundo, cor in ((0, "#FFFFFF", "#15171B"), (560, "#17191C", "#ECEEF1")):
        linhas.append(f'<rect x="{fx+20}" y="{y}" width="520" height="130" rx="18" fill="{fundo}" stroke="#E2E5EA"/>'
                      f'<g transform="translate({fx+50} {y+33}) scale(2)" style="color:{cor}">{SIMBOLOS[n]}'
                      f'<g transform="translate(40 2)" stroke="currentColor" stroke-width="3.6" stroke-linecap="round" stroke-linejoin="round" fill="none">{p}</g></g>'
                      f'<rect x="{fx+440}" y="{y+33}" width="64" height="64" rx="15" fill="{"#202226" if fundo=="#FFFFFF" else "#ECEEF1"}"/>'
                      f'<g transform="translate({fx+456} {y+49})" style="color:{"#FFFFFF" if fundo=="#FFFFFF" else "#15171B"}">{SIMBOLOS[n]}</g>')
    linhas.append(f'<text x="24" y="{y-8}" font-family="Segoe UI, Arial, sans-serif" font-size="13" fill="#676D78">{i+1}. {n.capitalize()}</text>')
prancha = (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1100 500" width="1100" height="500"><rect width="1100" height="500" fill="#F5F6F8"/>'
           + "".join(linhas) + '</svg>')
(OUT / "prancha.svg").write_text(prancha, encoding="utf-8")
print("ok")
