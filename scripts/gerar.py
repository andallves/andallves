#!/usr/bin/env python3
"""Gera as imagens SVG do README do perfil, no visual do portfólio.

    python scripts/gerar.py            # imagens fixas (cabeçalho, botões, títulos, stack...)
    python scripts/gerar.py --numeros  # cards de números e linguagens, com dados do GitHub

As fontes vão embutidas em cada SVG, recortadas só para os caracteres usados,
porque o GitHub mostra o SVG como imagem e uma imagem não carrega fontes de fora.
Requer: pip install fonttools brotli

Para mostrar o e-mail no card de contato, defina PERFIL_EMAIL antes de rodar.
"""
import base64
import io
import json
import os
import sys
import urllib.request
from html import escape
from pathlib import Path

from fontTools.subset import Options, Subsetter
from fontTools.ttLib import TTFont

RAIZ = Path(__file__).resolve().parent.parent
FONTES = RAIZ / 'scripts' / 'fontes'
ICONES = RAIZ / 'scripts' / 'icones'
SAIDA = RAIZ / 'assets'
USUARIO = os.environ.get('PERFIL_USUARIO', 'andallves')

# Cores do portfólio
FUNDO = '#08161e'
SUPERFICIE = '#0b1d27'
CIANO = '#2cc6d4'
CIANO_CLARO = '#6fe3ee'
LARANJA = '#ff8a3d'
TEXTO = '#e9f2f4'
TEXTO_2 = '#bdd0d6'
MUDO = '#8ea7af'
LINHA = 'rgba(150,205,218,0.13)'
LINHA_FORTE = 'rgba(150,205,218,0.26)'

# Versão para o tema claro do GitHub (só onde a imagem não tem fundo próprio)
CLARO = {'titulo': '#08161e', 'mudo': '#57606a', 'linha': '#d0d7de', 'ciano': '#0e7f8a', 'laranja': '#b8530f', 'fundo': '#ffffff'}
ESCURO = {'titulo': TEXTO, 'mudo': MUDO, 'linha': LINHA, 'ciano': CIANO, 'laranja': LARANJA, 'fundo': FUNDO}

EASE = 'cubic-bezier(.22,1,.36,1)'


class Fonte:
    def __init__(self, nome, familia):
        self.nome = nome
        self.familia = familia
        tt = TTFont(FONTES / f'{nome}.ttf')
        self.upm = tt['head'].unitsPerEm
        self.cmap = tt.getBestCmap()
        self.hmtx = tt['hmtx']

    def largura(self, texto, tamanho, espaco=0):
        total = 0
        for c in texto:
            glifo = self.cmap.get(ord(c)) or self.cmap.get(ord('?'))
            total += self.hmtx[glifo][0]
        return total * tamanho / self.upm + espaco * len(texto)


F = {
    'nome': Fonte('bricolage-800-75', 'BricolageNome'),
    'secao': Fonte('bricolage-800-80', 'BricolageSecao'),
    'card': Fonte('bricolage-700-85', 'BricolageCard'),
    'frase': Fonte('bricolage-600-85', 'BricolageFrase'),
    'corpo': Fonte('instrument-400', 'InstrumentCorpo'),
    'medio': Fonte('instrument-500', 'InstrumentMedio'),
    'forte': Fonte('instrument-600', 'InstrumentForte'),
    'mono': Fonte('mono-600', 'JetBrainsMono'),
}


def quebrar(texto, fonte, tamanho, largura_max):
    linhas, atual = [], ''
    for palavra in texto.split():
        teste = f'{atual} {palavra}'.strip()
        if atual and fonte.largura(teste, tamanho) > largura_max:
            linhas.append(atual)
            atual = palavra
        else:
            atual = teste
    if atual:
        linhas.append(atual)
    return linhas


