"""Viral Finder Regular Guide • Python 3.11+, YouTube Data API v3."""
import argparse
import csv
from datetime import datetime, timezone, timedelta
from html import escape
import json
import math
import time
import os
from pathlib import Path
import re
from urllib.parse import urlencode
from urllib.request import Request, urlopen
from urllib.error import HTTPError

MAX_DAYS = 7
FRESH_HOURS = 72

# 16 termos x 2 janelas x 2 faixas = 64 search.list por execução.
QUERIES = (
    "how to build muscle skinny guys", "hardgainer muscle growth",
    "skinny to muscular at home", "hypertrophy explained",
    "strength training without weights", "bodyweight muscle growth",
    "tendon training strength", "stronger than you look skinny",
    "isometric holds strength", "calisthenics for beginners",
    "push ups build chest", "first pull up progression",
    "grip strength forearms", "resistance bands build muscle",
    "what happens caffeine before workout", "coffee on an empty stomach body",
)
TOPICS = {
    "Tendões": r"tendons?|tendinous|connective tissue",
    "Isometria": r"isometrics?|static holds?|horse stance|wall sits?",
    "Pegada e antebraço": r"grip strength|stronger grip|forearms?|dead hangs?|arm wrestling|farmer s? ?walks?",
    "Calistenia": r"calisthenics|body ?weight (?:training|workouts?|exercises?|strength)|push ?ups?|pull ?ups?|chin ?ups?|muscle ?ups?|planche|handstands?|front lever|pistol squats?|parallel bar dips",
    "Treino alternativo": r"resistance bands?|banded workouts?|kettlebell (?:training|workouts?)|backpack workout|no equipment workout",
    "Força e hipertrofia": r"hypertrophy|bodybuilding|bulking|lean bulk|hard ?gainers?|strength training|weight ?lifting|progressive overload|muscular|muscle (?:mass|building|growth|gains?|size)|(?:build(?:ing)?|grow(?:ing)?|gain(?:ing)?|pack(?:ing)? on|put(?:ting)? on) (?:more |lean |some |your |bigger )?muscles?|(?:get|become|getting|make you|makes you) stronger|stronger than|stronger without|(?:gain|build|increase|explosive) strength|(?:bigger|wider|stronger|grow|build|skinny|massive) (?:your |a )?(?:arms?|biceps|triceps|back|chest|shoulders?|legs)|(?:biceps?|triceps?|chest|shoulder|back|leg) (?:workouts?|exercises?|growth)",
}
EXCLUDE = (r"weight loss|lose weight|fat loss|(?:burn|lose|reduce) (?:body )?fat|belly fat|visceral fat|"
           r"menopause|seniors?|older adults?|(?:over|after|past) [5-9]\d(?! (?:reps|days|lbs|kg|push|pull|sets|minutes))|"
           r"[5-9]\d (?:years? old|plus age)|rehab|rupture|tendonitis|tendinitis|tendinopathy|pain relief|torn tendon|surgery|"
           r"podcast|interview|reaction|shorts|live stream|vlog|workout music|gym music|motivation|follow along|gameplay|"
           r"muscle cars?|muscle memory piano|coffee maker|coffee machine|latte art|product review|recipes?")
LEAN = r"skinny|thin guys?|hard ?gainers?|beginners?|from (?:scratch|zero)|teenagers?|teens?|young men|first pull ?up"
HOME = r"at home|home workout|no gym|without (?:a )?gym|no weights|without weights|no equipment|without equipment|body ?weight|calisthenics|resistance bands?"
EXPLAIN = r"what happens|explained|science|actually|how|why|guide|mistakes?|what .* does"
ADJACENT = r"coffee|caffeine|creatine|protein|muscle recovery|bone density"
CONTEXT = r"strength|gym|training|workouts?|muscles?|body|empty stomach|performance|lifting|exercise|every day|daily|gains?|skinny|athletes?"

def match(regex, text):
    return bool(re.search(r"\b(?:" + regex + r")\b", text))

