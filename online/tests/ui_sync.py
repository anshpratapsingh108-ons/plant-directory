import asyncio, sys
from playwright.async_api import async_playwright
URL='http://127.0.0.1:8765/plant-directory-online.html'
MOCK='/home/claude/online/test/mock_api.js'
errs=[];ok=0;bad=0
def check(name,cond,extra=''):
    global ok,bad
    if cond: ok+=1;print('  ok  ',name)
    else: bad+=1;print('  FAIL',name,extra)
async def newpage(ctx):
    pg=await ctx.new_page()
    pg.on('pageerror',lambda e:errs.append('pageerror:'+str(e)))
    pg.on('console',lambda m:errs.append('console:'+m.text) if m.type=='error' and 'Failed to load resource' not in m.text else None)
    pg.on('dialog',lambda d:asyncio.ensure_future(d.accept()))
    await pg.route('**/supabase-js**',lambda r:r.fulfill(status=200,content_type='text/javascript',body=''))
    await pg.add_init_script(path=MOCK)
    await pg.goto(URL)
    return pg
async def login(pg,i,pw):
    await pg.fill('#lId',i);await pg.fill('#lPw',pw);await pg.click('#lGo')
    await pg.wait_for_selector('#lock',state='hidden')
    await pg.evaluate("document.querySelector('#welcome').hidden=true;if(document.querySelector('#dTut').open)document.querySelector('#dTut').close()")
