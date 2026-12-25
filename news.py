import socket, ipaddress, http.client, ssl, re, math, logging
from urllib.parse import urlsplit, urlunsplit, parse_qsl, urlencode
from urllib.robotparser import RobotFileParser
from datetime import datetime, timezone
from concurrent.futures import ThreadPoolExecutor
from collections import Counter
import feedparser
from bs4 import BeautifulSoup
from embedding import score
from config import SOURCES, limit, lock, os

def normalize(url):
    p = urlsplit(url)
    if p.scheme!='https' or not p.hostname or p.username or p.password or p.port not in (None,443):
        raise ValueError('Unsafe URL')
    query = [(k,v) for k,v in parse_qsl(p.query) if not k.lower().startswith('utm_') and k not in ('fbclid','gclid')]
    return urlunsplit(('https',p.hostname,p.path.rstrip('/') or '/',urlencode(query),''))

def fetch(url, size=5000000):
    p = urlsplit(url)
    normalize(url)
    address = socket.getaddrinfo(p.hostname,443,type=socket.SOCK_STREAM)[0][4][0]
    if not ipaddress.ip_address(address).is_global:
        raise ValueError('Private address')
    # Pin the checked IP while retaining hostname verification for TLS.
    conn = http.client.HTTPSConnection(p.hostname,timeout=10,context=ssl.create_default_context())
    conn._create_connection = lambda addr, *args: socket.create_connection((address,443),10)
    try:
        conn.request('GET', p.path+('?' + p.query if p.query else ''), headers={'User-Agent':'AIUpdates/1.0'})
        response = conn.getresponse()
        if response.status!=200:
            raise ValueError('Unexpected HTTP status')
        data = response.read(size+1)
        if len(data)>size:
            raise ValueError('Oversized response')
        return data
    finally:
        conn.close()

def plain(html):
    return ' '.join(BeautifulSoup(html,'html.parser').get_text(' ',strip=True).split())

def parse(data):
    for entry in feedparser.parse(data).entries[:40]:
        try:
            url = normalize(entry.link)
            title = plain(entry.title)[:500]
            date = entry.get('published_parsed') or entry.get('updated_parsed')
            published = datetime(*date[:6],tzinfo=timezone.utc) if date else None
            body = plain(entry.content[0].value if entry.get('content') else entry.get('summary',''))
            if title:
                yield (entry.get('id','').strip()[:1000] or None,url,title,body[:12000],published)
        except (ValueError,AttributeError,IndexError):
            continue

def material(article):
    body = article['body']
    if len(body.split())>=65:
        return body,'Feed'
    url = article['url']
    host = urlsplit(url).hostname
    if host not in os.getenv('EXTRACTION_HOSTS','').split(',') or host!=urlsplit(SOURCES[article['source']]).hostname:
        return None
    robots = RobotFileParser()
    robots.parse(fetch('https://'+host+'/robots.txt',200000).decode().splitlines())
    if not robots.can_fetch('AIUpdates',url):
        return None
    page = BeautifulSoup(fetch(url,1500000),'html.parser')
    article_tag = page.find('article')
    if article_tag:
        body = ' '.join(p.get_text(' ',strip=True) for p in article_tag.find_all('p'))
        if len(body.split())>=65:
            return body,'Article excerpt'

TOPICS = {'Research':'research paper study benchmark dataset science',
          'Models':'model models llm gpt gemini llama nemotron transformer',
          'Agents':'agent agents agentic robotics robot',
          'Tools':'api platform tools developer cloud software sdk',
          'Safety':'safety privacy security alignment policy'}
def words(title):
    return set(re.findall(r'[a-z0-9]+',title.lower()))

def topic(title):
    tokens = words(title)
    scores = {key:len(tokens.intersection(value.split())) for key,value in TOPICS.items()}
    return max(scores,key=scores.get) if max(scores.values()) else 'Industry'

def similarity(a,b):
    ignore = set('the a with to for in of on and new ai introducing from how our is at'.split())
    left,right = words(a)-ignore,words(b)-ignore
    common = left & right
    if len(common)<3 or not common-set('model models language large research learning machine deep agents agent'.split()):
        return 0
    return len(common)/math.sqrt(len(left)*len(right))

