"""识海可视化 v2：按簇布局（不再强行力导向——这张图边太密，力导向只会糊成一团）。

规则：
  1. 每个节点归到一个簇：它的第一个 tag；没 tag 就按 kind
  2. 大簇在中间，小簇在外圈，簇内用黄金角螺旋排布
  3. 簇画淡色底圆 + 簇名，节点大小按连接数
产物：mindsea.png（静态）、mindsea.html（可交互）
"""

import json
import math
import os

from PIL import Image, ImageDraw, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
NODES = os.path.join(HERE, 'nodes.json')
EDGES = os.path.join(HERE, 'edges.json')
PNG = os.path.join(HERE, 'mindsea.png')
HTML = os.path.join(HERE, 'mindsea.html')

W, H = 2200, 1500
COLORS = {
    'person': (255, 138, 128),
    'meme': (255, 214, 102),
    'event': (130, 177, 255),
    'habit': (129, 199, 132),
    'fact': (186, 148, 255),
}
LABEL_CN = {'person': '人物', 'meme': '梗', 'event': '事件', 'habit': '习惯', 'fact': '事实'}
GOLD = math.pi * (3 - math.sqrt(5))


def font(size, bold=False):
    for path in ((r'C:\Windows\Fonts\msyhbd.ttc' if bold else r'C:\Windows\Fonts\msyh.ttc'),
                 r'C:\Windows\Fonts\simhei.ttf'):
        if os.path.exists(path):
            try:
                return ImageFont.truetype(path, size)
            except Exception:  # noqa: BLE001
                continue
    return ImageFont.load_default()


def cluster_of(node, tag_count):
    tags = [t for t in (node.get('tags') or []) if t and tag_count.get(t, 0) >= 2]
    if tags:
        return max(tags, key=lambda t: tag_count[t])
    return '·' + node['kind']


def build(nodes, edges):
    degree = {}
    for e in edges:
        degree[e['a']] = degree.get(e['a'], 0) + 1
        degree[e['b']] = degree.get(e['b'], 0) + 1

    tag_count = {}
    for node in nodes:
        for t in (node.get('tags') or []):
            if t:
                tag_count[t] = tag_count.get(t, 0) + 1

    groups = {}
    for node in nodes:
        groups.setdefault(cluster_of(node, tag_count), []).append(node)
    ordered = sorted(groups.items(), key=lambda kv: -len(kv[1]))

    margin = 24
    positions = {}
    centers = []
    # 行式打包，保证簇之间不重叠
    x, y, row_h = margin, 110, 0
    for name, members in ordered:
        r_cluster = 22 + 12 * math.sqrt(len(members))
        cell_w = 2 * r_cluster + 30
        cell_h = 2 * r_cluster + 40
        if x + cell_w > W - margin:
            x = margin
            y += row_h
            row_h = 0
        cx, cy = x + cell_w / 2, y + cell_h / 2
        centers.append({'name': name, 'x': cx, 'y': cy, 'r': r_cluster, 'n': len(members)})
        for j, node in enumerate(sorted(members, key=lambda m: -degree.get(m['id'], 0))):
            if j == 0:
                positions[node['id']] = (cx, cy)
                continue
            angle = j * GOLD * 2 * math.pi
            rad = r_cluster * 0.85 * math.sqrt(j / max(1, len(members)))
            positions[node['id']] = (cx + math.cos(angle) * rad, cy + math.sin(angle) * rad)
        x += cell_w
        row_h = max(row_h, cell_h)
    return positions, degree, centers


def overlaps(rect, rects, pad=6):
    x0, y0, x1, y1 = rect
    for a0, b0, a1, b1 in rects:
        if x0 < a1 + pad and a0 - pad < x1 and y0 < b1 + pad and b0 - pad < y1:
            return True
    return False