def classify(title):
    t = re.sub(r"[^a-z0-9]+", " ", title.casefold()).strip()
    if match(EXCLUDE, t) or re.search(r"\b[5-9]\d(?:s\b|\+\s*(?:years|fitness|age|$))", title.lower()):
        return
    topic = next((k for k, v in TOPICS.items() if match(v,t)), None)
    if topic == "Tendões" and not match(r"training|train|build|strength\w*|strong\w*|grow\w*|exercises?|workout|power|isometric\w*|calisthenics|condition\w*|how|why", t):
        return
    if topic is None:
        if not (match(ADJACENT,t) and match(CONTEXT,t)):
            return
        topic = "Hábitos e desempenho"
    tags = [name for name, regex in (("Magros / iniciantes", LEAN), ("Sem academia", HOME),
                                     ("Explicativo", EXPLAIN)) if match(regex,t)]
    return topic, tags

def english(snippet):
    lang = snippet.get("defaultAudioLanguage") or snippet.get("defaultLanguage")
    if lang:
        return lang.lower().split("-")[0] == "en"
    # A API nem sempre fornece o idioma. Exigir também vocabulário inglês.
    title = snippet["title"].lower()
    return not re.search(r"[\u0400-\u052f\u0600-\u06ff\u0900-\u097f\u3040-\u30ff\u4e00-\u9fff]|\b(?:como|para|entrenamiento|treino|ganar|ganhar|sin|sem|musculos|deutsch|aufbau|pour|avec|chez|kaise|hindi)\b", title)

def seconds(iso):
    if not isinstance(iso, str):
        return 0
    m = re.fullmatch(r"PT(?:(\d+)H)?(?:(\d+)M)?(?:(\d+)S)?", iso)
    return sum(int(n or 0)*k for n,k in zip(m.groups(),(3600,60,1))) if m else 0

def evaluate(v, ch, now, limit):
    sn, stats = v["snippet"], ch["statistics"]
    if stats.get("hiddenSubscriberCount") or "subscriberCount" not in stats:
        return
    subs = int(stats["subscriberCount"])
    duration = seconds((v.get("contentDetails") or {}).get("duration"))
    age = (now-datetime.fromisoformat(sn["publishedAt"].replace("Z","+00:00"))).total_seconds()/3600
    if subs > limit or duration < 240 or not 0 < age <= 24*MAX_DAYS or not english(sn):
        return
    profile = classify(sn["title"])
    if not profile or sn.get("liveBroadcastContent","none") != "none" or "liveStreamingDetails" in v:
        return
    topic, tags = profile
    views = int(v.get("statistics",{}).get("viewCount",0))
    speed = views/max(age, 6)
    ratio = views/subs if subs else None
    # Evita que canais de poucos inscritos dominem por divisão por números mínimos.
    relative = views/max(subs,500)
    if views >= 10000 and speed >= 800/24 and relative >= 1:
        tier = "Validado"
    elif age < FRESH_HOURS and views >= 3000 and speed >= 1000/24 and relative >= 1.5:
        tier = "Emergente"
    elif age < 24 and views >= 1000 and speed >= 100 and relative >= 1:
        tier = "Sinal inicial"
    else:
        return
    def points(x, cap):
        return min(1, math.log1p(x)/math.log1p(cap))
    fit = (12 if topic in TOPICS else 0) + 4*len(tags) + (6 if 480 <= duration <= 1200 else 0)
    score = round(35*points(speed,1000)+25*points(relative,25)+fit+10*(1-age/(24*MAX_DAYS)),1)
    return dict(id=v["id"], title=sn["title"], channel=sn["channelTitle"], channelId=sn["channelId"],
                topic=topic, tags=tags, tier=tier, score=score, views=views, subscribers=subs,
                ratio=round(ratio,2) if subs else None, avgVph=round(views/age,1),
                fresh=age < FRESH_HOURS, ageSeconds=int(age*3600), seconds=duration, published=sn["publishedAt"], url="https://youtu.be/"+v["id"])

class SearchLimit(RuntimeError):
    pass

