import os
from concurrent.futures import ThreadPoolExecutor
from threading import Event
import httpx
import pytest
from fastapi.testclient import TestClient
import main, news, ai
from config import connect, ROOT

def test_parse():
    feed = b'<rss><channel><item><title>New model</title><link>https://example.org/a/?utm_source=x</link></item></channel></rss>'
    assert list(news.parse(feed))[0][1]=='https://example.org/a'
    assert not news.collect('http://localhost/')

def test_grouping():
    assert news.similarity('Introducing Gemini 3 Flash model','Gemini 3 Flash model released')>.55
    assert news.similarity('AI agents for coding','AI agents for biology')==0

def test_material(monkeypatch):
    article = dict(body='short',url='https://openai.com/test',source='OpenAI')
    monkeypatch.setenv('EXTRACTION_HOSTS','')
    assert not news.material(article)
    monkeypatch.setenv('EXTRACTION_HOSTS','openai.com')
    monkeypatch.setattr(news,'fetch',lambda url,size: b'User-agent: *\nAllow: /' if url.endswith('robots.txt') else b'<article><p>'+b'word '*80+b'</p></article>')
    assert news.material(article)[1]=='Article excerpt'
    article['body']='word '*90
    assert news.material(article)[1]=='Feed'

def test_auth(monkeypatch):
    monkeypatch.setenv('REFRESH_SECRET','test')
    assert TestClient(main.app).post('/scheduled').status_code==401

@pytest.mark.parametrize('key,value',[('minute',5),('day',20),('short_tokens',3900),('tokens',29999),('paused',True)])
def test_limits(key,value):
    stats = dict(minute=0,day=0,short_tokens=0,tokens=0,paused=False)
    assert ai.within_budget(stats,1512)
    stats[key]=value
    assert not ai.within_budget(stats,1512)

def test_retry(monkeypatch):
    calls=[]
    monkeypatch.setenv('GROQ_API_KEY','mock')
    monkeypatch.setattr(ai,'reserve',lambda db:1)
    monkeypatch.setattr(ai.time,'sleep',lambda seconds:None)
    monkeypatch.setattr(ai.httpx,'post',lambda *args,**kwargs:calls.append(1) or httpx.Response(429,headers={'retry-after':'2'}))
    class DB:
        def execute(self,*args): pass
    assert 'rate limit' in ai.generate(DB(),{})['message']
    assert len(calls)==2

@pytest.mark.skipif(not os.getenv('TEST_DATABASE_URL'),reason='Requires disposable PostgreSQL')
def test_database(monkeypatch):
    monkeypatch.setenv('DATABASE_URL',os.environ['TEST_DATABASE_URL'])
    monkeypatch.setenv('GROQ_API_KEY','mock')
    monkeypatch.setenv('EXTRACTION_HOSTS','')
    monkeypatch.setattr(news,'SOURCES',{'Good':'https://good.org/','Bad':'https://bad.org/'})
    entry=('id','https://good.org/a','Research study','evidence '*80,None)
    monkeypatch.setattr(news,'collect',lambda url:[entry,entry] if 'good' in url else [])
    import uuid
    schema = 'test_'+uuid.uuid4().hex
    with connect() as db:
        db.execute('create schema '+schema)
        monkeypatch.setenv('PGOPTIONS','-c search_path='+schema)
        db.execute('set search_path='+schema)
        db.execute((ROOT/'schema.sql').read_text(encoding='utf-8-sig'))
        db.execute('update refresh set started=null')
        assert news.refresh(db)['failed']==1
        news.save(db,'Good',('other','https://good.org/b','Short','tiny',None))
    client=TestClient(main.app)
    items=client.get('/news?q=evidence&source=Good&topic=Research').json()['items']
    assert len(items)==1
    id=items[0]['id']
    assert not client.get('/news?since=2025-01-01&source=Good').json()['items']
    short=client.get('/news?q=tiny&source=Good').json()['items'][0]['id']
    assert 'Insufficient' in client.post(f'/summary/{short}').json()['message']
    started,finish=Event(),Event()
    calls=[]
    def mock(*args,**kwargs):
        calls.append(1)
        started.set()
        finish.wait(5)
        return httpx.Response(200,request=httpx.Request('POST','https://example.org'),json={'usage':{'total_tokens':324},'choices':[{'finish_reason':'stop','message':{'content':'{"summary":"The study contains evidence.","why":"No clear implication in the text.","topic":"Research"}'}}]})
    monkeypatch.setattr(ai.httpx,'post',mock)
    path=f'/summary/{id}'
    with ThreadPoolExecutor(1) as pool:
        work=pool.submit(client.post,path)
        assert started.wait(5)
        assert client.post(path).json()['queued']
        finish.set()
        assert work.result().json()==client.post(path).json()
    assert len(calls)==1
    with connect() as db:
        assert db.execute('select actual from attempts order by id desc limit 1').fetchone()['actual']==324





