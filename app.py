import os, sqlite3, secrets, hmac
from flask import Flask, request, session, redirect, render_template_string, abort, Response
from werkzeug.security import generate_password_hash, check_password_hash
app=Flask(__name__); app.secret_key=os.environ['SECRET_KEY']; app.config.update(SESSION_COOKIE_HTTPONLY=True,SESSION_COOKIE_SAMESITE='Lax',SESSION_COOKIE_SECURE=os.getenv('HTTPS','1')=='1')
DB=os.getenv('DATABASE','sile.db')
SUB=['Português','Matemática','História','Geografia','CFB','Inglês','Estudos Amazônicos','Religião','Educação Física','Artes']
EARLY=['EDUCAÇÃO INFANTIL 100H']+[f'{i}º ANO 100H' for i in range(1,6)]+[x+' 100H' for x in ['1º E 2º ANO','1º AO 3º ANO','2º E 3º ANO','3º E 4º ANO','3º AO 5º ANO','4º E 5º ANO']]
H=[5,10,15,20,25,30,35,40,50,55,60,65,70,75,80,85,90,95,100,105,110,115,120,125,130]
SUP=['Auxiliar administrativo','Secretário escolar','Auxiliar de serviços gerais','Merendeiro(a)','Vigia','Porteiro(a)','Cuidador escolar','Monitor escolar','Auxiliar de sala','Agente de portaria','Bibliotecário(a)','Motorista','Barqueiro','Piloto de embarcação','Outro apoio']; MG=['GESTOR(A)','COORDENADOR(A)']
PROF_APOIO='Professor de Apoio'
CATS={'Professor':'budget_teacher','Equipe gestora':'budget_management'}
def db():
 c=sqlite3.connect(DB,timeout=20); c.row_factory=sqlite3.Row; c.execute('PRAGMA foreign_keys=ON'); return c
SCHOOL_GROUPS={'Campo': ['Andréa Raulino', 'Boa Esperança', 'Dalva Patriarca', 'Elmo Balbinote', 'Escola de Aplicação Saberes da Terra', 'Estefânia Monteiro', 'Ezídio Maciel', 'Fonte de Luz', 'Marechal Deodoro da Fonseca', 'Milagre de Jesus', 'Nova Canaã', 'Nova Esperança', 'Salmo 23', 'Santa Luzia', 'Santa Maria', 'Santo Ezequiel Moreno', 'São Sebastião (Tiago)', 'SIMEP', 'Walter Garcia'], 'Cidade': ['Abel Figueiredo', 'Alcides Monteiro', 'Arco-Íris', 'Armando Pinto Gomes', 'Dilma Carvalho', 'José Câmara Soares Filho', 'Júlia Barbalho', 'Juventude La Paz', 'Maria de Lourdes da Cunha Brasil', 'Marcionílio Vieira', 'Odiléia da Silva Brito', 'Paulo Afonso de Azevedo Mesquita', 'Rafael Gonzaga', 'Terezinha de Jesus', 'Vicente Monteiro'], 'Educação Infantil': ['Ana Célia', 'Ana Margarida', 'Benedita do Prado', 'Benedito Magno', 'Benedito Nunes', 'Dom José Luiz Azcona Hermoso', 'Walbert Lima de Carvalho']}
with db() as c:
 c.executescript('''CREATE TABLE IF NOT EXISTS schools(id INTEGER PRIMARY KEY,name TEXT NOT NULL,parent INTEGER REFERENCES schools(id),budget INTEGER NOT NULL DEFAULT 0,status TEXT DEFAULT 'Em preenchimento'); CREATE TABLE IF NOT EXISTS users(email TEXT PRIMARY KEY,pw TEXT NOT NULL,school INTEGER REFERENCES schools(id)); CREATE TABLE IF NOT EXISTS people(id TEXT PRIMARY KEY,name TEXT NOT NULL); CREATE TABLE IF NOT EXISTS allocations(id INTEGER PRIMARY KEY,person TEXT REFERENCES people(id),school INTEGER REFERENCES schools(id),category TEXT,regime TEXT,component TEXT,hours INTEGER NOT NULL CHECK((category='Apoio' AND hours=0) OR (category<>'Apoio' AND hours BETWEEN 1 AND 200))); CREATE TABLE IF NOT EXISTS audit(id INTEGER PRIMARY KEY,at TEXT DEFAULT CURRENT_TIMESTAMP,email TEXT,action TEXT);''')
 if 'budget_support' in [r[1] for r in c.execute('PRAGMA table_info(schools)')]:
  raise RuntimeError('Banco anterior: migração manual necessária para remover CH de apoio; preserve o backup.')
 for col in CATS.values():
  if col not in [r[1] for r in c.execute('PRAGMA table_info(schools)')]:
   if c.execute('SELECT 1 FROM schools WHERE budget>0 LIMIT 1').fetchone(): raise RuntimeError('Banco anterior com orçamento global: migração manual por categoria necessária.')
   c.execute(f'ALTER TABLE schools ADD COLUMN {col} INTEGER NOT NULL DEFAULT 0')
 if 'kind' not in [r[1] for r in c.execute('PRAGMA table_info(schools)')]:
  c.execute("ALTER TABLE schools ADD COLUMN kind TEXT NOT NULL DEFAULT 'Campo'")
 if c.execute('SELECT 1 FROM schools WHERE name LIKE ? LIMIT 1',('Referência % — a cadastrar',)).fetchone():
  raise RuntimeError('Banco antigo: migração manual necessária; preserve o backup.')
 if not c.execute('SELECT 1 FROM schools').fetchone():
  c.executemany('INSERT INTO schools(name,kind) VALUES (?,?)',[(name,kind) for kind,names in SCHOOL_GROUPS.items() for name in names])
 if not c.execute('SELECT 1 FROM users WHERE school IS NULL').fetchone():
  pw=os.environ['ADMIN_PASSWORD']; assert len(pw)>=12; c.execute('INSERT INTO users VALUES (?,?,NULL)',(os.environ['ADMIN_EMAIL'].lower(),generate_password_hash(pw)))
