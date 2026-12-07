import subprocess,re,sys
def run(uid,sql):
    r=subprocess.run(['/home/claude/online/test/run.sh',uid,sql],capture_output=True,text=True);return (r.stdout+r.stderr).strip()
ok=bad=0
def check(name,cond,detail=''):
    global ok,bad
    if cond: ok+=1;print('PASS',name)
    else: bad+=1;print('FAIL',name,'|',detail)
def uuid_of(u):return run('-',f"select id from public.profiles where user_id='{u}'")
# 1 bootstrap
o=run('-',"select public.bootstrap_admin('ONS','Owner','Admin2026x')");check('bootstrap admin',"created" in o,o)
o=run('-',"select public.bootstrap_admin('second','X','Admin2026x')");check('second bootstrap refused','already exists' in o,o)
A=uuid_of('ons');check('admin id lower-cased',bool(re.match(r'^[0-9a-f-]{36}$',A)),A)
# 2 members
for u,r in [('factory1','staff'),('editor1','editor'),('view1','viewer')]:
    o=run(A,f"select public.create_member('{u}','{u} name','Plant2026','{r}')");check('create '+u,o=='' ,o)
o=run(A,"select public.create_member('factory1','x','Plant2026','staff')");check('duplicate id refused','already in use' in o,o)
o=run(A,"select public.create_member('weak1','x','short','staff')");check('weak password refused','at least 8' in o,o)
o=run(A,"select public.create_member('Bad Id!','x','Plant2026','staff')");check('bad id refused','User ID must be' in o,o)
S,E,V=uuid_of('factory1'),uuid_of('editor1'),uuid_of('view1')
o=run('-',"select encrypted_password=extensions.crypt('Plant2026',encrypted_password), email from auth.users where id='%s'"%S);check('stored password is a bcrypt hash that matches',o.startswith('t|factory1@'),o)
check('password not stored plain',run('-',"select count(*) from auth.users where encrypted_password like '%Plant2026%'")=='0')
o=run('-',"select provider_id=user_id::text, email from auth.identities where user_id='%s'"%S);check('identity row ok',o.startswith('t|factory1@'),o)
# staff rights
o=run(S,"insert into plants(id,name,type) values('p1','Plant A, Chandrapur','g');");check('staff can add plant','INSERT 0 1' in o or o=='',o)
o=run(S,"insert into contacts(id,plant_id,name,designation,dept,phone,t) values('c1','p1','Ravi Kumar','EE','AHP','9000000001',1);");check('staff can add contact',o=='' or 'ERROR' not in o,o)
o=run(S,"update contacts set phone='1' where id='c1'; select phone from contacts where id='c1'");check('staff cannot edit (value unchanged)',o.strip().endswith('9000000001'),o)
o=run(S,"delete from contacts where id='c1'; select count(*) from contacts");check('staff cannot delete',o.strip().endswith('1'),o)
o=run(S,"select count(*) from activity");check('staff cannot read history','0' == o.strip().splitlines()[-1],o)
o=run(S,"select count(*) from profiles");check('staff sees only own profile',o.strip().splitlines()[-1]=='1',o)
o=run(S,"select public.create_member('sneaky','x','Plant2026','admin')");check('staff cannot create member','Only an admin' in o,o)
o=run(S,"select public.reset_member_password('ons','Hacked2026')");check('staff cannot reset admin password','Only an admin' in o,o)
o=run(S,"update profiles set role='admin' where id='%s'"%S+"; select role from profiles where id='%s'"%S);check('staff cannot promote self',o.strip().endswith('staff'),o)
o=run(S,"select public.bulk_save('[{\"id\":\"p2\",\"name\":\"Plant B\",\"type\":\"p\"}]','[{\"id\":\"c2\",\"plant_id\":\"p2\",\"name\":\"Sunita\",\"phone\":\"9\"}]','[]','[]','Added 1 contact (bulk)')");check('staff bulk add new rows ok','ERROR' not in o,o)
o=run(S,"select public.bulk_save('[{\"id\":\"p2\",\"name\":\"HACK\",\"type\":\"p\"}]','[]','[]','[]','x')");check('staff bulk cannot modify existing','Only an admin or editor' in o,o)
o=run(S,"select public.bulk_save('[]','[]','[]','[\"c2\"]','x')");check('staff bulk cannot delete','Only an admin can delete' in o,o)
# editor rights
o=run(E,"update contacts set phone='9111111111', designation='SE' where id='c1'; select phone from contacts where id='c1'");check('editor can edit',o.strip().endswith('9111111111'),o)
o=run(E,"delete from contacts where id='c1'; select count(*) from contacts");check('editor cannot delete',o.strip().endswith('2'),o)
# viewer rights
o=run(V,"insert into contacts(id,plant_id,name) values('c9','p1','Nope')");check('viewer cannot add','row-level security' in o,o)
o=run(V,"select count(*) from contacts");check('viewer can read',o.strip().splitlines()[-1]=='2',o)
o=run(V,"select public.bulk_save('[]','[{\"id\":\"c9\",\"plant_id\":\"p1\",\"name\":\"Nope\"}]','[]','[]',null)");check('viewer bulk refused','not allowed' in o,o)
# anon
o=run('-',"set role anon; select count(*) from plants");check('anonymous visitor cannot read data','permission denied' in o,o)
# history written by server
h=run(A,"select user_id||' | '||role||' | '||action from activity order by id")
print('--- history so far ---');print(h);print('---')
check('history: staff add plant logged','factory1 | staff | Added plant Plant A, Chandrapur' in h,h)
check('history: staff add contact logged','factory1 | staff | Added contact Ravi Kumar (Plant A, Chandrapur)' in h,h)
check('history: editor edit shows what changed','editor1 | editor | Edited contact Ravi Kumar (Plant A, Chandrapur) - changed designation EE -> SE, phone 9000000001 -> 9111111111' in h,h)
check('history: bulk logs one line only','factory1 | staff | Added 1 contact (bulk)' in h and 'Added contact Sunita' not in h,h)
check('history: member creation logged','ons | admin | Added member factory1 (staff)' in h,h)
check('history: refused actions not logged','HACK' not in h and 'Nope' not in h)
# admin full rights + cascade delete logging
o=run(A,"delete from plants where id='p1'; select count(*) from contacts where plant_id='p1'");check('admin deletes plant, contacts cascade',o.strip().endswith('0'),o)
h=run(A,"select action from activity order by id desc limit 3");print(h)
check('history: plant delete logged once, contacts not individually','Deleted plant Plant A, Chandrapur' in h and 'Deleted contact' not in h,h)
# reset password
run('-',"insert into auth.sessions(user_id) values('%s')"%S)
o=run(A,"select public.reset_member_password('factory1','Newpass2026')");check('admin resets password',o=='',o)
check('new password works / old does not',run('-',"select encrypted_password=extensions.crypt('Newpass2026',encrypted_password), encrypted_password=extensions.crypt('Plant2026',encrypted_password) from auth.users where id='%s'"%S)=='t|f')
check('old sessions removed on reset',run('-',"select count(*) from auth.sessions where user_id='%s'"%S)=='0')
h=run(A,"select action from activity order by id desc limit 1");check('reset logged','Reset password for factory1' in h,h)
# disable
o=run(A,"select public.set_member_active('factory1',false)");check('admin disables member',o=='',o)
o=run(S,"select count(*) from plants");check('disabled member sees nothing','0'==o.strip().splitlines()[-1],o)
o=run(S,"insert into plants(id,name) values('px','X')");check('disabled member cannot add','row-level security' in o,o)
o=run(A,"select public.set_member_active('factory1',true)");o=run(S,"select count(*) from plants");check('re-enabled member sees data again',o.strip().splitlines()[-1]!='0',o)
# safeguards
o=run(A,"select public.set_member_active('ons',false)");check('last admin cannot be disabled','At least one admin' in o,o)
o=run(A,"select public.set_member_role('ons','staff')");check('last admin cannot be demoted','At least one admin' in o,o)
o=run(A,"select public.remove_member('ons')");check('admin cannot remove self','cannot remove yourself' in o,o)
o=run(A,"select public.set_member_role('editor1','viewer')");check('role change ok',o=='',o)
o=run(E,"update contacts set phone='5' where id='c2'; select phone from contacts where id='c2'");check('demoted editor can no longer edit',not o.strip().endswith('5'),o)
# admin bulk with delete + settings
o=run(A,"select public.bulk_save('[{\"id\":\"p3\",\"name\":\"Plant C\",\"type\":\"g\"}]','[{\"id\":\"c3\",\"plant_id\":\"p3\",\"name\":\"Z\"}]','[\"p2\"]','[\"c2\"]','Imported 1 contacts from test.xlsx')");check('admin bulk add+delete ok',o=='' ,o)
check('bulk delete worked',run(A,"select count(*) from plants where id='p2'")=='0')
o=run(A,"update settings set data='{\"company\":\"ONS\"}' where id=1; select data->>'company' from settings");check('admin can save settings',o.strip().endswith('ONS'),o)
o=run(S,"update settings set data='{\"company\":\"HACKED\"}' where id=1; select data->>'company' from settings");check('staff cannot change settings',o.strip().endswith('ONS'),o)
check('company change is logged',run(A,"select count(*) from activity where action='Company profile updated' and user_id='ons'")=='1')
run(A,"update settings set data='{\"company\":\"ONS\"}' where id=1");check('no log when nothing changed',run(A,"select count(*) from activity where action like 'Company profile updated%'")=='1')
check('failed staff change not logged',run(A,"select count(*) from activity where action like 'Company profile updated%' and user_id='factory1'")=='0')
# sign-in note + sync state
run(S,"select public.note_sign_in()");check('sign-in noted',run(A,"select count(*) from activity where action='Signed in' and user_id='factory1'")=='1')
check('last_seen set',run(A,"select last_seen is not null from profiles where user_id='factory1'")=='t')
o=run(S,"select (public.sync_state()->>'p')::int");check('sync_state works',o.strip().splitlines()[-1].isdigit(),o)
# clear history admin only
n0=run(A,"select count(*) from activity");run(S,"delete from activity");check('staff cannot clear history',run(A,"select count(*) from activity")==n0 and int(n0)>0,n0)
o=run(A,"delete from activity where id>0; select count(*) from activity");check('admin can clear history',o.strip().endswith('0'),o)
# remove member
o=run(A,"select public.remove_member('view1')");check('admin removes member',o=='' and run('-',"select count(*) from auth.users where email like 'view1@%'")=='0',o)
# recovery (SQL editor only)
run('-',"update profiles set active=false where user_id='factory1'")
o=run('-',"select public.recover_member('factory1','Recovered2026')");check('recover_member works from SQL editor','Password reset' in o,o)
check('recovered member active again',run('-',"select active from profiles where user_id='factory1'")=='t')
check('recovered password is stored hashed and matches',run('-',"select encrypted_password = extensions.crypt('Recovered2026', encrypted_password) from auth.users where email like 'factory1@%'")=='t')
o=run(S,"select public.recover_member('ons','Hacked2026x')");check('members cannot call recover_member','permission denied' in o.lower(),o)
o=run('-',"select public.recover_member('ons','short')");check('recover refuses weak password','at least 8' in o,o)
print(f'\n{ok} passed, {bad} failed')