class Svg:
    def __init__(self, w, h, titulo):
        self.w, self.h, self.titulo = w, h, titulo
        self.usados = {}
        self.defs = []
        self.css = []
        self.corpo = []

    def texto(self, x, y, texto, fonte, tamanho, cor, ancora='start', extra=''):
        f = F[fonte]
        self.usados.setdefault(f.nome, set()).update(texto)
        a = '' if ancora == 'start' else f' text-anchor="{ancora}"'
        return (f'<text x="{x:g}" y="{y:g}" font-family="\'{f.familia}\'" font-size="{tamanho}" '
                f'fill="{cor}"{a}{extra}>{escape(texto, quote=False)}</text>')

    def add(self, *partes):
        self.corpo.extend(partes)

    def _fontes(self):
        regras = []
        for nome, chars in sorted(self.usados.items()):
            opcoes = Options()
            opcoes.flavor = 'woff2'
            opcoes.layout_features = ['kern', 'liga']
            opcoes.hinting = False
            tt = TTFont(FONTES / f'{nome}.ttf')
            sub = Subsetter(opcoes)
            sub.populate(text=''.join(chars) + ' ')
            sub.subset(tt)
            tt.flavor = 'woff2'
            buf = io.BytesIO()
            tt.save(buf)
            familia = next(f.familia for f in F.values() if f.nome == nome)
            dados = base64.b64encode(buf.getvalue()).decode()
            regras.append(f"@font-face{{font-family:'{familia}';src:url(data:font/woff2;base64,{dados}) format('woff2')}}")
        return ''.join(regras)

    def salvar(self, arquivo):
        css = self._fontes() + ''.join(self.css) + '@media (prefers-reduced-motion:reduce){*{animation:none!important}}'
        svg = (f'<svg xmlns="http://www.w3.org/2000/svg" width="{self.w}" height="{self.h}" '
               f'viewBox="0 0 {self.w} {self.h}" role="img" aria-label="{escape(self.titulo)}">'
               f'<title>{escape(self.titulo)}</title><style>{css}</style>'
               f'<defs>{"".join(self.defs)}</defs>{"".join(self.corpo)}</svg>')
        SAIDA.mkdir(exist_ok=True)
        (SAIDA / arquivo).write_text(svg, encoding='utf-8')
        print(f'{arquivo}: {len(svg) // 1024} KB')


def icone_png(nome):
    return 'data:image/png;base64,' + base64.b64encode((ICONES / f'{nome}.png').read_bytes()).decode()


def seta(cx, cy, cor):
    # ícone de seta diagonal (24x24) desenhado em 16 px
    return (f'<path transform="translate({cx - 8:g} {cy - 8:g}) scale(.667)" d="M7 17 17 7M7 7h10v10" '
            f'fill="none" stroke="{cor}" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"/>')


# ---------------------------------------------------------------- cabeçalho