with db() as c:
 if 'turma' not in [r[1] for r in c.execute('PRAGMA table_info(allocations)')]: c.execute("ALTER TABLE allocations ADD COLUMN turma TEXT NOT NULL DEFAULT ''")
 c.execute("""CREATE TABLE IF NOT EXISTS attendance(school INTEGER REFERENCES schools(id),person TEXT REFERENCES people(id),category TEXT,day TEXT,name TEXT,regime TEXT,functions TEXT,status TEXT,extra INTEGER NOT NULL DEFAULT 0,note TEXT,updated_by TEXT,updated_at TEXT DEFAULT CURRENT_TIMESTAMP,PRIMARY KEY(school,person,category,day))""")
BASE='''<!doctype html><html lang="pt-BR"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>SILE | SEMED Portel</title><style> *{box-sizing:border-box}body{margin:0;background:#f1f5f9;color:#18334c;font:15px system-ui}header{background:#12365b;color:white;padding:22px 5%;display:flex;justify-content:space-between;align-items:center}main{max-width:1200px;margin:auto;padding:24px}section{background:white;border:1px solid #dbe4ee;border-radius:12px;padding:20px;margin:16px 0}h1,h2{margin:0 0 14px}h2{font-size:19px}input,select,button{padding:10px;border:1px solid #c5d3e0;border-radius:7px;font:inherit;max-width:100%}button{background:#1765a5;color:white;border:0;cursor:pointer}form{display:flex;flex-wrap:wrap;gap:9px;align-items:center}label{display:grid;gap:4px;font-size:13px}table{border-collapse:collapse;width:100%;font-size:14px}td,th{padding:10px;text-align:left;border-bottom:1px solid #e1e8ef}th{background:#edf4fa}.scroll{overflow:auto}.metrics{display:grid;grid-template-columns:repeat(auto-fit,minmax(160px,1fr));gap:12px}.metrics section{margin:0}.num{font-size:30px;font-weight:bold}a{color:#1765a5}header a{color:white}.error{color:#a21b25}</style><header><div><strong>SEMED PORTEL</strong><br>SILE · Lotação Escolar 2027</div>{% if session.get('email') %}<form method="post" action="/logout"><input type="hidden" name="csrf" value="{{session.csrf}}"><button>Sair</button></form>{% endif %}</header><main>'''
END='</main></html>'
def page(body,**kw): return render_template_string(BASE+body+END,**kw)
def token():
 if 'csrf' not in session: session['csrf']=secrets.token_hex(24)
@app.before_request
def protect():
 token()
 if request.method=='POST' and not hmac.compare_digest(request.form.get('csrf',''),session['csrf']): abort(403)
@app.route('/login',methods=['GET','POST'])
def login():
 err=''
 if request.method=='POST':
  with db() as c: u=c.execute('SELECT * FROM users WHERE email=?',(request.form['email'].lower().strip(),)).fetchone()
  if u and check_password_hash(u['pw'],request.form['password']): session.clear(); session['email']=u['email']; token(); return redirect('/')
  err='Credenciais inválidas.'
 return page('''<section style="max-width:460px;margin:50px auto"><h1>Acesso individual</h1><p>Entre com seu e-mail institucional.</p><p class="error">{{err}}</p><form method="post"><input type="hidden" name="csrf" value="{{session.csrf}}"><label>E-mail<input type="email" name="email" required></label><label>Senha<input type="password" name="password" required></label><button>Entrar</button></form></section>''',err=err)
@app.post('/logout')
def logout(): session.clear(); return redirect('/login')
def user(c):
 u=c.execute('SELECT * FROM users WHERE email=?',(session.get('email',''),)).fetchone()
 if not u: abort(401)
 return u
def scope(c,u): return [r['id'] for r in c.execute('SELECT id FROM schools WHERE ? IS NULL OR id=? OR parent=?',(u['school'],u['school'],u['school']))]
def root(c,s):
 r=c.execute('SELECT * FROM schools WHERE id=?',(s,)).fetchone(); return c.execute('SELECT * FROM schools WHERE id=?',(r['parent'] or s,)).fetchone()