def save_batch(db, source, entries):
    values = [(source, *entry, topic(entry[2])) for entry in entries]
    with db.transaction():
        cursor = db.cursor()
        cursor.executemany("""insert into articles(source,guid,url,title,body,published,topic)
            values (%s,%s,%s,%s,%s,%s,%s) on conflict do nothing returning id,title""",
            values, returning=True)
        added = []
        while True:
            added.extend(cursor.fetchall())
            if not cursor.nextset():
                break
        if not added:
            return 0
        recent = db.execute("""select story,title from articles where source<>%s and
            collected>now()-interval '14 days' order by collected desc,id desc limit 500""",
            (source,)).fetchall()
        updates = []
        separate = []
        for article in added:
            title = article['title']
            def match(row):
                other = row['title']
                return score(title,other,similarity(title,other))
            best = max(recent,key=match,default=None)
            if best and match(best)>=float(os.getenv('GROUP_THRESHOLD','0.82')):
                updates.append((best['story'],article['id']))
            else:
                separate.append(article['id'])
        if separate:
            stories = db.execute("""insert into stories(id) overriding system value
                select nextval(pg_get_serial_sequence('stories','id'))
                from generate_series(1,%s::int) returning id""",(len(separate),)).fetchall()
            updates.extend((story['id'],key) for story,key in zip(stories,separate))
        cursor.executemany('update articles set story=%s where id=%s',updates)
        return len(added)

def save(db,source,entry):
    return save_batch(db,source,[entry])

def collect(url):
    try:
        return list(parse(fetch(url)))
    except Exception:
        return []

def claim_refresh(db):
    if not lock(db,1):
        return {'message':'Checking feeds in the background.', 'running':True}
    if not db.execute("""update refresh set started=now(),message='Refreshing' where id=1
        and (started is null or started<now()-make_interval(secs=>%s)) returning id""",
        (limit('COOLDOWN_SECONDS',300),)).fetchone():
        return {'message':'Recently checked. Please wait before refreshing again.'}
    return None

def refresh(db):
    return claim_refresh(db) or run_refresh(db)

def run_refresh(db):
    failures = []
    added = 0
    with ThreadPoolExecutor(6) as pool:
        jobs = {name:pool.submit(collect,url) for name,url in SOURCES.items()}
        feeds = {name:job.result() for name,job in jobs.items()}

    # Skip existing URLs and source identifiers before sending article bodies.
    urls = [entry[1] for entries in feeds.values() for entry in entries]
    guids = [entry[0] for entries in feeds.values() for entry in entries if entry[0]]
    known = db.execute("""select source,guid,url from articles
        where url=any(%s) or guid=any(%s)""",(urls,guids)).fetchall()
    seen_urls = {row['url'] for row in known}
    seen_ids = {(row['source'],row['guid']) for row in known if row['guid']}
    db.cursor().executemany("""insert into sources(name,feed,checked) values (%s,%s,now())
        on conflict(name) do update set feed=excluded.feed,checked=now()""",list(SOURCES.items()))
    for name,entries in feeds.items():
        if not entries:
            failures.append(name)
            continue
        fresh = [entry for entry in entries if entry[1] not in seen_urls
                 and (name,entry[0]) not in seen_ids]
        if fresh:
            try:
                added += save_batch(db,name,fresh)
            except Exception:
                logging.warning("Could not store feed for %s",name)
                failures.append(name)
    db.execute("""update sources set error=case when name=any(%s) then 'Unavailable' end,
        success=case when name=any(%s) then success else now() end where name=any(%s)""",
        (failures,failures,list(SOURCES)))
    message = f'{added} new articles' if added else 'No new articles'
    if failures:
        message = 'Unavailable: '+', '.join(failures)+'. '+message
    db.execute('update refresh set message=%s,success=case when %s then now() else success end where id=1',
               (message,len(failures)<len(SOURCES)))
    return {'message':message,'failed':len(failures),'added':added}
