"""Small same-origin HTTP app. Standard library keeps simulation/demo installation-free."""
from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler
from pathlib import Path
from threading import Thread, Lock, BoundedSemaphore, Condition
from collections import OrderedDict, defaultdict, deque
from urllib.parse import urlparse
import hashlib, secrets, json, os, time, mimetypes, logging
from .schema import Rule, RuleError, BASELINE, OBJECTIVES
from .model import DATA, CAL, Assumptions
from .agents import interpret, run_experiment, compare_revision, MODEL, VERTEX

ROOT=Path(__file__).resolve().parent.parent
LOCK=Lock();CHANGED=Condition(LOCK);SLOTS=BoundedSemaphore(2)
JOBS=OrderedDict(); INTERPRETATIONS=OrderedDict(); CACHE=OrderedDict(); RATES=defaultdict(deque)
TTL=3600

def fingerprint(d):return hashlib.sha256(json.dumps(d,sort_keys=True).encode()).hexdigest()
def token():return secrets.token_urlsafe(24)

def prune():
    now=time.time()
    for collection in (JOBS,INTERPRETATIONS,CACHE):
        for key,value in list(collection.items()):
            if now-value['created']>TTL:collection.pop(key,None)
        while len(collection)>64:collection.popitem(last=False)
    for key,values in list(RATES.items()):
        while values and now-values[0]>3600:values.popleft()
        if not values:del RATES[key]


def create_job(fn,cache_key=None):
    if not SLOTS.acquire(blocking=False):raise RuleError('Two searches are running. Please try again shortly.')
    job_id=token();job={'id':job_id,'created':time.time(),'status':'running','events':[],'result':None,'error':None}
    with LOCK:
        prune();JOBS[job_id]=job
    def emit(stage,message):
        with CHANGED:
            job['events'].append({'stage':stage,'message':message,'elapsed':round(time.time()-job['created'],2)})
            CHANGED.notify_all()
    def work():
        try:
            result=fn(emit)
            if result.get('revision'):result['revision_hash']=fingerprint(result['revision'])
            with LOCK:
                job.update(status='complete',result=result)
                CHANGED.notify_all()
                if cache_key:CACHE[cache_key]={'created':time.time(),'result':result}
        except Exception:
            logging.exception('Bounded search failed')
            with CHANGED:
                job.update(status='failed',error='Search failed. Try again or choose an example rule.')
                CHANGED.notify_all()
        finally:SLOTS.release()
    Thread(target=work,daemon=True).start()
    return job_id