def editable(c,u,s):
 if s not in scope(c,u): abort(403)
 if root(c,s)['status']!='Em preenchimento': c.execute("UPDATE schools SET status='Em preenchimento' WHERE id=?",(root(c,s)['id'],))
def category_used(c,s,cat):
 return c.execute('SELECT COALESCE(SUM(a.hours),0) FROM allocations a JOIN schools s ON s.id=a.school WHERE (s.id=? OR s.parent=?) AND a.category=?',(s,s,cat)).fetchone()[0]
def audit(c,u,a): c.execute('INSERT INTO audit(email,action) VALUES (?,?)',(u['email'],a))
@app.route('/',methods=['GET','POST'])
def home():
 if not session.get('email'): return redirect('/login')
 err=''
 with db() as c:
  u=user(c); admin=u['school'] is None; ids=scope(c,u)
  if request.method=='POST':
   try:
    c.execute('BEGIN IMMEDIATE'); f=request.form; a=f['action']
    if a in ('add','edit'):
     previous=None
     if a=='edit':
      previous=c.execute('SELECT * FROM allocations WHERE id=?',(int(f['id']),)).fetchone()
      if not previous or previous['school'] not in ids: abort(403)
      editable(c,u,previous['school']); c.execute('DELETE FROM allocations WHERE id=?',(previous['id'],))
     s=int(f['school']); editable(c,u,s); p=f['person'].strip().upper(); name=f['name'].strip(); cat=f['category']; comp=f['component']; regime=f['regime']; h=0 if cat=='Apoio' else int(f['hours']); allowed={'Professor':SUB+EARLY+[PROF_APOIO],'Equipe gestora':MG,'Apoio':SUP}
     if not p or not name or comp not in allowed.get(cat,[]) or regime not in ['EFETIVO','TEMPORÁRIO'] or (cat!='Apoio' and not 1<=h<=200) or (comp in SUB and h not in H) or (comp in EARLY and h not in [100,200]) or (comp==PROF_APOIO and h!=100): raise ValueError('Dados ou carga horária inválidos.')
     if root(c,s)['kind']=='Educação Infantil' and cat=='Professor' and (comp not in ('EDUCAÇÃO INFANTIL 100H',PROF_APOIO) or h not in (100,200)): raise ValueError('Educação Infantil: somente lotação integral de 100h ou 200h.')
     old=c.execute('SELECT name FROM people WHERE id=?',(p,)).fetchone()
     if old and old['name'].casefold()!=name.casefold(): raise ValueError('Não foi possível validar a matrícula. Consulte a SEMED.')
     if c.execute('SELECT COALESCE(SUM(hours),0) FROM allocations WHERE person=?',(p,)).fetchone()[0]+h>200: raise ValueError('Limite individual de 200h ultrapassado na rede.')
     turma=f.get('turma','').strip() if comp==PROF_APOIO else ''
     if comp==PROF_APOIO and (not turma or c.execute('SELECT 1 FROM allocations WHERE person=? AND school=? AND component=? AND turma=? COLLATE NOCASE',(p,s,comp,turma)).fetchone()): raise ValueError('Informe uma turma distinta para cada lotação de apoio.')
     r=root(c,s); used=category_used(c,r['id'],cat)
     if cat!='Apoio' and used+h>r[CATS[cat]]: raise ValueError('Saldo insuficiente na categoria selecionada.')
     c.execute('INSERT OR IGNORE INTO people VALUES (?,?)',(p,name)); c.execute('INSERT INTO allocations(person,school,category,regime,component,hours,turma) VALUES (?,?,?,?,?,?,?)',(p,s,cat,regime,comp,h,turma))
    elif a=='delete':
     row=c.execute('SELECT * FROM allocations WHERE id=?',(int(f['id']),)).fetchone();
     if not row or row['school'] not in ids: abort(403)
     editable(c,u,row['school']); c.execute('DELETE FROM allocations WHERE id=?',(row['id'],))
    elif a=='status':
     s=int(f['school']); r=root(c,s); target=f['status']; current=r['status'];
     if s not in ids or s!=r['id'] or not ((current=='Em preenchimento' and target=='Em análise') or (admin and current=='Em análise' and target in ['Aprovada','Em preenchimento']) or (admin and current=='Aprovada' and target=='Em preenchimento')): abort(403)
     c.execute('UPDATE schools SET status=? WHERE id=?',(target,s))
    elif a=='budget':
     s=int(f['school']); editable(c,u,s); r=root(c,s)
     if s!=r['id']: abort(403)
     values={cat:int(f[col]) for cat,col in CATS.items()}
     if any(v<category_used(c,s,cat) or v<0 for cat,v in values.items()): raise ValueError('A carga horária de cada categoria não pode ser inferior à já distribuída.')
     c.execute('UPDATE schools SET budget_teacher=?,budget_management=?,budget=? WHERE id=?',(*values.values(),sum(values.values()),s))
    elif admin and a=='school':
     s=int(f['school']); name=f['name'].strip(); editable(c,u,s)
     if not name or root(c,s)['id']!=s: raise ValueError('Nome ou unidade inválidos.')
     c.execute('UPDATE schools SET name=? WHERE id=?',(name,s))
    elif a=='annex':
     s=int(f['school']); name=f['name'].strip();
     if s not in ids: abort(403)
     if not name or root(c,s)['id']!=s or root(c,s)['kind']!='Campo': raise ValueError('Somente referências do campo podem cadastrar anexas.')
     if c.execute('SELECT 1 FROM schools WHERE parent=? AND name=? COLLATE NOCASE',(s,name)).fetchone(): raise ValueError('Anexa já cadastrada.')
     editable(c,u,s)
     c.execute('INSERT INTO schools(name,parent) VALUES (?,?)',(name,s))
    elif admin and a=='account':
     s=int(f['school']); email=f['email'].strip().lower(); pw=f['password'];
     if '@' not in email or len(pw)<12 or root(c,s)['id']!=s: raise ValueError('E-mail, escola ou senha inválidos (mínimo 12 caracteres).')
     c.execute('INSERT INTO users VALUES (?,?,?)',(email,generate_password_hash(pw),s))
    else: abort(403)
    audit(c,u,a+' | '+str({k:v for k,v in f.items() if k not in ('csrf','password')})+(' | anterior: '+str(dict(previous)) if a=='edit' else '')); c.commit(); return redirect('/')
   except (ValueError,sqlite3.IntegrityError) as e: c.rollback(); err=str(e)
  schools=[r for r in c.execute('SELECT * FROM schools ORDER BY id') if r['id'] in ids]; roots=[r for r in schools if r['parent'] is None]; rows=[r for r in c.execute('SELECT a.*,p.name,s.name AS unit FROM allocations a JOIN people p ON p.id=a.person JOIN schools s ON s.id=a.school ORDER BY p.name') if r['school'] in ids]; totals={r['id']:sum(a['hours'] for a in rows if a['school']==r['id'] or any(s['id']==a['school'] and s['parent']==r['id'] for s in schools)) for r in roots}
  category_totals={r['id']:{cat:category_used(c,r['id'],cat) for cat in CATS} for r in roots}
  history=list(c.execute('SELECT * FROM audit ORDER BY id DESC LIMIT 100')) if admin else list(c.execute('SELECT * FROM audit WHERE email=? ORDER BY id DESC LIMIT 100',(u['email'],)))
 return page(TEMPLATE,cats=CATS,category_totals=category_totals,admin=admin,schools=schools,roots=roots,rows=rows,totals=totals,budget=sum(r['budget'] for r in roots),used=sum(r['hours'] for r in rows),err=err,history=history,groups={'Professor':SUB+EARLY+[PROF_APOIO],'Equipe gestora':MG,'Apoio':SUP})