def draw_png(nodes, edges, positions, degree, centers):
    height = max([y for _, y in positions.values()] + [0]) + 140
    canvas = Image.new('RGB', (W, int(height)), (22, 24, 30))
    draw = ImageDraw.Draw(canvas, 'RGBA')
    occupied = []

    # 簇底
    for c in centers:
        if c['n'] < 2:
            continue
        draw.ellipse([c['x'] - c['r'], c['y'] - c['r'], c['x'] + c['r'], c['y'] + c['r']],
                     fill=(48, 52, 66, 90), outline=(90, 98, 122, 110), width=1)

    # 边（只画权重靠前的一半）
    strong = sorted(edges, key=lambda e: -float(e.get('w', 0)))[:int(len(edges) * 0.5)]
    for e in strong:
        if e['a'] not in positions or e['b'] not in positions:
            continue
        pa, pb = positions[e['a']], positions[e['b']]
        dist = math.dist(pa, pb)
        alpha = int(max(5, min(38, 52 - dist / 30)))
        draw.line([pa, pb], fill=(150, 162, 196, alpha), width=1)

    # 节点
    for node in nodes:
        x, y = positions[node['id']]
        r = 3.2 + min(13, degree.get(node['id'], 0) * 0.55)
        color = COLORS.get(node['kind'], (200, 200, 200))
        draw.ellipse([x - r, y - r, x + r, y + r], fill=color + (238,), outline=(16, 18, 22, 200))

    # 簇名：放在圆上方，撞了就不画
    cf = font(16, bold=True)
    for c in centers:
        if c['n'] < 3:
            continue
        text = f"{c['name']} ({c['n']})"
        tw = len(text) * 16 + 6
        tx = c['x'] - tw / 2
        ty = c['y'] - c['r'] - 22
        rect = (tx, ty, tx + tw, ty + 20)
        if overlaps(rect, occupied):
            continue
        occupied.append(rect)
        draw.rectangle([rect[0] - 3, rect[1] - 2, rect[2] + 3, rect[3] + 2], fill=(22, 24, 30, 190))
        draw.text((tx, ty), text, font=cf, fill=(160, 170, 200, 230))

    # 重点节点标签：撞了就不画
    lf = font(15)
    for node in sorted(nodes, key=lambda n: -degree.get(n['id'], 0))[:40]:
        x, y = positions[node['id']]
        text = node['text'][:10]
        tw = len(text) * 15 + 8
        rect = (x + 10, y - 9, x + 10 + tw, y + 9)
        if overlaps(rect, occupied, pad=3):
            continue
        occupied.append(rect)
        draw.rectangle(rect, fill=(22, 24, 30, 218))
        draw.text((x + 14, y - 8), text, font=lf, fill=(232, 235, 243, 235))

    # 标题 + 图例（横排，放标题下面）
    draw.text((44, 30), f'识海 · {len(nodes)} 节点 / {len(edges)} 联想 / {len([c for c in centers if c["n"] > 1])} 簇',
              font=font(26, bold=True), fill=(240, 243, 250))
    legend = font(18)
    lx = 46
    for kind, color in COLORS.items():
        draw.ellipse([lx, 78, lx + 16, 94], fill=color + (238,))
        draw.text((lx + 22, 76), LABEL_CN[kind], font=legend, fill=(214, 219, 232))
        lx += 22 + len(LABEL_CN[kind]) * 20 + 26
    canvas.save(PNG)
    return canvas.size