def api(resource, **params):
    req = Request("https://www.googleapis.com/youtube/v3/"+resource+"?"+urlencode(params),
                  headers={"X-Goog-Api-Key":os.environ["YOUTUBE_API_KEY"]})
    for attempt in range(3):
        try:
            with urlopen(req,timeout=30) as r:
                return json.load(r)["items"]
        except HTTPError as err:
            try:
                error = json.load(err)["error"]
                reason = (error.get("errors") or [{}])[0].get("reason") or error.get("status","")
            except (ValueError, KeyError, TypeError, AttributeError):
                reason = ""
            if not re.fullmatch(r"[A-Za-z_]{1,60}",reason or ""):
                reason = "unknown"
            daily = reason in ("quotaExceeded","dailyLimitExceeded","dailyLimitExceededUnreg")
            temporary = err.code in (429,500,502,503,504) or reason in ("rateLimitExceeded","userRateLimitExceeded")
            wait = (err.headers or {}).get("Retry-After","")
            delay = int(wait) if wait.isdigit() else 10 * (attempt+1)
            message = f"YouTube {resource} HTTP {err.code} ({reason})"
            if temporary and not daily and attempt < 2 and delay <= 90:
                print(f"{message}. Nova tentativa em {delay}s.",flush=True)
                time.sleep(delay)
                continue
            if resource=="search" and (daily or err.code==429 or reason in ("rateLimitExceeded","userRateLimitExceeded")):
                raise SearchLimit(message + ". Confira os limites de busca do projeto no Google Cloud.") from None
            raise RuntimeError(message) from None

def batches(request, resource, ids, part):
    ids = list(dict.fromkeys(ids))
    for i in range(0,len(ids),50):
        yield from request(resource,part=part,id=",".join(ids[i:i+50]))

def collect(now, limit, request=api, terms=QUERIES, durations=("medium","long"), notices=None):
    ids = {}
    try:
        for term in terms:
            for days, order in [(FRESH_HOURS/24,"relevance"),(MAX_DAYS,"viewCount")]:
                after = (now-timedelta(days=days)).strftime("%Y-%m-%dT%H:%M:%SZ")
                for duration in durations:
                    items = request("search",part="snippet",type="video",q=term,regionCode="US",
                                    relevanceLanguage="en",videoDuration=duration,order=order,
                                    publishedAfter=after,maxResults=50)
                    for item in items:
                        ids.setdefault(item["id"]["videoId"],term)
    except SearchLimit as err:
        if not ids:
            raise
        print(f"AVISO {err} Coleta parcial com {len(ids)} candidatos.")
        if notices is not None:
            notices.append("Coleta parcial · limite de buscas atingido")
    videos = [v for v in batches(request,"videos",ids,"snippet,statistics,contentDetails,liveStreamingDetails")
              if english(v["snippet"]) and classify(v["snippet"]["title"])]
    channels = {c["id"]:c for c in batches(request,"channels",
                [v["snippet"]["channelId"] for v in videos],"statistics")}
    rows = []
    for v in videos:
        ch = channels.get(v["snippet"]["channelId"])
        if ch and (row:=evaluate(v,ch,now,limit)):
            rows.append(dict(row,query=ids[v["id"]]))
    return sorted(rows,key=lambda r:(r["topic"] in TOPICS,r["score"],r["views"]),reverse=True)