TEMPLATE='''<h1>{{'Painel geral da rede' if admin else 'Minha lotação'}}</h1><p>{{session.email}}</p><p><a href="/reports">Central de relatórios</a> · <a href="/attendance">Frequência mensal</a></p><p class="error">{{err}}</p><div class="metrics"><section>Unidades principais<div class="num">{{roots|length}}</div></section><section>Pessoal de apoio<div class="num">{{rows|selectattr("category","equalto","Apoio")|map(attribute="person")|unique|list|length}}</div></section><section>CH autorizada<div class="num">{{budget}}h</div></section><section>CH distribuída<div class="num">{{used}}h</div></section><section>Saldo disponível<div class="num">{{budget-used}}h</div></section></div>
<section><h2>Controle de carga horária por referência e anexas</h2><p>Informe a carga horária inicial do conjunto. O saldo diminui automaticamente com cada distribuição e retorna quando uma distribuição é excluída.</p>{% for s in roots %}<h3>{{s.name}}</h3><p>Total: {{s.budget}}h · Distribuída: {{totals[s.id]}}h · <strong>Saldo: {{s.budget-totals[s.id]}}h</strong></p><progress style="width:100%" max="{{s.budget or 1}}" value="{{totals[s.id]}}"></progress><form method="post"><input type="hidden" name="csrf" value="{{session.csrf}}"><input type="hidden" name="action" value="budget"><input type="hidden" name="school" value="{{s.id}}">{% for cat,col in cats.items() %}<label>{{cat}} · CH inicial<input type="number" name="{{col}}" min="{{category_totals[s.id][cat]}}" value="{{s[col]}}" required><span>Distribuída: {{category_totals[s.id][cat]}}h · Saldo: {{s[col]-category_totals[s.id][cat]}}h</span></label>{% endfor %}<button>Salvar cargas por categoria</button></form>{% endfor %}</section><section><h2>Unidades e aprovação</h2><div class="scroll"><table><tr><th>Referência</th><th>Saldo</th><th>Situação</th><th>Ação</th></tr>{% for s in roots %}<tr><td>{{s.name}}</td><td>{{s.budget-totals[s.id]}}h</td><td>{{s.status}}</td><td><form method="post"><input type="hidden" name="csrf" value="{{session.csrf}}"><input type="hidden" name="action" value="status"><input type="hidden" name="school" value="{{s.id}}">{% if s.status=='Em preenchimento' %}<button name="status" value="Em análise">Enviar</button>{% elif admin %}{% if s.status=='Em análise' %}<button name="status" value="Aprovada">Aprovar</button>{% endif %}<button name="status" value="Em preenchimento">Reabrir</button>{% endif %}</form></td></tr>{% endfor %}</table></div></section>
<section><h2>Cadastrar lotação de profissionais</h2><p>Use a mesma matrícula funcional em todas as unidades e componentes do profissional.</p><form method="post" id="allocationForm"><input type="hidden" name="csrf" value="{{session.csrf}}"><input type="hidden" name="action" value="add"><input type="hidden" name="id" value=""><label>Unidade<select name="school" onchange="update()">{% for s in schools %}<option value="{{s.id}}" data-kind="{{s.kind}}">{{s.name}} · {{s.kind}}</option>{% endfor %}</select></label><label>Matrícula única<input name="person" required></label><label>Nome completo<input name="name" required></label><label>Categoria<select name="category" id="cat" onchange="update()">{% for g in groups %}<option>{{g}}</option>{% endfor %}</select></label><label>Regime<select name="regime" id="regime"></select></label><label>Componente / função<select name="component" id="comp" onchange="hours()"></select></label><label id="turmaLabel">Turma do Professor de Apoio<input name="turma" maxlength="100"></label><label id="hoursLabel">CH<select name="hours" id="hours"></select></label><button id="saveAllocation">Adicionar lotação</button><button type="button" onclick="location.reload()">Cancelar edição</button></form></section>
<section><h2>Registros de lotação</h2><input id="search" placeholder="Filtrar nome, escola, regime ou componente" style="width:100%" oninput="filterRows()"><p><a href="/export">Exportar CSV para Excel</a> · <a href="#" onclick="window.print();return false">Imprimir / salvar PDF</a></p><div class="scroll"><table id="records"><tr><th>Matrícula</th><th>Nome</th><th>Unidade</th><th>Categoria</th><th>Regime</th><th>Componente</th><th>CH</th><th>Ação</th></tr>{% for a in rows %}<tr><td>{{a.person}}</td><td>{{a.name}}</td><td>{{a.unit}}</td><td>{{a.category}}</td><td>{{a.regime}}</td><td>{{a.component}} {{a.turma}}</td><td>{{a.hours ~ "h" if a.category != "Apoio" else "—"}}</td><td><button type="button" data-record='{{dict(a)|tojson}}' onclick="editAllocation(JSON.parse(this.dataset.record))">Editar / substituir</button><form method="post" onsubmit="return confirm('Excluir esta distribuição?')"><input type="hidden" name="csrf" value="{{session.csrf}}"><input type="hidden" name="action" value="delete"><input type="hidden" name="id" value="{{a.id}}"><button>Excluir</button></form></td></tr>{% endfor %}</table></div></section>
<section><h2>{{"Administração SEMED" if admin else "Cadastro de unidades anexas"}}</h2>{% if admin %}<h3>Configurar referência</h3><form method="post"><input type="hidden" name="csrf" value="{{session.csrf}}"><input type="hidden" name="action" value="school"><select name="school">{% for s in roots %}<option value="{{s.id}}" data-kind="{{s.kind}}">{{s.name}} · {{s.kind}}</option>{% endfor %}</select><input name="name" placeholder="Nome oficial" required><button>Atualizar</button></form>{% endif %}{% if roots|selectattr("kind","equalto","Campo")|list %}<h3>Cadastrar anexa</h3><form method="post"><input type="hidden" name="csrf" value="{{session.csrf}}"><input type="hidden" name="action" value="annex"><select name="school">{% for s in roots if s.kind=="Campo" %}<option value="{{s.id}}" data-kind="{{s.kind}}">{{s.name}} · {{s.kind}}</option>{% endfor %}</select><input name="name" placeholder="Nome da anexa" required><button>Cadastrar</button></form>{% endif %}{% if admin %}<h3>Criar acesso do gestor</h3><form method="post"><input type="hidden" name="csrf" value="{{session.csrf}}"><input type="hidden" name="action" value="account"><select name="school">{% for s in roots %}<option value="{{s.id}}" data-kind="{{s.kind}}">{{s.name}} · {{s.kind}}</option>{% endfor %}</select><input type="email" name="email" placeholder="E-mail" required><input type="password" name="password" minlength="12" placeholder="Senha inicial" required><button>Criar acesso</button></form>{% endif %}</section>
<section><h2>Histórico de alterações</h2><div class="scroll"><table><tr><th>Data UTC</th><th>Responsável</th><th>Alteração</th></tr>{% for h in history %}<tr><td>{{h.at}}</td><td>{{h.email}}</td><td>{{h.action}}</td></tr>{% endfor %}</table></div></section>{% if admin %}<p>Atualização automática do painel a cada 15 segundos quando não houver edição em andamento.</p>{% endif %}<script>function editAllocation(a){const f=document.getElementById('allocationForm');f.elements.action.value='edit';f.elements.id.value=a.id;for(const k of ['school','person','name','category'])f.elements[k].value=a[k];update();f.elements.regime.value=a.regime;f.elements.component.value=a.component;hours();f.elements.hours.value=a.hours;f.elements.turma.value=a.turma;document.getElementById('saveAllocation').textContent='Salvar alteração';f.scrollIntoView({behavior:'smooth'});} {% if admin %}let dirty=false;document.addEventListener('input',()=>dirty=true);setInterval(()=>{if(!dirty&&document.getElementById('allocationForm').elements.action.value==='add'&&!['INPUT','SELECT','BUTTON'].includes(document.activeElement.tagName))location.reload()},15000);{% endif %} const groups={{groups|tojson}};function fill(id,values){const e=document.getElementById(id);e.replaceChildren(...values.map(v=>new Option(v,v)))}function update(){let c=document.getElementById('cat').value;let unit=document.getElementById('allocationForm').elements.school.selectedOptions[0];fill('comp',c==='Professor'&&unit?.dataset.kind==='Educação Infantil'?['EDUCAÇÃO INFANTIL 100H','Professor de Apoio']:groups[c]);fill('regime',['EFETIVO','TEMPORÁRIO']);hours()}function hours(){let v=document.getElementById('comp').value,c=document.getElementById('cat').value;document.getElementById('turmaLabel').style.display=v==='Professor de Apoio'?'grid':'none';document.querySelector('[name=turma]').required=v==='Professor de Apoio';document.getElementById('hoursLabel').hidden=c==='Apoio';document.getElementById('hoursLabel').style.display=c==='Apoio'?'none':'grid';fill('hours',c==='Apoio'?[0]:c==='Professor'?(v==='Professor de Apoio'?[100]:v.endsWith('100H')?[100,200]:[5,10,15,20,25,30,35,40,50,55,60,65,70,75,80,85,90,95,100,105,110,115,120,125,130]):Array.from({length:200},(_,i)=>i+1))}function filterRows(){let q=document.getElementById('search').value.toLowerCase();document.querySelectorAll('#records tr').forEach((r,i)=>{if(i)r.hidden=!r.textContent.toLowerCase().includes(q)})}update()</script>'''
@app.get('/export')
def export():
 import csv,io
 with db() as c:
  u=user(c); ids=scope(c,u); out=io.StringIO(); w=csv.writer(out,delimiter=';'); w.writerow(['Matrícula','Nome','Unidade','Categoria','Regime','Componente','CH'])
  for r in c.execute('SELECT a.*,p.name,s.name AS unit FROM allocations a JOIN people p ON p.id=a.person JOIN schools s ON s.id=a.school'):
   if r['school'] in ids: w.writerow([("'"+str(v) if str(v).startswith(('=','+','-','@','\t','\r')) else v) for v in [r['person'],r['name'],r['unit'],r['category'],r['regime'],r['component'],r['hours'] if r['category']!='Apoio' else '']])
 return Response('\ufeff'+out.getvalue(),mimetype='text/csv',headers={'Content-Disposition':'attachment; filename=lotacao-2027.csv'})

