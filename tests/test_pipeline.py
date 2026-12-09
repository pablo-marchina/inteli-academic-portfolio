import unittest,tempfile,hashlib,json,sys
from pathlib import Path
from acervo import Archive,dump,key,digest
from atualizar import excluded,scope_from,consolidate,Incremental,baseline
from coletar_fechadas import ICON,eligible
from promover import promote
from gitlab import parse_link,Pending
from unittest.mock import Mock

def row(name):return {'nome':name,'perfil':'Aluno','inicio':'01/01/2026','status_individual':'nao_confirmado','icone_status':[ICON]}
class Test(unittest.TestCase):
 def setUp(self):
  self.tmp=tempfile.TemporaryDirectory();base=Path(self.tmp.name);self.raw=base/'raw';self.root=base/'repo';(self.root/'revisao').mkdir(parents=True);self.a=Archive(self.raw)
  self.short='2027-1A-T24';self.group=self.short+' - GRAD IN05 - 2027-1A';self.b={'atividades':[]};self.records={};self.add('Projeto individual novo','01',b'codigo de exemplo')
  self.add('ART. 1 Trabalho coletivo','02',b'excluido');self.add('Lista Beecrowd 1','03',b'excluido');self.save()
 def tearDown(self):self.tmp.cleanup()
 def add(self,title,unit,body):
  f=self.a.activity('2027-1A','IN05',self.group,title+' [unidade '+unit+']','https://adalove.inteli.edu.br/academic-life');name='respostas/'+hashlib.sha256(body).hexdigest()[:20]+'.txt';(f/'respostas').mkdir(exist_ok=True);(f/name).write_bytes(body+b'\n');self.a.update(f,lambda m:m.update(textos=[name]));self.records[key(unit+'|'+title)]={'titulo':title,'unidade':unit,'estado':'parcial','links':0};return f/name
 def save(self,closed=True):
  dump(self.raw/'inventario-fechadas-v11.json',{'completo':closed,'filtro_confirmado':True,'turmas':[row(self.short)]});dump(self.raw/'relatorio-autonomo.json',{'coleta_fechadas_v11':{'completo':True,'turmas':{self.short:{'turma_selecionada':self.group,'estado':'lista_percorrida'}}},'turmas':{self.group:{'lista_concluida':True,'atividades':self.records}}})
 def test_future_module(self):
  scope=scope_from(self.raw,self.b);self.assertEqual(len(scope['atividades']),1);self.assertIn(self.group,scope['modulos'])
 def test_incremental(self):
  r=consolidate(self.root,self.raw,self.b);self.assertEqual(r['resumo']['arquivos_copiados'],1);f=self.root/r['atividades'][0]['arquivos'][0]['caminho'];old=digest(f);self.add('Novo exercício','04',b'outro conteudo');self.save();r2=consolidate(self.root,self.raw,self.b);self.assertEqual(r2['resumo']['arquivos_copiados'],2);self.assertEqual(digest(f),old);self.assertEqual(consolidate(self.root,self.raw,self.b)['resumo']['arquivos_copiados'],2)
 def test_block_incomplete(self):
  self.save(False);self.assertRaises(ValueError,consolidate,self.root,self.raw,self.b)
 def test_block_open(self):
  p=self.raw/'inventario-fechadas-v11.json';data=json.loads(p.read_text());data['turmas'][0]['status_individual']='aberta_ou_reaberta';dump(p,data);self.assertRaises(ValueError,scope_from,self.raw,self.b)
 def test_scope_policy(self):
  c=Incremental(None,self.a,self.raw/'relatorio-autonomo.json',baseline_data={'atividades':[{'turma':self.group,'atividade':'Antiga','unidade':'01'}]});self.assertEqual(c.activity_policy(self.group,{'title':'Antiga','unit':'01'},{}),'historico_preservado');self.assertNotEqual(c.activity_policy(self.group,{'title':'ART 1','unit':'01'},{}),'collect');self.assertEqual(c.activity_policy(self.group,{'title':'Nova','unit':'01'},{}),'collect');self.assertFalse(c.class_policy({'nome':'Aprimoramento de Pensamento Computacional'}))
 def test_no_overwrite(self):
  r=consolidate(self.root,self.raw,self.b);f=self.root/r['atividades'][0]['arquivos'][0]['caminho'];f.write_bytes(b'changed');self.assertRaises(ValueError,consolidate,self.root,self.raw,self.b);self.assertEqual(f.read_bytes(),b'changed')
 def test_promote(self):
  r=consolidate(self.root,self.raw,self.b);rel=r['atividades'][0]['arquivos'][0]['caminho'];self.assertRaises(ValueError,promote,self.root,rel,False);dest=promote(self.root,rel,True);self.assertEqual(digest(self.root/dest),r['atividades'][0]['arquivos'][0]['sha256'])
 def test_gitlab(self):
  self.assertEqual(parse_link('https://git.inteli.edu.br/a/b')[0],'a/b');self.assertRaises(Pending,parse_link,'https://example.org/a/b')
if __name__=='__main__':unittest.main()
