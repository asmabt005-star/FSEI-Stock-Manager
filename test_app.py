import re,sqlite3
import pytest
from fastapi.testclient import TestClient
import db
from main import app
@pytest.fixture
def setup(tmp_path,monkeypatch):
    monkeypatch.setattr(db,'DB',tmp_path/'test.sqlite3'); db.init()
    db.add_user('admin','Admin-Test-2026','admin'); db.add_user('mag','Magasin-Test-2026','magasinier'); db.add_user('lect','Lecture-Test-2026','consultation')
    db.add_magasin(2,'M1','Central','Bloc A'); db.add_magasin(2,'M2','Informatique','Bloc B')
    db.add_article(2,'A1','Papier','Bureau','ramette','consommable'); db.add_article(2,'A2','PC','Informatique','unité','durable')
    return 2

def entry(key='e1',qte=10,article_id=1,magasin_id=1,**kw): return dict(cle=key,qte=qte,article_id=article_id,magasin_id=magasin_id,justificatif='FAC-1',etat='bon',**kw)
def sortie(key='s1',qte=5,**kw): return dict(cle=key,qte=qte,article_id=1,magasin_id=1,beneficiaire='Agent test',structure='Informatique',justificatif='AUT-1',**kw)
def q(m=1,a=1): return db.query('SELECT qte FROM stocks WHERE magasin_id=? AND article_id=?',(m,a))[0]['qte']
def test_entry_and_double_submission(setup):
    id1=db.op(setup,'entree',entry()); assert db.op(setup,'entree',entry())==id1; assert q()==10
    assert len(db.query('SELECT * FROM operations'))==1

def test_negative_and_alert(setup):
    db.op(setup,'entree',entry()); db.set_seuil(setup,1,1,5)
    db.op(setup,'sortie',sortie()); assert q()==5; assert len(db.alerts()[0])==1
    with pytest.raises(db.RuleError): db.op(setup,'sortie',sortie('s2',6))
    assert q()==5; db.op(setup,'sortie',sortie('s3',5)); assert q()==0
    db.op(setup,'entree',entry('e2',10)); assert not db.alerts()[0]

def test_magasin_separate(setup):
    db.op(setup,'entree',entry()); db.op(setup,'entree',entry('e2',3,magasin_id=2)); assert q()==10 and q(2)==3

def test_durable_affectation_return(setup):
    db.op(setup,'entree',entry(qte=1,article_id=2,inventaire='INV-1',serie='SER-1'))
    assert q(a=2)==1
    d=dict(cle='d1',equipement_id=1,beneficiaire='Agent',structure='Info',echeance='2020-01-01')
    db.op(setup,'decharge',d); assert q(a=2)==0; assert len(db.alerts()[1])==1
    with pytest.raises(db.RuleError): db.op(setup,'decharge',dict(d,cle='d2'))
    with pytest.raises(db.RuleError): db.op(setup,'sortie',dict(sortie(),article_id=2))
    db.op(setup,'reintegration',dict(cle='r1',affectation_id=1,magasin_id=2,etat='endommage'))
    assert q(2,2)==0; assert db.query('SELECT statut FROM equipements')[0]['statut']=='maintenance'; assert len(db.alerts()[2])==1
    with pytest.raises(db.RuleError): db.op(setup,'reintegration',dict(cle='r2',affectation_id=1,magasin_id=2,etat='bon'))

def test_good_return_and_inventory_unique(setup):
    db.op(setup,'entree',entry(qte=1,article_id=2,inventaire='INV-1'))
    with pytest.raises(sqlite3.IntegrityError): db.op(setup,'entree',entry('e2',1,2,inventaire='INV-1'))
    db.op(setup,'decharge',dict(cle='d1',equipement_id=1,beneficiaire='Agent',structure='Info'))
    db.op(setup,'reintegration',dict(cle='r1',affectation_id=1,magasin_id=2,etat='bon')); assert q(2,2)==1; assert q(1,2)==0

def test_role_and_immutability(setup):
    with pytest.raises(db.RuleError): db.op(1,'entree',entry())
    with pytest.raises(db.RuleError): db.op(3,'entree',entry())
    db.op(setup,'entree',entry())
    with pytest.raises(sqlite3.IntegrityError):
        with db.transaction() as c: c.execute('DELETE FROM operations')
    assert q()==10

def test_simultaneous_exit(setup):
    from concurrent.futures import ThreadPoolExecutor
    db.op(setup,'entree',entry(qte=10))
    def run(k):
        try: db.op(setup,'sortie',sortie(k,8)); return True
        except db.RuleError: return False
    with ThreadPoolExecutor(max_workers=2) as ex: results=list(ex.map(run,['s1','s2']))
    assert sorted(results)==[False,True]; assert q()==2

def csrf(html): return re.search(r'name="csrf" value="([^"]+)"',html)[1]
def login(c,username,password):
    t=csrf(c.get('/login').text); r=c.post('/login',data={'csrf':t,'username':username,'password':password}); assert r.status_code==200 and 'Tableau de bord' in r.text

def test_web_and_pdf(setup):
    with TestClient(app) as c:
        assert c.get('/dashboard',follow_redirects=False).status_code==303
        login(c,'mag','Magasin-Test-2026')
        for page in ['dashboard','magasins','articles','stocks','entree','sortie','decharge','reintegration','equipements','alertes','journal']:
            assert c.get('/'+page).status_code==200,page
        assert c.get('/comptes').status_code==403
        assert c.post('/entree',data=entry()).status_code==403
        t=csrf(c.get('/entree').text); r=c.post('/entree',data=dict(entry(),csrf=t)); assert 'Opération enregistrée' in r.text; assert q()==10
        pdf=c.get('/document/1.pdf'); assert pdf.status_code==200 and pdf.content[:4]==b'%PDF'
        c.post('/logout',data={'csrf':t}); assert c.get('/document/1.pdf').status_code==401
        login(c,'admin','Admin-Test-2026'); assert c.get('/comptes').status_code==200; assert c.get('/audit').status_code==200
        t=csrf(c.get('/entree').text); r=c.post('/entree',data=dict(entry('e2'),csrf=t)); assert 'Action non autorisée' in r.text; assert q()==10