# Relatórios e frequência: todas as consultas são limitadas ao escopo autenticado.
import calendar, datetime, csv, io
from collections import defaultdict
from urllib.parse import urlencode

def csv_download(headers, rows, filename):
 out=io.StringIO(); w=csv.writer(out,delimiter=';'); w.writerow(headers)
 for row in rows: w.writerow(["'"+str(v) if str(v).startswith(('=','+','-','@','\t','\r')) else v for v in row])
 return Response('\ufeff'+out.getvalue(),mimetype='text/csv',headers={'Content-Disposition':f'attachment; filename={filename}'})

def report_scope(c,u):
 ids=scope(c,u); schools=[r for r in c.execute('SELECT * FROM schools ORDER BY name') if r['id'] in ids]; chosen=request.args.get('school','')
 if chosen:
  try: selected=int(chosen)
  except ValueError: abort(400)
  if selected not in ids: abort(403)
  ids=[selected]+[r['id'] for r in schools if r['parent']==selected]
 return ids,schools

REPORT_TABLE='''<div class="scroll"><table><thead><tr>{% for h in headers %}<th>{{h}}</th>{% endfor %}</tr></thead><tbody>{% for r in rows %}<tr>{% for v in r %}<td>{{v}}</td>{% endfor %}</tr>{% endfor %}</tbody></table></div>'''
PRINT_STYLE='''<style>@media print{header,.no-print,button,form{display:none!important}main{padding:0;max-width:none}section{border:0}td,th{padding:4px;font-size:10px}tr{break-inside:avoid}}</style>'''
@app.get('/reports')
def reports():
 with db() as c:
  u=user(c); ids,schools=report_scope(c,u); args=request.args; cat=args.get('category',''); regime=args.get('regime',''); component=args.get('component',''); kind=args.get('kind',''); mode=args.get('mode','summary'); q=args.get('q','').casefold();
  records=[r for r in c.execute('SELECT a.*,p.name,s.name unit,s.kind FROM allocations a JOIN people p ON p.id=a.person JOIN schools s ON s.id=a.school ORDER BY s.name,p.name') if r['school'] in ids and (not cat or r['category']==cat) and (not regime or r['regime']==regime) and (not component or r['component']==component) and (not kind or r['kind']==kind) and (not q or q in (r['name']+' '+r['person']).casefold())]
  if mode=='detail':
   headers=['Unidade','Matrícula','Nome','Categoria','Regime','Função / componente','Turma','CH']; rows=[[r['unit'],r['person'],r['name'],r['category'],r['regime'],r['component'],r['turma'],r['hours'] if r['category']!='Apoio' else '—'] for r in records]
  else:
   headers=['Unidade','Categoria','Regime','Profissionais distintos','Lotações','CH']; grouped=defaultdict(list)
   for r in records: grouped[(r['unit'],r['category'],r['regime'])].append(r)
   rows=[[*k,len({r['person'] for r in v}),len(v),sum(r['hours'] for r in v) if k[1]!='Apoio' else '—'] for k,v in sorted(grouped.items())]
  if args.get('download')=='csv': return csv_download(headers,rows,'relatorio-lotacao.csv')
  return page(PRINT_STYLE+'''<h1>Central de relatórios</h1><p class="no-print"><a href="/">Voltar</a> · <a href="/attendance">Frequência</a></p><section><form method="get"><label>Unidade<select name="school"><option value="">Todas permitidas</option>{% for s in schools %}<option value="{{s.id}}" {% if args.school==s.id|string %}selected{% endif %}>{{s.name}}</option>{% endfor %}</select></label>{% for key,label,options in filters %}<label>{{label}}<select name="{{key}}"><option value="">Todos</option>{% for v in options %}<option {% if args.get(key)==v %}selected{% endif %}>{{v}}</option>{% endfor %}</select></label>{% endfor %}<label>Nome / matrícula<input name="q" value="{{args.get('q','')}}"></label><label>Formato<select name="mode"><option value="summary">Sintético</option><option value="detail" {% if mode=='detail' %}selected{% endif %}>Analítico</option></select></label><button>Gerar</button></form><p class="no-print"><a href="?{{download}}">Exportar CSV</a> · <a href="#" onclick="print();return false">Imprimir / PDF</a></p><p>Profissionais distintos no recorte: {{count}} · CH: {{hours}}h. Subtotais de pessoas podem se sobrepor.</p>'''+REPORT_TABLE+'</section>',headers=headers,rows=rows,schools=schools,args=args,mode=mode,filters=[('kind','Localização',list(SCHOOL_GROUPS)),('category','Categoria',['Professor','Equipe gestora','Apoio']),('regime','Regime',['EFETIVO','TEMPORÁRIO']),('component','Função / componente',SUB+EARLY+[PROF_APOIO]+MG+SUP)],download=urlencode(dict(args,download='csv')),count=len({r['person'] for r in records}),hours=sum(r['hours'] for r in records))