def render(rows, now, limit, demo, notices=None):
    stamp = now.strftime("%d/%m/%Y · %H:%M UTC")
    badges = "DEMONSTRAÇÃO • DADOS SIMULADOS" if demo else stamp
    if notices:
        badges += " · " + escape(" ".join(notices))
    topics = sorted({r['topic'] for r in rows})
    options = "".join(f'<option>{escape(t)}</option>' for t in topics)
    html = f"""<!doctype html><html lang="pt-BR"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Viral Finder Regular Guide • Radar de vídeos</title>
<style>
*{{box-sizing:border-box}}body{{margin:0;background:#121316;color:#fffaf0;font:16px system-ui}}
main{{max-width:1240px;width:92%;margin:44px auto}}header,nav,footer{{display:flex;flex-wrap:wrap;align-items:center;justify-content:space-between;gap:12px}}
b,small{{color:#ffca71}}small,b{{font-size:13px;font-weight:750;letter-spacing:1px}}h1{{font-size:clamp(32px,5vw,60px);letter-spacing:-.045em;margin:32px 0 6px}}
p,footer,summary{{color:#b9bec9}}nav{{margin:28px 0}}button,select,a.download{{background:#25262b;border:1px solid #47474e;padding:12px;color:white;font:inherit;border-radius:9px}}
.windows{{display:flex;flex-wrap:wrap;gap:8px;margin-top:26px}}button{{cursor:pointer;font-weight:650}}button[aria-pressed=true]{{background:#ffca71;color:#19130b;border-color:#ffca71}}
section{{display:grid;gap:18px;grid-template-columns:repeat(auto-fill,minmax(min(340px,100%),1fr))}}
article{{background:#202126;border-radius:16px;overflow:hidden}}article div{{padding:20px}}a{{color:inherit;text-decoration:none}}a:hover{{text-decoration:underline}}
img,.fake{{width:100%;aspect-ratio:16/9;object-fit:cover;display:block}}.fake{{display:grid;place-items:center;background:linear-gradient(120deg,#581729,#992e43);font-size:28px;font-weight:800;text-align:center}}
h2{{font-size:21px;margin:12px 0;line-height:1.2}}article p{{margin:10px 0;font-size:14px}}footer{{border-top:1px solid #43444a;padding-top:13px;font-size:14px}}footer strong{{color:#fff;font-size:19px;display:block}}details{{margin-top:22px;line-height:1.6}}summary{{cursor:pointer}}
</style><main><header><b>VIRAL FINDER REGULAR GUIDE &nbsp; / &nbsp; US • EN</b><small>{badges}</small></header>
<h1>Radar de força e hipertrofia</h1>
<p>{len(rows)} vídeos · {len({r['channelId'] for r in rows})} canais com até {limit:,} inscritos · idade na coleta</p>
<div class="windows" role="group" aria-label="Janela de publicação">
<button id="week" aria-pressed="true">Últimos {MAX_DAYS} dias · {len(rows)}</button>
<button id="fresh" aria-pressed="false">Potencial viral · &lt;{FRESH_HOURS}h · {sum(r['fresh'] for r in rows)}</button></div>
<nav><select id="topic" aria-label="Tema"><option value="">Todos os temas</option>{options}</select>
<select id="tier" aria-label="Fase"><option value="">Todas as fases</option><option>Sinal inicial</option><option>Emergente</option><option>Validado</option></select>
<select id="sort" aria-label="Ordenação"><option value="">Prioridade editorial</option><option value="newest">Mais recentes</option><option value="vph">Views/h</option><option value="ratio">Views por inscrito</option><option value="views">Visualizações</option></select>
<a class="download" href="videos.csv" download>CSV completo ↓</a></nav><section>"""
    for i,r in enumerate(rows):
        topic = escape(r['topic'])
        link = escape(r['url'])
        ratio = f"{r['ratio']:.1f}×" if r['ratio'] is not None else "—"
        thumb = (f'<span class="fake">{topic}</span>' if demo else
                 f'<img loading="lazy" alt="" src="https://i.ytimg.com/vi/{escape(r["id"])}/hqdefault.jpg">')
        html += f"""<article data-idx="{i}" data-fresh="{int(r['fresh'])}" data-newest="{-r['ageSeconds']}" data-topic="{topic}" data-tier="{r['tier']}" data-views="{r['views']}" data-vph="{r['avgVph']}" data-ratio="{r['ratio'] or 0}">
<a href="{link}">{thumb}</a><div><header><b>{r['tier']} · {r['score']}/100</b><small>{r['seconds']//60}:{r['seconds']%60:02}</small></header>
<h2><a href="{link}">{escape(r['title'])}</a></h2>
<p>{escape(r['channel'])} · {r['subscribers']:,} inscritos · <b>{r['ageSeconds']//3600}h {r['ageSeconds']//60%60:02}min</b></p>
<p>{topic} · {escape(' · '.join(r['tags']))}</p>
<footer><span><strong>{r['views']:,}</strong>views</span><span><strong>{r['avgVph']:,}</strong>views/h média</span><span><strong>{ratio}</strong>views/inscritos</span></footer></div></article>"""
    return html+"""</section><p id="empty" hidden>Sem resultados para estes filtros.</p>
<details><summary>Como interpretar</summary>Busca em inglês nos EUA. As métricas são globais. Views/h é a média desde a publicação. A nota combina velocidade (35), views em relação aos inscritos (25), afinidade editorial (30) e recência (10). A aba de potencial viral reúne os vídeos qualificados com menos de 72 horas na coleta. Atualize a coleta para renovar os dados. Hábitos e desempenho aparecem por último na ordem editorial. O ranking ajuda a selecionar referências para análise.</details></main>
<script>
const grid=document.querySelector('section'), cards=Array.from(grid.children);
const [topic,tier,sort]=document.querySelectorAll('select');
const fresh=document.querySelector('#fresh'),week=document.querySelector('#week');
function changeWindow(recent){
 fresh.setAttribute('aria-pressed',String(recent));
 week.setAttribute('aria-pressed',String(!recent));
 update();
}
fresh.onclick=()=>changeWindow(true);
week.onclick=()=>changeWindow(false);
function update(){
 const key=sort.value;
 cards.sort((a,b)=>key?b.dataset[key]-a.dataset[key]:a.dataset.idx-b.dataset.idx);
 for(const c of cards){
 c.hidden=!!((fresh.getAttribute('aria-pressed')==='true'&&c.dataset.fresh!=='1')||(topic.value&&topic.value!==c.dataset.topic)||(tier.value&&tier.value!==c.dataset.tier));
 grid.append(c);
 }
 document.querySelector('#empty').hidden=cards.some(c=>!c.hidden);
}
document.querySelectorAll('select').forEach(e=>e.onchange=update);
update();
</script></html>"""