def write_html(nodes, edges, positions, degree, centers):
    payload = {
        'nodes': [{'x': round(positions[n['id']][0], 1), 'y': round(positions[n['id']][1], 1),
                   'kind': n['kind'], 'text': n['text'], 'w': n.get('w', 1),
                   'deg': degree.get(n['id'], 0),
                   'color': '#%02x%02x%02x' % COLORS.get(n['kind'], (200, 200, 200))} for n in nodes],
        'edges': [{'a': i2, 'b': j2, 'w': float(e.get('w', 0.5))}
                  for e in edges
                  for i2 in [next((k for k, n in enumerate(nodes) if n['id'] == e['a']), None)]
                  for j2 in [next((k for k, n in enumerate(nodes) if n['id'] == e['b']), None)]
                  if i2 is not None and j2 is not None],
        'clusters': [{'name': c['name'], 'x': round(c['x'], 1), 'y': round(c['y'], 1),
                      'r': round(c['r'], 1), 'n': c['n']} for c in centers if c['n'] > 1],
        'w': W, 'h': H,
    }
    tpl = """<!doctype html><meta charset="utf-8"><title>识海</title>
<style>
 html,body{margin:0;background:#16181e;color:#e8ebf2;font-family:"Microsoft YaHei",system-ui,sans-serif;overflow:hidden}
 #tip{position:fixed;left:14px;top:12px;font-size:13px;line-height:1.7;background:rgba(18,20,26,.85);
      padding:10px 14px;border-radius:10px;border:1px solid #2b2f3a;max-width:430px;z-index:9}
 #tip b{color:#ffd166}
 #hover{position:fixed;pointer-events:none;background:rgba(14,16,22,.96);border:1px solid #3a4050;
        padding:8px 12px;border-radius:8px;font-size:13px;max-width:440px;display:none;z-index:10;line-height:1.6}
 canvas{cursor:grab}
</style>
<div id="tip"><b>识海</b> · 拖拽平移 · 滚轮缩放 · 悬停节点看内容<br><span id="stat"></span></div>
<div id="hover"></div><canvas id="c"></canvas>
<script id="data" type="application/json">__DATA__</script>
<script>
const D = JSON.parse(document.getElementById('data').textContent);
const c = document.getElementById('c'), ctx = c.getContext('2d');
let scale=.45, ox=0, oy=0, dragging=false, lx=0, ly=0;
function fit(){c.width=innerWidth*devicePixelRatio;c.height=innerHeight*devicePixelRatio;
 c.style.width=innerWidth+'px';c.style.height=innerHeight+'px';
 ctx.setTransform(devicePixelRatio,0,0,devicePixelRatio,0,0);draw();}
function draw(){
 ctx.clearRect(0,0,innerWidth,innerHeight);
 ctx.save();ctx.translate(ox,oy);ctx.scale(scale,scale);
 for(const cl of D.clusters){ctx.beginPath();ctx.arc(cl.x,cl.y,cl.r,0,6.28318);
  ctx.fillStyle='rgba(48,52,66,.32)';ctx.fill();ctx.strokeStyle='rgba(90,98,122,.35)';ctx.stroke();}
 ctx.lineWidth=.7/scale;
 for(const e of D.edges){const a=D.nodes[e.a],b=D.nodes[e.b];
  const d=Math.hypot(a.x-b.x,a.y-b.y);
  ctx.strokeStyle='rgba(150,162,196,'+Math.max(.03,.22-d/4000)+')';
  ctx.beginPath();ctx.moveTo(a.x,a.y);ctx.lineTo(b.x,b.y);ctx.stroke();}
 for(const n of D.nodes){const r=3.2+Math.min(13,n.deg*.55);
  ctx.beginPath();ctx.arc(n.x,n.y,r,0,6.28318);ctx.fillStyle=n.color;ctx.globalAlpha=.94;ctx.fill();ctx.globalAlpha=1;}
 ctx.restore();
}
function pick(mx,my){const wx=(mx-ox)/scale,wy=(my-oy)/scale;let best=null,bd=1e9;
 for(const n of D.nodes){const d=(n.x-wx)**2+(n.y-wy)**2;if(d<bd){bd=d;best=n;}}
 const lim=Math.max((12/scale)**2,300);return bd<lim?best:null;}
c.addEventListener('mousedown',e=>{dragging=true;lx=e.clientX;ly=e.clientY;c.style.cursor='grabbing';});
addEventListener('mouseup',()=>{dragging=false;c.style.cursor='grab';});
addEventListener('mousemove',e=>{
 if(dragging){ox+=e.clientX-lx;oy+=e.clientY-ly;lx=e.clientX;ly=e.clientY;draw();return;}
 const n=pick(e.clientX,e.clientY),box=document.getElementById('hover');
 if(n){box.style.display='block';box.style.left=(e.clientX+16)+'px';box.style.top=(e.clientY+12)+'px';
  box.innerHTML='<b style="color:'+n.color+'">'+n.kind+'</b> <span style="color:#8b93a7">w '+n.w.toFixed(2)+' · 连 '+n.deg+'</span><br>'+n.text;}
 else box.style.display='none';});
c.addEventListener('wheel',e=>{e.preventDefault();const f=e.deltaY<0?1.12:.89;
 ox=e.clientX-(e.clientX-ox)*f;oy=e.clientY-(e.clientY-oy)*f;scale*=f;draw();},{passive:false});
document.getElementById('stat').textContent=D.nodes.length+' 节点 · '+D.edges.length+' 边 · '+D.clusters.length+' 簇';
addEventListener('resize',fit);
ox=innerWidth/2-D.w*scale/2;oy=innerHeight/2-D.h*scale/2;fit();
</script>"""
    with open(HTML, 'w', encoding='utf-8') as fh:
        fh.write(tpl.replace('__DATA__', json.dumps(payload, ensure_ascii=False)))


def main():
    nodes = json.load(open(NODES, encoding='utf-8'))
    edges = json.load(open(EDGES, encoding='utf-8'))
    positions, degree, centers = build(nodes, edges)
    print(f'{len(nodes)} 节点 / {len(edges)} 边 / {len(centers)} 簇')
    draw_png(nodes, edges, positions, degree, centers)
    write_html(nodes, edges, positions, degree, centers)
    print('最大几簇：')
    for c in centers[:8]:
        print(f"  {c['name']} ({c['n']} 个节点)")
    print('输出：', PNG, HTML)


if __name__ == '__main__':
    main()