def cabecalho():
    desc = ('Desenvolvedor fullstack em Fortaleza. Construo sistemas web com Angular e React na interface e '
            'C# com .NET no servidor, organizados em camadas para crescer sem virar bagunça.')
    linhas_desc = quebrar(desc, F['corpo'], 15, 380)
    W, H = 846, max(372, 302 + (len(linhas_desc) - 1) * 23 + 47)
    s = Svg(W, H, 'Andre Alves, desenvolvedor fullstack. Construindo com Angular, React, C# e .NET e SQL Server.')
    s.defs += [
        '<pattern id="pontos" width="24" height="24" patternUnits="userSpaceOnUse"><circle cx="1" cy="1" r="1" fill="rgba(150,205,218,0.16)"/></pattern>',
        f'<radialGradient id="brilho" cx=".78" cy=".5" r=".55"><stop offset="0" stop-color="{CIANO}" stop-opacity=".18"/><stop offset=".7" stop-color="{CIANO}" stop-opacity="0"/></radialGradient>',
        f'<radialGradient id="calor" cx="0" cy="1" r=".5"><stop offset="0" stop-color="{LARANJA}" stop-opacity=".09"/><stop offset="1" stop-color="{LARANJA}" stop-opacity="0"/></radialGradient>',
        f'<clipPath id="moldura"><rect width="{W}" height="{H}" rx="14"/></clipPath>',
        '<pattern id="grade" width="12" height="12" patternUnits="userSpaceOnUse"><path d="M12 0V12M0 12H12" fill="none" stroke="rgba(150,205,218,0.09)"/></pattern>',
        f'<linearGradient id="tom0" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="{CIANO}" stop-opacity=".24"/><stop offset="1" stop-color="#0d7f8c" stop-opacity=".12"/></linearGradient>',
        f'<linearGradient id="tom1" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="{CIANO}" stop-opacity=".09"/><stop offset="1" stop-color="#0d7f8c" stop-opacity=".12"/></linearGradient>',
        '<linearGradient id="varre" x1="0" x2="1"><stop offset="0" stop-color="#6fe3ee" stop-opacity="0"/><stop offset=".5" stop-color="#6fe3ee" stop-opacity=".35"/><stop offset="1" stop-color="#6fe3ee" stop-opacity="0"/></linearGradient>',
        '<linearGradient id="fio" x1="0" x2="1"><stop offset="0" stop-color="#96cdda" stop-opacity="0"/><stop offset="1" stop-color="#96cdda" stop-opacity=".35"/></linearGradient>',
        '<clipPath id="peca"><rect x="-60" y="-60" width="120" height="120" rx="8"/></clipPath>',
    ]
    s.css += [
        f'.sobe{{animation:sobe 1.1s {EASE} both}}@keyframes sobe{{from{{transform:translateY(100px)}}}}',
        '.gira{animation:gira 10s cubic-bezier(.65,0,.35,1) infinite both}@keyframes gira{0%{transform:translateY(30px)}4%,21%{transform:none}25%,100%{transform:translateY(-30px)}}',
        '.flutua{animation:flutua 6s ease-in-out infinite}@keyframes flutua{50%{transform:translateY(-6px)}}',
        '.pulso{transform-box:fill-box;transform-origin:center;animation:pulso 2.4s cubic-bezier(.22,1,.36,1) infinite}@keyframes pulso{75%,100%{transform:scale(2.6);opacity:0}}',
        '.varre{animation:varre 3.6s ease-in-out infinite}@keyframes varre{from{transform:translateX(-50px)}to{transform:translateX(170px)}}',
    ]
    s.add('<g clip-path="url(#moldura)">',
          f'<rect width="{W}" height="{H}" fill="{FUNDO}"/>',
          f'<rect width="{W}" height="{H}" fill="url(#pontos)"/>',
          f'<rect width="{W}" height="{H}" fill="url(#brilho)"/>',
          f'<rect width="{W}" height="{H}" fill="url(#calor)"/></g>',
          f'<rect x=".5" y=".5" width="{W - 1}" height="{H - 1}" rx="13.5" fill="none" stroke="{LINHA}"/>')

    # selo de disponibilidade
    selo = 'Aberto a projetos freelance e colaborações'
    tw = F['medio'].largura(selo, 12)
    s.add(f'<rect x="36" y="40" width="{27 + tw + 12:.1f}" height="26" rx="13" fill="rgba(255,138,61,0.06)" stroke="{LINHA}"/>',
          f'<circle cx="49.5" cy="53" r="3.5" fill="{LARANJA}"/><circle class="pulso" cx="49.5" cy="53" r="3.5" fill="{LARANJA}"/>',
          s.texto(63, 57, selo, 'medio', 12, TEXTO_2))

    # nome: "Andre" sólido, "Alves" em contorno que se preenche
    largura_alves = F['nome'].largura('Alves', 88, -3)
    s.defs += ['<clipPath id="l1"><rect x="20" y="70" width="460" height="96"/></clipPath>',
               '<clipPath id="l2"><rect x="20" y="150" width="460" height="96"/></clipPath>',
               f'<clipPath id="enche"><rect x="30" y="150" width="0" height="96"><animate attributeName="width" from="0" to="{largura_alves + 20:.0f}" begin="1.1s" dur="1.4s" fill="freeze" calcMode="spline" keyTimes="0;1" keySplines=".65 0 .35 1"/></rect></clipPath>']
    s.add('<g clip-path="url(#l1)"><g class="sobe">', s.texto(32, 150, 'Andre', 'nome', 88, TEXTO, extra=' letter-spacing="-3"'), '</g></g>',
          '<g clip-path="url(#l2)"><g class="sobe" style="animation-delay:.12s">',
          s.texto(32, 230, 'Alves', 'nome', 88, 'none', extra=f' letter-spacing="-3" stroke="{CIANO}" stroke-width="1.2"'),
          '<g clip-path="url(#enche)">', s.texto(32, 230, 'Alves', 'nome', 88, CIANO, extra=' letter-spacing="-3"'), '</g></g></g>')

    # "Construindo com" + tecnologia que gira
    base = 'Construindo com'
    x_gira = 36 + F['frase'].largura(base + ' ', 22)
    s.defs += [f'<clipPath id="janela"><rect x="{x_gira:.1f}" y="250" width="200" height="29"/></clipPath>']
    s.add(s.texto(36, 272, base, 'frase', 22, TEXTO), '<g clip-path="url(#janela)">')
    for i, palavra in enumerate(['Angular', 'React', 'C# e .NET', 'SQL Server']):
        s.add(f'<g class="gira" style="animation-delay:{i * 2.5}s">', s.texto(round(x_gira, 1), 272, palavra, 'frase', 22, CIANO), '</g>')
    s.add('</g>')

    for i, linha in enumerate(linhas_desc):
        s.add(s.texto(36, 302 + i * 23, linha, 'corpo', 15, TEXTO_2))

    # pilha de camadas, a mesma do portfólio, em projeção isométrica
    camadas = [('Apresentação', '<Angular/>', '<React/>', '.ts'), ('Aplicação', 'Command', 'Query', 'REST'),
               ('Domínio', 'C#', '.NET', 'SOLID'), ('Infraestrutura', 'SQL', 'Postgres', 'Docker')]
    cx = 616
    for i in reversed(range(4)):
        nome, m1, m2, m3 = camadas[i]
        cy = 92 + i * 54
        topo = i == 0
        borda = 'rgba(44,198,212,0.6)' if topo else 'rgba(150,205,218,0.22)'
        aresta = 'rgba(13,127,140,0.9)' if topo else 'rgba(13,80,90,0.75)'
        iso = f'translate({cx} {cy}) scale(1 .5) rotate(-45)'
        s.add(f'<g class="flutua" style="animation-delay:{i * 0.4:g}s">',
              f'<g transform="translate(0 6)"><rect transform="{iso}" x="-60" y="-60" width="120" height="120" rx="8" fill="{aresta}"/></g>',
              f'<g transform="{iso}">',
              '<rect x="-60" y="-60" width="120" height="120" rx="8" fill="rgba(8,22,30,0.94)"/>',
              f'<rect x="-60" y="-60" width="120" height="120" rx="8" fill="url(#tom{0 if topo else 1})"/>',
              '<rect x="-60" y="-60" width="120" height="120" rx="8" fill="url(#grade)"/>',
              f'<rect x="-60" y="-60" width="120" height="120" rx="8" fill="none" stroke="{borda}"/>',
              s.texto(0, -6, m1, 'mono', 14, CIANO_CLARO, 'middle'),
              s.texto(-27, 24, m2, 'mono', 10, CIANO_CLARO, 'middle', ' opacity=".8"'),
              s.texto(27, 24, m3, 'mono', 10, CIANO_CLARO, 'middle', ' opacity=".8"'))
        if topo:
            s.add('<g clip-path="url(#peca)"><rect class="varre" x="-110" y="-60" width="50" height="120" fill="url(#varre)"/></g>')
        s.add('</g></g>',
              f'<rect x="704" y="{cy - 0.5}" width="16" height="1" fill="url(#fio)"/>',
              s.texto(726, cy + 5, nome, 'card', 15, TEXTO if topo else TEXTO_2))
    s.salvar('cabecalho.svg')