def save(rows, now, limit, demo=False, notices=None):
    root = Path("demo" if demo else "reports")
    root.mkdir(exist_ok=True)
    data = json.dumps(rows,ensure_ascii=False,indent=2)
    (root/"videos.json").write_text(data,encoding="utf-8")
    with (root/"videos.csv").open("w",encoding="utf-8-sig",newline="") as f:
        writer=csv.writer(f,lineterminator="\n")
        writer.writerow(rows[0].keys() if rows else ["id","title","published","url"])
        for r in rows:
            cells = [" | ".join(x) if isinstance(x,list) else x for x in r.values()]
            writer.writerow(["'"+x if isinstance(x,str) and x.lstrip().startswith(("=","+","-","@")) else x for x in cells])
    (root/"index.html").write_text(render(rows,now,limit,demo,notices),encoding="utf-8")
    print(f"{len(rows)} vídeos em {root}/index.html")

def example(now,limit):
    rows=[]
    for i,(title,subs,views,hours) in enumerate([
        ("How Skinny Guys Build Muscle Without a Gym",3200,87000,118),
        ("Why Tendon Training Makes You Stronger",1800,7400,32),
        ("What Coffee Before a Workout Actually Does",4900,69000,136),
        ("Your First Pull-Up at Home",900,4200,42),
        ("Isometric Holds for Beginners",4200,18000,26),
        ("Build Grip Strength With No Equipment",1100,1600,9),
    ]):
        sn=dict(title=title,channelTitle=f"Exemplo {i+1}",channelId=str(i),
                publishedAt=(now-timedelta(hours=hours)).isoformat())
        v=dict(id=str(i),snippet=sn,statistics=dict(viewCount=views),contentDetails=dict(duration="PT10M28S"))
        if row:=evaluate(v,dict(statistics=dict(subscriberCount=subs)),now,limit):
            rows.append(dict(row,url="#",query="demo"))
    return sorted(rows,key=lambda r:(r["topic"] in TOPICS,r["score"]),reverse=True)

if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--max-subs",type=int,default=50000)
    parser.add_argument("--demo",action="store_true")
    parser.add_argument("--compact",action="store_true",help="Apenas a faixa medium do YouTube, 32 buscas")
    args=parser.parse_args()
    if args.max_subs < 1:
        parser.error("O limite de inscritos deve ser positivo.")
    if not args.demo and not os.getenv("YOUTUBE_API_KEY"):
        parser.error("Defina YOUTUBE_API_KEY ou use --demo para testar sem chave.")
    now=datetime.now(timezone.utc)
    notices=[]
    try:
        rows=example(now,args.max_subs) if args.demo else collect(
            now,args.max_subs,notices=notices,durations=("medium",) if args.compact else ("medium","long"))
    except (RuntimeError,OSError,ValueError) as err:
        raise SystemExit(f"Coleta interrompida. Relatório preservado. {err}")
    save(rows,now,args.max_subs,args.demo,notices)
