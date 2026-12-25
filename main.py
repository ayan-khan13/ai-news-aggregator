import secrets
from datetime import date
from fastapi import FastAPI, Request, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from config import connect, os, ROOT
from news import refresh, SOURCES, claim_refresh, run_refresh
from fastapi import BackgroundTasks
from ai import summarize

app = FastAPI()
app.add_middleware(CORSMiddleware,allow_origins=[os.getenv('FRONTEND_ORIGIN','http://localhost:5173')],
                   allow_methods=['GET','POST'],allow_headers=['Authorization','Content-Type'])

@app.get('/news')
def news(q:str=Query('',max_length=150), topic:str='', source:str='', since:date|None=None,
         view:str='latest', ids:str=Query('',pattern=r'^([0-9]{1,15},?)*$',max_length=3000),
         offset:int=Query(0,ge=0,le=100000)):
    filters,params = [],[]
    if q:
        filters.append("strpos(lower(a.title||' '||a.body),lower(%s))>0")
        params.append(q)
    for column,value in [('topic',topic),('source',source)]:
        if value:
            filters.append('a.'+column+'=%s')
            params.append(value)
    if since:
        filters.append('a.published >= %s')
        params.append(since)
    if view=='saved':
        filters.append('a.id=any(%s)')
        params.append([int(x) for x in ids.split(',') if x])
    if view=='brief':
        filters.append("coalesce(a.published,a.collected)>now()-interval '7 days'")
    where = ' where '+' and '.join(filters) if filters else ''
    size = 6 if view=='brief' else 20
    with connect() as db:
        results = db.execute("""select a.id,a.title,a.url,a.topic,a.source,a.published,a.collected,
            left(a.body,320) as description,s.content,s.basis,
            (select json_agg(json_build_object('source',b.source,'url',b.url,'title',b.title))
            from articles b where b.story=a.story and b.source<>a.source) as related
            from articles a left join summaries s on s.article=a.id"""+where+
            ' order by a.published desc nulls last,a.id desc limit %s offset %s',
            params+[size+1,offset]).fetchall()
        metrics = db.execute("""select source,topic,count(*) as n from articles
            where collected>now()-interval '7 days' group by source,topic""").fetchall()
        status = db.execute('select success,message from refresh where id=1').fetchone()
        brief_hours = 24
        if view=='brief':
            cutoff = db.execute("select now()-interval '24 hours' as cutoff").fetchone()['cutoff']
            today = [row for row in results if (row['published'] or row['collected'])>cutoff]
            if today:
                results = today
            else:
                brief_hours = 168
    return dict(brief_hours=brief_hours,items=results[:size],more=len(results)>size and view!='brief',sources=list(SOURCES),metrics=metrics,status=status)

def finish_refresh(db):
    with db:
        try:
            run_refresh(db)
        except Exception:
            db.execute("update refresh set message='Update failed. Try again later.' where id=1")
            raise

@app.post('/refresh')
def manual(tasks: BackgroundTasks):
    db = connect()
    try:
        result = claim_refresh(db)
        if result:
            db.close()
            return result
        # Keep the session lock until the worker closes this connection.
        tasks.add_task(finish_refresh, db)
        return {'running':True,'message':'Checking feeds in the background.'}
    except Exception:
        db.close()
        raise

@app.get('/refresh/status')
def refresh_status():
    with connect() as db:
        state = db.execute("""select message,success,not pg_try_advisory_lock(1) as running
            from refresh where id=1""").fetchone()
        if not state['running'] and state['message']=='Refreshing':
            state['message']='Update interrupted. Try again later.'
        return state

@app.post('/scheduled')
def scheduled(request:Request):
    token = os.getenv('REFRESH_SECRET')
    if not token or not secrets.compare_digest(request.headers.get('authorization','').encode(), ('Bearer '+token).encode()):
        raise HTTPException(401)
    with connect() as db:
        result = refresh(db)
    if result.get('failed'):
        raise HTTPException(503,detail=result['message'])
    return result

@app.post('/summary/{article_id}')
def summary(article_id:int,request:Request):
    try:
        with connect() as db:
            return summarize(db,article_id,request.client.host)
    except Exception:
        raise HTTPException(503,'Summary temporarily unavailable')

if __name__=='__main__':
    with connect() as db:
        db.execute((ROOT/'schema.sql').read_text(encoding='utf-8-sig'))