# ---------------------------------------------------------------- botões

def botao(arquivo, rotulo, principal=False):
    tw = F['forte'].largura(rotulo, 14)
    w = round(20 + tw + (24 if principal else 0) + 20)
    s = Svg(w, 44, rotulo)
    if principal:
        s.add(f'<rect width="{w}" height="44" rx="22" fill="{CIANO}"/>',
              s.texto(20, 27, rotulo, 'forte', 14, '#050f15'), seta(w - 28, 22, '#050f15'))
    else:
        s.add(f'<rect x=".5" y=".5" width="{w - 1}" height="43" rx="21.5" fill="{FUNDO}" stroke="{LINHA_FORTE}"/>',
              s.texto(20, 27, rotulo, 'forte', 14, TEXTO))
    s.salvar(arquivo)


# ---------------------------------------------------------------- títulos de seção

def titulo(slug, texto, legenda):
    for tema, c in (('escuro', ESCURO), ('claro', CLARO)):
        s = Svg(846, 62, texto)
        s.add(s.texto(0, 40, texto, 'secao', 36, c['titulo'], extra=' letter-spacing="-1"'),
              s.texto(846, 40, legenda, 'corpo', 13, c['mudo'], 'end'),
              f'<rect y="60" width="846" height="1" fill="{c["linha"]}"/>')
        s.salvar(f'titulo-{slug}-{tema}.svg')


# ---------------------------------------------------------------- stack