class Handler(BaseHTTPRequestHandler):
    server_version='Rulemaker'
    def log_message(self,fmt,*args):
        # Do not log free-text prompts or approval tokens.
        logging.info('%s %s',self.command,self.path.split('?')[0])
    def headers_out(self,status,ctype='application/json',length=None):
        self.send_response(status);self.send_header('Content-Type',ctype)
        self.send_header('X-Content-Type-Options','nosniff');self.send_header('Referrer-Policy','no-referrer')
        self.send_header('Content-Security-Policy',"default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; connect-src 'self'; frame-ancestors 'none'; base-uri 'none'; form-action 'self'")
        self.send_header('Cache-Control','no-store' if ctype=='application/json' else 'public, max-age=300')
        if length is not None:self.send_header('Content-Length',str(length))
        self.end_headers()
    def send_json(self,data,status=200):
        raw=json.dumps(data,allow_nan=False).encode();self.headers_out(status,length=len(raw));self.wfile.write(raw)
    def do_GET(self):
        path=urlparse(self.path).path
        if path=='/health':return self.send_json({'status':'ok','service':'rulemaker','model':MODEL,'vertex_enabled':VERTEX,'dataset_session':9472})
        if path=='/api/config':return self.send_json({'baseline':BASELINE.dict(),'calibration':CAL,'data':DATA,'objectives':sorted(OBJECTIVES),'vertex_enabled':VERTEX,'model':MODEL})
        if path.startswith('/api/jobs/'):
            with LOCK:
                prune();job=JOBS.get(path.split('/')[-1])
                if job is None:return self.send_json({'error':'Search expired or instance restarted. Please run again.'},410)
                if job['status']=='running':
                    count=len(job['events'])
                    CHANGED.wait_for(lambda:job['status']!='running' or len(job['events'])!=count,timeout=20)
                snapshot=json.loads(json.dumps(job))
            return self.send_json(snapshot)
        file=ROOT/'static'/('index.html' if path=='/' else path.lstrip('/'))
        try:
            if not file.resolve().is_relative_to((ROOT/'static').resolve()) or not file.is_file():return self.send_json({'error':'Not found'},404)
        except AttributeError:
            if (ROOT/'static').resolve() not in file.resolve().parents or not file.is_file():return self.send_json({'error':'Not found'},404)
        raw=file.read_bytes();self.headers_out(200,mimetypes.guess_type(file.name)[0] or 'application/octet-stream',len(raw));self.wfile.write(raw)
    def do_POST(self):
        try:
            origin=self.headers.get('Origin')
            if origin and urlparse(origin).netloc!=self.headers.get('Host'):return self.send_json({'error':'Same-origin requests only.'},403)
            if self.headers.get_content_type()!='application/json':return self.send_json({'error':'Use application/json.'},415)
            length=int(self.headers.get('Content-Length','0'))
            if not 0<length<=8192:return self.send_json({'error':'Request must be 1–8192 bytes.'},413)
            data=json.loads(self.rfile.read(length))
            if not isinstance(data,dict):raise RuleError('Request must be a JSON object.')
            path=urlparse(self.path).path
            # Per-instance quota, including cache hits; not a global cost guarantee.
            key=(self.client_address[0],path)
            with LOCK:
                prune();q=RATES[key];limit=12 if path=='/api/interpret' else 10
                if len(q)>=limit:return self.send_json({'error':'Hourly request budget reached. Try again later.'},429)
                q.append(time.time())
            if path=='/api/interpret':
                a=Assumptions.parse(data.get('assumptions'));objective=data.get('objective','diversity')
                out=interpret(data.get('text'),objective);approval=token()
                with LOCK:INTERPRETATIONS[approval]={'created':time.time(),'rule':out['rule'],'objective':objective,'assumptions':a.dict()}
                return self.send_json({**out,'approval_token':approval,'objective':objective,'assumptions':a.dict()})
            if path=='/api/run':
                if data.get('approved') is not True:raise RuleError('Approve the structured interpretation before searching.')
                with LOCK:context=INTERPRETATIONS.get(data.get('approval_token',''))
                if not context:raise RuleError('Interpretation expired. Interpret and approve again.')
                key=fingerprint({k:v for k,v in context.items() if k!='created'})
                with LOCK:cached=CACHE.get(key)
                if cached:
                    jid=token()
                    with LOCK:JOBS[jid]={'id':jid,'created':time.time(),'status':'complete','events':[{'stage':'cache','message':'Identical verified experiment reused from the one-hour cache','elapsed':0}],'result':cached['result'],'error':None}
                else:jid=create_job(lambda emit:run_experiment(Rule.parse(context['rule']),context['objective'],Assumptions.parse(context['assumptions']),emit),key)
                return self.send_json({'job_id':jid},202)
            if path=='/api/approve-revision':
                if data.get('approved')is not True:raise RuleError('Explicit revision approval is required.')
                with LOCK:original=JOBS.get(data.get('job_id',''))
                if not original or original['status']!='complete' or 'original' not in original['result']:raise RuleError('Original experiment expired or not ready.')
                if data.get('revision_hash')!=fingerprint(original['result']['revision']):raise RuleError('Revision changed. Review the proposed revision again.')
                jid=create_job(lambda emit:compare_revision(original['result'],emit))
                return self.send_json({'job_id':jid},202)
            return self.send_json({'error':'Not found'},404)
        except (RuleError,ValueError,TypeError,KeyError) as e:return self.send_json({'error':str(e)[:700]},422)
        except Exception:
            logging.exception('Request failed');return self.send_json({'error':'Request failed. Try again.'},500)

    def finish(self):
        try:super().finish()
        except (BrokenPipeError,ConnectionResetError):pass


def main():
    logging.basicConfig(level=logging.INFO)
    port=int(os.getenv('PORT','8080'))
    print('Rulemaker listening on http://127.0.0.1:'+str(port),flush=True)
    ThreadingHTTPServer(('0.0.0.0',port),Handler).serve_forever()

if __name__=='__main__':main()