async def main():
    async with async_playwright() as p:
        b=await p.chromium.launch()
        ctx=await b.new_context(viewport={'width':1280,'height':820})
        A=await newpage(ctx)
        await A.evaluate("window.__mock.reset()")
        await A.reload();await A.wait_for_selector('#lId')
        print('admin login')
        await login(A,'ons','Admin12345')
        check('admin role',await A.evaluate('role')=='admin')
        check('sync pill visible',await A.is_visible('#syncPill'))
        # add plant
        await A.evaluate("sec='gov';render()")
        await A.evaluate("openUnit()");await A.fill('#pName','Plant A, Chandrapur');await A.click('#savePlant')
        await A.wait_for_function("__mock.db().plants.length===1",timeout=5000)
        check('plant stored on server',await A.evaluate("__mock.db().plants.length")==1)
        # create staff + viewer + editor
        await A.click('#uchip');await A.click('#miUsr')
        for uid,pw,r in [('factory1','Plant2026','staff'),('viewer1','Plant2026','viewer'),('editor1','Plant2026','editor')]:
            await A.fill('#nuId',uid);await A.fill('#nuName',uid.title());await A.fill('#nuPw',pw);await A.select_option('#nuRole',r);await A.click('#nuAdd')
            await A.wait_for_function("document.querySelector('#usrCred') && !document.querySelector('#usrCred').hidden")
            await A.wait_for_function("document.querySelectorAll('#usrList .urow').length>=%d"%(['staff','viewer','editor'].index(r)+2))
        check('cred box shows id+password','factory1' in await A.inner_text('#usrCredT') or 'editor1' in await A.inner_text('#usrCredT'))
        check('members list has 4',await A.evaluate("document.querySelectorAll('#usrList .urow').length")==4)
        await A.evaluate("document.querySelector('#dUsr').close()")
        # staff on second "computer"
        S=await newpage(ctx)
        await login(S,'factory1','Plant2026')
        await S.evaluate("sec='gov';render()")
        check('staff role',await S.evaluate('role')=='staff')
        check('staff sees admin plant',await S.evaluate("db.plants.length")==1)
        check('staff menu: admin items hidden',await S.evaluate("['miCo','miUsr','miHist','csvBtn','bakBtn','impBtn'].every(k=>document.getElementById(k).hidden)"))
        # live: staff adds contact -> admin sees
        await S.evaluate("sel=db.plants[0].id;render()")
        await S.evaluate("openContact()");await S.fill('#fName','Ravi Kumar');await S.fill('#fDes','EE');await S.fill('#fDept','AHP');await S.fill('#fPhone','9000000001');await S.click('#saveContact')
        await A.wait_for_function("db.contacts.length===1",timeout=4000)
        check('admin got staff contact live (no reload)',await A.evaluate("db.contacts[0].name")=='Ravi Kumar')
        await A.wait_for_function("db.log.some(x=>/Added contact Ravi Kumar/.test(x.a))",timeout=4000)
        check('admin history has staff entry with member id',await A.evaluate("db.log.some(x=>x.u==='factory1'&&x.r==='staff'&&/Ravi Kumar/.test(x.a))"))
        check('admin badge shows new',await A.evaluate("!document.getElementById('ubadge').hidden"))
        check('staff has no history in memory',await S.evaluate("db.log.length")==0)
        # staff cannot edit/delete via UI
        await S.evaluate("sec='gov';sel=db.plants[0].id;render()")
        check('staff: no Edit/Delete buttons',await S.evaluate("![...document.querySelectorAll('button')].some(b=>/^(Edit|Delete)/.test(b.textContent)&&b.offsetParent)"))
        check('staff openContact(existing) blocked',await S.evaluate("openContact(db.contacts[0].id);document.getElementById('dContact').open")==False)
        # admin edits -> staff sees
        await A.evaluate("sec='gov';sel=db.plants[0].id;render()")
        await A.evaluate("openContact(db.contacts[0].id)");await A.fill('#fDes','SE');await A.click('#saveContact')
        await S.wait_for_function("db.contacts[0].designation==='SE'",timeout=4000)
        check('staff got admin edit live',True)
        check('edit history text',await A.evaluate("db.log.some(x=>/Edited contact Ravi Kumar/.test(x.a)&&/designation/.test(x.a))") )
        # admin deletes -> staff sees
        await A.evaluate("db.contacts=db.contacts.filter(x=>false);logA('Deleted contact Ravi Kumar');save()")
        await S.wait_for_function("db.contacts.length===0",timeout=4000)
        check('staff got delete live',True)
        # viewer limits
        V=await newpage(ctx);await login(V,'viewer1','Plant2026');await V.evaluate("sec='gov';sel=db.plants[0].id;render()")
        check('viewer: no add buttons',await V.evaluate("['addPlantBtn','addContactBtn'].every(k=>document.getElementById(k).hidden||!document.getElementById(k).offsetParent)"))
        check('viewer cannot open add',await V.evaluate("openContact();openUnit();!document.getElementById('dContact').open&&!document.getElementById('dPlant').open"))
        # editor limits
        Ed=await newpage(ctx);await login(Ed,'editor1','Plant2026');await Ed.evaluate("sec='gov';sel=db.plants[0].id;render()")
        await Ed.evaluate("openContact()");await Ed.fill('#fName','Anil');await Ed.fill('#fPhone','9111111111');await Ed.click('#saveContact')
        await Ed.wait_for_function("__mock.db().contacts.some(c=>c.name==='Anil')",timeout=5000)
        await Ed.evaluate("sec='gov';sel=db.plants[0].id;render()")
        check('editor has Edit not Delete',await Ed.evaluate("[...document.querySelectorAll('button')].some(b=>/^Edit/.test(b.textContent)&&b.offsetParent)&&![...document.querySelectorAll('button')].some(b=>/^Delete/.test(b.textContent)&&b.offsetParent)"))
        # push refused by server -> toast + reload
        await S.evaluate("__mock.fail='rls'");await S.evaluate("db.contacts.push({id:'zz1',t:1,plantId:db.plants[0].id,name:'Ghost',designation:'',dept:'',phone:'',email:'',remark:''});save()")
        await S.wait_for_function("!db.contacts.some(c=>c.id==='zz1')",timeout=6000)
        await S.evaluate("__mock.fail=null")
        check('refused push rolled back to server data',True)
        # offline then retry
        await S.evaluate("__mock.fail='net'");await S.evaluate("db.contacts.push({id:'zz2',t:1,plantId:db.plants[0].id,name:'Late',designation:'',dept:'',phone:'',email:'',remark:''});save()")
        await S.wait_for_function("document.querySelector('#syncPill').className.includes('off')",timeout=5000)
        check('pill says no connection',True)
        await S.evaluate("__mock.fail=null")
        await S.wait_for_function("document.querySelector('#syncPill').textContent==='Saved online'",timeout=9000)
        check('retry saved after connection returned',await A.evaluate("__mock.db().contacts.some(c=>c.id==='zz2')"))
        # role change reaches an open session
        await A.click('#uchip');await A.click('#miUsr');await A.wait_for_selector('#usrList .urow')
        await A.evaluate("[...document.querySelectorAll('#usrList .urow')].find(r=>/editor1/.test(r.textContent)).querySelector('select').value='viewer';[...document.querySelectorAll('#usrList .urow')].find(r=>/editor1/.test(r.textContent)).querySelector('select').dispatchEvent(new Event('change'))")
        await A.wait_for_function("__mock.db().users.editor1.role==='viewer'")
        await A.evaluate("document.querySelector('#dUsr').close()")
        await Ed.evaluate("checkState()")
        await Ed.wait_for_function("role==='viewer'",timeout=5000)
        await Ed.evaluate("sec='gov';sel=db.plants[0].id;render()")
        check('open session picks up role change',await Ed.evaluate("document.getElementById('addContactBtn').hidden||!document.getElementById('addContactBtn').offsetParent"))
        # disable staff while staff is logged in -> signed out
        await A.click('#uchip');await A.click('#miUsr');await A.wait_for_selector('#usrList .urow')
        await A.evaluate("[...document.querySelectorAll('#usrList .urow')].find(r=>/factory1/.test(r.textContent)).querySelectorAll('button')[1].click()")
        await A.wait_for_function("/factory1 – disabled/.test(document.getElementById('usrList').textContent)")
        await A.evaluate("document.querySelector('#dUsr').close()")
        await S.evaluate("checkState()")
        await S.wait_for_function("!document.getElementById('lock').hidden",timeout=6000)
        check('disabled member kicked out of open session',True)
        await A.click('#uchip');await A.click('#miUsr');await A.wait_for_selector('#usrList .urow')
        await A.evaluate("[...document.querySelectorAll('#usrList .urow')].find(r=>/factory1/.test(r.textContent)).querySelectorAll('button')[1].click()")
        await A.wait_for_function("!/factory1 – disabled/.test(document.getElementById('usrList').textContent)")
        await A.evaluate("document.querySelector('#dUsr').close()")
        # disable staff -> cannot sign in
        await A.click('#uchip');await A.click('#miUsr');await A.wait_for_selector('#usrList .urow')
        await A.evaluate("[...document.querySelectorAll('#usrList .urow')].find(r=>/factory1/.test(r.textContent)).querySelectorAll('button')[1].click()")
        await A.wait_for_function("/factory1 – disabled/.test(document.getElementById('usrList').textContent)")
        T=await newpage(ctx);await T.fill('#lId','factory1');await T.fill('#lPw','Plant2026');await T.click('#lGo')
        await T.wait_for_function("/disabled/.test(document.getElementById('lErr').textContent)")
        check('disabled member blocked with message',True)
        # reset password
        await A.evaluate("[...document.querySelectorAll('#usrList .urow')].find(r=>/viewer1/.test(r.textContent)).querySelectorAll('button')[0].click()")
        await A.fill('#rstPw','Newpass2026');await A.click('#rstGo')
        await A.wait_for_function("!document.getElementById('usrCred').hidden&&/viewer1/.test(document.getElementById('usrCredT').textContent)")
        check('reset shows new credentials','Newpass2026' in await A.inner_text('#usrCredT'))
        T2=await newpage(ctx);await T2.fill('#lId','viewer1');await T2.fill('#lPw','Plant2026');await T2.click('#lGo')
        await T2.wait_for_function("/Incorrect/.test(document.getElementById('lErr').textContent)")
        await T2.fill('#lPw','Newpass2026');await T2.click('#lGo');await T2.wait_for_selector('#lock',state='hidden')
        check('old password dead, new works',True)
        # history dialog
        await A.evaluate("document.querySelector('#dUsr').close()")
        await A.evaluate("openHist('staff')")
        txt=await A.inner_text('#histList')
        check('history lists member changes',('factory1' in txt) and 'Ravi Kumar' in txt)
        check('history opened clears badge',await A.evaluate("document.getElementById('ubadge').hidden"))
        # bulk label
        await A.evaluate("document.querySelector('#dHist').close()")
        await A.evaluate("""(()=>{const pid=db.plants[0].id;for(let i=0;i<30;i++)db.contacts.push({id:'bk'+i,t:1,plantId:pid,name:'Bulk '+i,designation:'',dept:'',phone:'9'+i,email:'',remark:''});logA('Imported 30 contacts from Excel');save()})()""")
        await A.wait_for_function("db.log.some(x=>x.a==='Imported 30 contacts from Excel')",timeout=5000)
        check('bulk import goes in one call with label',await A.evaluate("__mock.calls.some(c=>c[0]==='bulk'&&c[2]==='Imported 30 contacts from Excel')"))
        await Ed.wait_for_function("db.contacts.filter(c=>/^Bulk/.test(c.name)).length===30",timeout=5000)
        check('editor tab received bulk rows live',True)
        # company change by admin shows live
        await A.evaluate("db.company='ONS Test Co';logA('Company profile updated');save()")
        await Ed.wait_for_function("db.company==='ONS Test Co'",timeout=4000)
        check('company name live',True)
        # logout
        await A.click('#uchip');await A.click('#lockBtn');await A.wait_for_selector('#lId')
        check('logout returns to login',await A.evaluate("sessionStorage.getItem('mock.me')")is None)
        print('\nJS errors:',errs or 'none')
        print('RESULT',ok,'ok',bad,'failed')
        await b.close()
asyncio.run(main())
