"""Read aggregate repository metrics through gh. No product events or personal profiles."""
import argparse
from datetime import datetime, timezone
from html import escape
import json
from pathlib import Path
import subprocess

REPO = 'Fourques/InputBridge'


def collect(api):
    repo = api('')
    views = api('/traffic/views')
    clones = api('/traffic/clones')
    referrers = api('/traffic/popular/referrers')
    releases = api('/releases/latest')
    downloads = {a['name']: a['download_count'] for a in releases['assets']}
    installers = sum(n for f,n in downloads.items() if f.endswith(('.dmg','.deb','.AppImage','.msi')))
    return dict(date=datetime.now(timezone.utc).date().isoformat(), tag=releases['tag_name'],
                stars=repo['stargazers_count'], forks=repo['forks_count'], views=views, clones=clones,
                referrers=referrers, downloads=downloads, installers=installers)


def report(data):
    def bars(key):
        values = data[key][key]
        maximum = max([1]+[v['count'] for v in values])
        if not values:
            return '<p>暂无记录</p>'
        return '<div class="bars">'+''.join(
            f'<div><span>{v["count"]}</span><i style="height:{max(1,v["count"]*90//maximum)}px"></i>'
            f'<small>{escape(v["timestamp"][5:10])}</small></div>' for v in values)+'</div>'
    def rows(pairs):
        return ''.join(f'<p>{escape(name)} <strong>{n}</strong></p>' for name,n in pairs) or '<p>暂无记录</p>'
    metrics = [('Stars',data['stars'],100),('仓库独立访客 · 14 天',data['views']['uniques'],1000),
               ('独立克隆 · 14 天',data['clones']['uniques'],None),('本版安装包下载',data['installers'],100)]
    cards=''.join(f'<div>{name}<b>{value}</b>'+ (f'阶段目标 {goal}' if goal else '含自动化任务')+'</div>'
                  for name,value,goal in metrics)
    return f"""<!doctype html><html lang="zh"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>InputBridge · GitHub</title>
<style>body{{margin:5% auto;padding:0 6%;max-width:900px;font:16px/1.6 system-ui;color:#202023}}
section,.bars{{display:flex;gap:14px;justify-content:space-between;align-items:end;overflow:auto}}
section{{flex-wrap:wrap;background:#f4f4f5;padding:24px;border-radius:20px;color:#56565d}}
b{{display:block;color:#111;font-size:36px}}h2{{margin-top:40px;font-size:21px}}
.bars div{{text-align:center;flex:1}}i{{display:block;background:#ed3628;border-radius:4px}}
strong{{float:right}}p{{color:#54545a;overflow-wrap:anywhere}}</style>
<h1>InputBridge · GitHub</h1><p>{data['date']} UTC · {escape(data['tag'])} · {data['forks']} forks</p>
<section>{cards}</section><h2>仓库页面访问</h2>{bars('views')}<h2>仓库克隆</h2>{bars('clones')}
<h2>来源网站 · 访问量</h2>{rows((r['referrer'],r['count']) for r in data['referrers'])}
<h2>最新正式版 · 附件累计下载</h2>{rows(data['downloads'].items())}
<p>GitHub 统计可能延迟。包含维护者验证下载。克隆、下载与实际使用人数不同。独立访客仅覆盖仓库，不含官网。</p>
<p>另行人工复核目标：10 份有效反馈，1–3 位外部贡献者。统计不读取评论、账号或设备数据。</p></html>"""


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out',type=Path,default=Path('local/metrics'))
    parser.add_argument('--gh',default='gh')
    args = parser.parse_args()
    def api(path):
        return json.loads(subprocess.check_output([args.gh,'api','repos/'+REPO+path]))
    data = collect(api)
    args.out.mkdir(parents=True,exist_ok=True)
    (args.out/(data['date']+'.json')).write_text(json.dumps(data,indent=2),encoding='utf-8')
    (args.out/'index.html').write_text(report(data),encoding='utf-8')
    print(args.out/'index.html')