def stack():
    linhas = [
        [('angular', 'Angular', 1), ('typescript', 'TypeScript', 1), ('javascript', 'JavaScript', 1), ('html', 'HTML5', 1),
         ('css', 'CSS3', 1), ('sass', 'Sass', 1), ('react', 'React', 0), ('tailwind', 'Tailwind CSS', 0),
         ('bootstrap', 'Bootstrap', 0), ('csharp', 'C#', 1), ('dotnet', '.NET', 1), ('node', 'Node.js', 0)],
        [('nest', 'NestJS', 0), ('rabbitmq', 'RabbitMQ', 0), ('sql_server', 'SQL Server', 1), ('postgres', 'PostgreSQL', 1),
         ('mysql', 'MySQL', 0), ('json', 'JSON', 0), ('git', 'Git', 1), ('github', 'GitHub', 1),
         ('gitlab', 'GitLab', 1), ('docker', 'Docker', 0), ('aws', 'AWS', 0), ('jest', 'Jest', 0)],
    ]
    W, H = 846, 124
    s = Svg(W, H, 'Stack: ' + ', '.join(r for linha in linhas for _, r, _ in linha) + '.')
    s.defs += [f'<clipPath id="moldura"><rect width="{W}" height="{H}" rx="14"/></clipPath>',
               '<linearGradient id="borda" x1="0" x2="1"><stop offset="0" stop-color="#fff" stop-opacity="0"/><stop offset=".08" stop-color="#fff"/><stop offset=".92" stop-color="#fff"/><stop offset="1" stop-color="#fff" stop-opacity="0"/></linearGradient>',
               f'<mask id="esmaece"><rect width="{W}" height="{H}" fill="url(#borda)"/></mask>']
    usados = {n for linha in linhas for n, _, _ in linha}
    s.defs += [f'<image id="i-{n}" width="20" height="20" href="{icone_png(n)}"/>' for n in sorted(usados)]
    s.add(f'<rect width="{W}" height="{H}" rx="14" fill="{FUNDO}"/>', '<g clip-path="url(#moldura)" mask="url(#esmaece)">')
    for r, linha in enumerate(linhas):
        y = 20 + r * 46
        x, chips = 0, []
        for n, rotulo, diario in linha:
            w = 12 + 20 + 9 + F['medio'].largura(rotulo, 14) + 16
            fundo = 'rgba(44,198,212,0.08)' if diario else 'none'
            contorno = 'rgba(44,198,212,0.38)' if diario else LINHA
            chips.append(f'<rect x="{x + .5:.1f}" y="{y + .5}" width="{w - 1:.1f}" height="35" rx="17.5" fill="{fundo}" stroke="{contorno}"/>'
                         f'<use href="#i-{n}" x="{x + 12:.1f}" y="{y + 8}"/>' + s.texto(round(x + 41, 1), y + 23, rotulo, 'medio', 14, TEXTO_2))
            x += w + 10
        total = x
        direcao = 'normal' if r == 0 else 'reverse'
        s.css.append(f'.trilho{r}{{animation:trilho{r} {total / 18:.0f}s linear infinite {direcao}}}@keyframes trilho{r}{{to{{transform:translateX(-{total:.1f}px)}}}}')
        bloco = ''.join(chips)
        s.add(f'<g class="trilho{r}">{bloco}<g transform="translate({total:.1f} 0)">{bloco}</g><g transform="translate({2 * total:.1f} 0)">{bloco}</g></g>')
    s.add('</g>', f'<rect x=".5" y=".5" width="{W - 1}" height="{H - 1}" rx="13.5" fill="none" stroke="{LINHA}"/>')
    s.salvar('stack.svg')


# ---------------------------------------------------------------- projetos

PROJETOS = [
    ('qualityflux', 'QualityFlux', 'Fullstack', 'Produto', 'Gestão da qualidade (SGQ) para empresas ISO 9001, com documentos, auditorias e árvore de processos.', ['Angular', 'C#', 'PostgreSQL', 'AWS']),
    ('zenvus', 'Zenvus', 'Fullstack', 'Pessoal', 'Controle financeiro pessoal com contas, receitas, despesas, orçamentos, metas e relatórios.', ['Angular', 'TypeScript', 'C#', '.NET', 'MySQL', 'MediatR']),
    ('bodega', 'Bodega', 'Fullstack', 'Pessoal', 'Sistema de gestão para mercadinhos e pequenos mercados, com faturamento de até R$ 500 mil por mês.', ['Angular', 'C#', '.NET']),
    ('avisos', 'Sistema de Avisos', 'Fullstack', 'IFCE', 'Publicação e gestão dos avisos do IFCE Maracanaú, com acesso por perfil e autenticação JWT.', ['Angular', 'TypeScript', 'C#', 'ASP.NET Core']),
    ('intranet', 'Intranet IFCE Maracanaú', 'Fullstack', 'IFCE', 'Portal interno do campus. Desenvolvi o módulo de notificações em tempo real.', ['Angular', 'C#', 'SignalR', 'MySQL']),
    ('lockerease', 'LockerEase', 'Fullstack', 'Acadêmico', 'Reserva e gestão de armários em Blazor. Projeto acadêmico de POO com arquitetura MVC.', ['C#', '.NET', 'Blazor'])]