STATUS=['Presença','Falta','Falta justificada','Atestado','Licença','Férias','Folga','Feriado','Recesso','Não se aplica']
@app.route('/attendance',methods=['GET','POST'])
def attendance():
 with db() as c:
  u=user(c); ids,schools=report_scope(c,u); month=request.args.get('month',datetime.date.today().strftime('%Y-%m'))
  try: start=datetime.date.fromisoformat(month+'-01'); days=calendar.monthrange(start.year,start.month)[1]
  except ValueError: abort(400)
  school=request.args.get('school',''); cat=request.args.get('category',''); err=''
  if request.method=='POST':
   f=request.form; c.execute('BEGIN IMMEDIATE')
   try:
    sid=int(f['unit']); person=f['person']; category=f['category']; day=datetime.date.fromisoformat(f['day']); status=f['status']; extra=int(f.get('extra','0') or 0); note=f.get('note','').strip()
    if sid not in ids: abort(403)
    if day.strftime('%Y-%m')!=month or status not in STATUS or not 0<=extra<=1440 or (extra and (category!='Apoio' or status!='Presença')) or len(note)>500: raise ValueError('Dados de frequência inválidos.')
    existing=c.execute('SELECT * FROM attendance WHERE school=? AND person=? AND category=? AND day=?',(sid,person,category,str(day))).fetchone()
    allocations=list(c.execute('SELECT a.*,p.name FROM allocations a JOIN people p ON p.id=a.person WHERE a.school=? AND a.person=? AND a.category=?',(sid,person,category)))
    if not allocations and not existing: raise ValueError('Profissional sem lotação nesta unidade.')
    name=existing['name'] if existing else allocations[0]['name']; regime=existing['regime'] if existing else '/'.join(sorted({a['regime'] for a in allocations})); functions=existing['functions'] if existing else '; '.join(sorted({a['component'] for a in allocations}))
    c.execute('INSERT INTO attendance(school,person,category,day,name,regime,functions,status,extra,note,updated_by) VALUES (?,?,?,?,?,?,?,?,?,?,?) ON CONFLICT(school,person,category,day) DO UPDATE SET status=excluded.status,extra=excluded.extra,note=excluded.note,updated_by=excluded.updated_by,updated_at=CURRENT_TIMESTAMP',(sid,person,category,str(day),name,regime,functions,status,extra,note,u['email']))
    audit(c,u,f'Frequência unidade {sid}, matrícula {person}, {day}: {existing["status"] if existing else "sem registro"} → {status}; extra {extra} min'); c.commit()
   except (ValueError,KeyError) as e: c.rollback(); err=str(e)
  roster={}
  for a in c.execute('SELECT a.*,p.name,s.name unit FROM allocations a JOIN people p ON p.id=a.person JOIN schools s ON s.id=a.school ORDER BY p.name'):
   if a['school'] in ids and (not cat or a['category']==cat): roster[(a['school'],a['person'],a['category'])]=dict(a)
  marks={}
  for a in c.execute('SELECT a.*,s.name unit FROM attendance a JOIN schools s ON s.id=a.school WHERE substr(day,1,7)=?',(month,)):
   if a['school'] in ids and (not cat or a['category']==cat):
    key=(a['school'],a['person'],a['category']); roster.setdefault(key,dict(a)); marks[(key,int(a['day'][-2:]))]=dict(a)
  headers=['Unidade','Matrícula','Nome','Categoria','Regime']+[str(i) for i in range(1,days+1)]+['Faltas','Justificadas','Extras (min)','Sem registro']; rows=[]
  for k,a in sorted(roster.items(),key=lambda x:(x[1]['unit'],x[1]['name'])):
   vals=[marks.get((k,i),{}) for i in range(1,days+1)]; rows.append([a['unit'],a['person'],a['name'],a['category'],a['regime'],*[v.get('status','—') for v in vals],sum(v.get('status')=='Falta' for v in vals),sum(v.get('status')=='Falta justificada' for v in vals),sum(v.get('extra',0) for v in vals),sum(not v for v in vals)])
  if request.args.get('download')=='csv': return csv_download(headers,rows,'frequencia-'+month+'.csv')
  return page(PRINT_STYLE+'''<style>@page{size:A4 landscape} .scroll{overflow:auto}@media print{.scroll{overflow:visible}td,th{font-size:7px;padding:2px}}</style><h1>Folha de frequência mensal</h1><p>Competência: {{month}}</p><p class="no-print"><a href="/">Voltar</a> · <a href="/reports">Relatórios</a></p><p class="error">{{err}}</p><section class="no-print"><form method="get"><label>Mês<input type="month" name="month" value="{{month}}" required></label><label>Unidade<select name="school"><option value="">Todas permitidas</option>{% for s in schools %}<option value="{{s.id}}" {% if school==s.id|string %}selected{% endif %}>{{s.name}}</option>{% endfor %}</select></label><label>Categoria<select name="category"><option value="">Todas</option>{% for v in ['Professor','Equipe gestora','Apoio'] %}<option {% if cat==v %}selected{% endif %}>{{v}}</option>{% endfor %}</select></label><button>Consultar</button></form><h2>Registrar ou corrigir dia</h2><form method="post" id="freq"><input type="hidden" name="csrf" value="{{session.csrf}}"><label>Profissional / unidade<select id="who" required onchange="pick()"><option value="">Selecione</option>{% for k,a in roster.items() %}<option data-unit="{{k[0]}}" data-person="{{k[1]}}" data-cat="{{k[2]}}">{{a.name}} · {{a.unit}} · {{a.category}}</option>{% endfor %}</select></label><input type="hidden" name="unit"><input type="hidden" name="person"><input type="hidden" name="category"><label>Dia<input type="date" name="day" min="{{month}}-01" max="{{month}}-{{days}}" required></label><label>Ocorrência<select name="status">{% for s in statuses %}<option>{{s}}</option>{% endfor %}</select></label><label id="extraLabel" hidden>Horas extras (minutos)<input type="number" name="extra" min="0" max="1440" value="0"></label><label>Observação administrativa<input name="note" maxlength="500"></label><button>Salvar dia</button></form><script>function pick(){let f=document.getElementById('freq'),o=document.getElementById('who').selectedOptions[0];for(let k of ['unit','person','category'])f.elements[k].value=o.dataset[k==='category'?'cat':k]||'';let support=o.dataset.cat==='Apoio';document.getElementById('extraLabel').style.display=support?'grid':'none';if(!support)f.elements.extra.value=0}pick()</script><p><a href="?{{download}}">Exportar CSV</a> · <a href="#" onclick="print();return false">Imprimir / PDF</a></p></section><section>'''+REPORT_TABLE+'''<p>— = não registrado; não equivale a presença ou falta. Extras em minutos, sem cálculo de pagamento.</p><p>Responsável pela unidade: ______________________ &nbsp; Data: ____/____/______</p></section><section><h2>Ocorrências registradas</h2><table><tr><th>Dia</th><th>Nome</th><th>Unidade</th><th>Ocorrência</th><th>Extras (min)</th><th>Observação</th></tr>{% for a in marks.values() %}<tr><td>{{a.day}}</td><td>{{a.name}}</td><td>{{a.unit}}</td><td>{{a.status}}</td><td>{{a.extra}}</td><td>{{a.note}}</td></tr>{% endfor %}</table></section>''',month=month,days=days,school=school,cat=cat,schools=schools,roster=roster,statuses=STATUS,headers=headers,rows=rows,marks=marks,err=err,download=urlencode(dict(request.args,month=month,download='csv')))