def projeto(i, slug, nome, stack_, contexto, resumo, tags):
    W, H = 415, 216
    s = Svg(W, H, f'{nome}: {resumo}')
    s.defs.append(f'<linearGradient id="luz" x1="0" x2="1"><stop offset="0" stop-color="{CIANO}"/><stop offset="1" stop-color="{LARANJA}"/></linearGradient>')
    s.css.append(f'.luz{{stroke-dasharray:9 91;animation:luz 5s linear infinite;animation-delay:-{i * 1.25:g}s}}@keyframes luz{{to{{stroke-dashoffset:-100}}}}')
    w_stack = F['forte'].largura(stack_ + ' ', 13)
    s.add(f'<rect x=".5" y=".5" width="{W - 1}" height="{H - 1}" rx="13.5" fill="{SUPERFICIE}" stroke="{LINHA}"/>',
          f'<rect class="luz" x=".75" y=".75" width="{W - 1.5}" height="{H - 1.5}" rx="13.5" pathLength="100" fill="none" stroke="url(#luz)" stroke-width="1.5" stroke-linecap="round"/>',
          s.texto(22, 41, stack_, 'forte', 13, CIANO), s.texto(round(22 + w_stack, 1), 41, contexto, 'medio', 13, MUDO),
          f'<circle cx="377" cy="36" r="15.5" fill="none" stroke="{LINHA}"/>', seta(377, 36, TEXTO_2),
          s.texto(22, 86, nome, 'card', 26, TEXTO, extra=' letter-spacing="-.5"'))
    for j, linha in enumerate(quebrar(resumo, F['corpo'], 14, 371)[:2]):
        s.add(s.texto(22, 114 + j * 21, linha, 'corpo', 14, MUDO))
    x = 22
    for t in tags:
        w = F['medio'].largura(t, 12) + 18
        s.add(f'<rect x="{x + .5:.1f}" y="172.5" width="{w - 1:.1f}" height="23" rx="11.5" fill="rgba(150,205,218,0.05)" stroke="{LINHA}"/>',
              s.texto(round(x + 9, 1), 188, t, 'medio', 12, TEXTO_2))
        x += w + 6
    s.salvar(f'projeto-{slug}.svg')


# ---------------------------------------------------------------- experiência

EXPERIENCIA = [
    ('mar 2026 – atual', 'Analista de Sistemas Júnior', 'Target Sistemas', 'trabalho'),
    ('jul 2025 – set 2025', 'Desenvolvedor Fullstack', 'Viceri SEIDOR', 'trabalho'),
    ('ago 2023 – abr 2025', 'Desenvolvedor Fullstack', 'NDS, Núcleo de Desenvolvimento de Software do IFCE', 'anterior'),
    ('out 2018 – atual', 'Ciência da Computação', 'Instituto Federal do Ceará (IFCE)', 'estudo'),
]


def experiencia():
    passo, H = 68, 10 + 3 * 68 + 50
    for tema, c in (('escuro', ESCURO), ('claro', CLARO)):
        s = Svg(846, H, 'Experiência: ' + '; '.join(f'{t}, {l}, {p}' for p, t, l, _ in EXPERIENCIA))
        s.defs.append(f'<linearGradient id="trilha" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="{CIANO_CLARO}"/><stop offset=".7" stop-color="{CIANO}"/><stop offset="1" stop-color="{CIANO}" stop-opacity=".15"/></linearGradient>')
        s.css.append(f'.enche{{transform-box:fill-box;transform-origin:top;animation:enche 1.6s {EASE} .3s both}}@keyframes enche{{from{{transform:scaleY(0)}}}}')
        s.add(f'<rect x="150" y="14" width="2" height="{H - 28}" rx="1" fill="{c["linha"]}"/>',
              f'<rect class="enche" x="150" y="14" width="2" height="{H - 28}" rx="1" fill="url(#trilha)"/>')
        for i, (periodo, cargo, local, tipo) in enumerate(EXPERIENCIA):
            y = 10 + i * passo
            if tipo == 'estudo':
                s.add(f'<rect x="146" y="{y + 7}" width="10" height="10" rx="2" transform="rotate(45 151 {y + 12})" fill="{c["fundo"]}" stroke="{c["laranja"]}" stroke-width="2"/>')
            elif tipo == 'trabalho':
                s.add(f'<circle cx="151" cy="{y + 12}" r="6" fill="{CIANO}"/>')
            else:
                s.add(f'<circle cx="151" cy="{y + 12}" r="5" fill="{c["fundo"]}" stroke="rgba(150,205,218,0.6)" stroke-width="2"/>')
            cor_local = c['laranja'] if tipo == 'estudo' else c['ciano']
            s.add(s.texto(126, y + 17, periodo, 'medio', 13, c['mudo'], 'end'),
                  s.texto(178, y + 18, cargo, 'card', 20, c['titulo']),
                  s.texto(178, y + 40, local, 'forte', 14, cor_local))
        s.salvar(f'experiencia-{tema}.svg')


# ---------------------------------------------------------------- contato

def contato():
    W, H = 846, 216
    itens = [('WhatsApp', '(85) 9 9279-4032'), ('LinkedIn', 'Andre Alves Pereira'), ('Portfólio', 'andrealves.dev.br/portfolio')]
    if os.environ.get('PERFIL_EMAIL'):
        itens = [('E-mail', os.environ['PERFIL_EMAIL'])] + itens[:2]
    s = Svg(W, H, 'Tem uma ideia ou uma vaga aberta? Vamos conversar. ' + '; '.join(f'{r}: {v}' for r, v in itens))
    s.defs += [f'<radialGradient id="brilho" cx="1" cy="0" r=".7"><stop offset="0" stop-color="{CIANO}" stop-opacity=".12"/><stop offset=".6" stop-color="{CIANO}" stop-opacity="0"/></radialGradient>']
    s.add(f'<rect x=".5" y=".5" width="{W - 1}" height="{H - 1}" rx="13.5" fill="{SUPERFICIE}" stroke="{LINHA}"/>',
          f'<rect x="1" y="1" width="{W - 2}" height="{H - 2}" rx="13" fill="url(#brilho)"/>')
    linhas = quebrar('Tem uma ideia ou uma vaga aberta? Vamos conversar.', F['secao'], 34, 360)
    topo = (H - len(linhas) * 35) / 2 + 27
    for i, linha in enumerate(linhas):
        s.add(s.texto(32, round(topo + i * 35, 1), linha, 'secao', 34, TEXTO, extra=' letter-spacing="-1"'))
    y0 = (H - 3 * 46) / 2
    for i, (rotulo, valor) in enumerate(itens):
        y = y0 + i * 46
        s.add(s.texto(452, y + 28, rotulo, 'corpo', 13, MUDO), s.texto(534, y + 28, valor, 'forte', 15, TEXTO),
              f'<rect x="452" y="{y + 45}" width="362" height="1" fill="{LINHA}"/>')
    s.salvar('contato.svg')


# ---------------------------------------------------------------- números (GitHub Actions)

def _post(url, token, dados):
    req = urllib.request.Request(url, data=json.dumps(dados).encode(),
                                 headers={'User-Agent': 'perfil-readme', 'Authorization': f'Bearer {token}'})
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.load(r)


def buscar_numeros():
    token = os.environ.get('GITHUB_TOKEN')
    if not token:
        sys.exit('Defina GITHUB_TOKEN para buscar os números (no GitHub Actions ele já existe).')
    consulta = '''query($login:String!){user(login:$login){
      contributionsCollection{totalCommitContributions}
      pullRequests{totalCount}
      repositories(ownerAffiliations:OWNER,isFork:false,first:100,privacy:PUBLIC){totalCount nodes{
        stargazerCount languages(first:10,orderBy:{field:SIZE,direction:DESC}){edges{size node{name color}}}}}}}'''
    r = _post('https://api.github.com/graphql', token, {'query': consulta, 'variables': {'login': USUARIO}})
    if 'errors' in r:
        sys.exit(f'Erro do GitHub: {r["errors"]}')
    u = r['data']['user']
    repos = u['repositories']
    linguagens = {}
    for repo in repos['nodes']:
        for e in repo['languages']['edges']:
            atual = linguagens.setdefault(e['node']['name'], {'tamanho': 0, 'cor': e['node']['color'] or MUDO})
            atual['tamanho'] += e['size']
    return {
        'commits': u['contributionsCollection']['totalCommitContributions'],
        'prs': u['pullRequests']['totalCount'],
        'repos': repos['totalCount'],
        'estrelas': sum(n['stargazerCount'] for n in repos['nodes']),
        'linguagens': linguagens,
    }


def br(n):
    return f'{n:,}'.replace(',', '.')


def numeros(dados):
    W, H = 415, 230
    itens = [('Commits no último ano', dados['commits']), ('Pull requests', dados['prs']),
             ('Repositórios públicos', dados['repos']), ('Estrelas recebidas', dados['estrelas'])]
    s = Svg(W, H, 'Andre em números: ' + '; '.join(f'{r}: {br(v)}' for r, v in itens))
    s.css.append(f'.surge{{animation:surge .8s {EASE} both}}@keyframes surge{{from{{opacity:0;transform:translateY(8px)}}}}')
    s.add(f'<rect x=".5" y=".5" width="{W - 1}" height="{H - 1}" rx="13.5" fill="{SUPERFICIE}" stroke="{LINHA}"/>',
          s.texto(24, 46, 'Andre em números', 'card', 19, CIANO))
    for i, (rotulo, valor) in enumerate(itens):
        y = 88 + i * 36
        s.add(s.texto(24, y, rotulo, 'corpo', 14, TEXTO_2),
              f'<g class="surge" style="animation-delay:{.15 + i * .1:.2f}s">', s.texto(391, y, br(valor), 'forte', 16, TEXTO, 'end'), '</g>')
        if i < 3:
            s.add(f'<rect x="24" y="{y + 13}" width="367" height="1" fill="rgba(150,205,218,0.08)"/>')
    s.salvar('numeros.svg')

    top = sorted(dados['linguagens'].items(), key=lambda kv: -kv[1]['tamanho'])[:6]
    total = sum(v['tamanho'] for _, v in top) or 1
    s = Svg(W, H, 'Linguagens mais usadas: ' + '; '.join(f'{n} {v["tamanho"] / total:.1%}' for n, v in top))
    s.defs.append('<clipPath id="barra"><rect x="24" y="68" width="0" height="10" rx="5"><animate attributeName="width" from="0" to="367" begin=".2s" dur="1.4s" fill="freeze" calcMode="spline" keyTimes="0;1" keySplines=".65 0 .35 1"/></rect></clipPath>')
    s.add(f'<rect x=".5" y=".5" width="{W - 1}" height="{H - 1}" rx="13.5" fill="{SUPERFICIE}" stroke="{LINHA}"/>',
          s.texto(24, 46, 'Linguagens mais usadas', 'card', 19, CIANO),
          '<rect x="24" y="68" width="367" height="10" rx="5" fill="#132a36"/>',
          '<g clip-path="url(#barra)"><g>')
    x = 24.0
    for nome, v in top:
        w = 367 * v['tamanho'] / total
        s.add(f'<rect x="{x:.2f}" y="68" width="{max(w - 2, 0):.2f}" height="10" fill="{v["cor"]}"/>')
        x += w
    s.add('</g></g>')
    for i, (nome, v) in enumerate(top):
        col, lin = i % 2, i // 2
        x, y = 24 + col * 191, 116 + lin * 32
        pct = f'{v["tamanho"] / total * 100:.1f}%'.replace('.', ',')
        s.add(f'<circle cx="{x + 5}" cy="{y - 5}" r="5" fill="{v["cor"]}"/>',
              s.texto(x + 18, y, nome, 'corpo', 14, TEXTO_2),
              s.texto(x + 18 + round(F['corpo'].largura(nome + ' ', 14), 1), y, pct, 'corpo', 13, MUDO))
    s.salvar('linguagens.svg')


def main():
    if '--numeros' in sys.argv:
        numeros(buscar_numeros())
        return
    if '--exemplo' in sys.argv:  # só para conferir o visual sem token
        numeros({'commits': 0, 'prs': 0, 'repos': 0, 'estrelas': 0,
                 'linguagens': {'TypeScript': {'tamanho': 5, 'cor': '#3178c6'}, 'C#': {'tamanho': 4, 'cor': '#178600'},
                                'SCSS': {'tamanho': 2, 'cor': '#c6538c'}, 'HTML': {'tamanho': 2, 'cor': '#e34c26'},
                                'JavaScript': {'tamanho': 1, 'cor': '#f1e05a'}, 'CSS': {'tamanho': 1, 'cor': '#663399'}}})
        return
    cabecalho()
    botao('botao-portfolio.svg', 'Ver portfólio', principal=True)
    botao('botao-linkedin.svg', 'LinkedIn')
    botao('botao-contato.svg', 'Fale comigo')
    botao('botao-curriculo.svg', 'Baixar currículo')
    titulo('sobre', 'Sobre', 'Curioso por natureza, desenvolvedor por escolha')
    titulo('stack', 'Stack', 'O que uso no trabalho de todo dia e o que já levei para projetos')
    titulo('projetos', 'Projetos em destaque', 'Sistemas em uso no IFCE, trabalhos freelance e estudos')
    titulo('github', 'No GitHub', 'Atualizado sozinho todo dia')
    titulo('experiencia', 'Experiência', 'Onde trabalhei, o que construí em cada lugar e onde estudo')
    stack()
    for i, p in enumerate(PROJETOS):
        projeto(i, *p)
    experiencia()
    contato()


if __name__ == '__main__':
    main()
