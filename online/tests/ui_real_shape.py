import asyncio, json
from playwright.async_api import async_playwright
URL='http://127.0.0.1:8765/plant-directory-online.html'
ok=bad=0
def check(n,c,x=''):
    global ok,bad
    if c: ok+=1;print('  ok  ',n)
    else: bad+=1;print('  FAIL',n,x)
async def main():
    async with async_playwright() as p:
        b=await p.chromium.launch();ctx=await b.new_context(viewport={'width':1280,'height':820})
        pg=await ctx.new_page();errs=[]
        pg.on('pageerror',lambda e:errs.append(str(e)))
        pg.on('dialog',lambda d:asyncio.ensure_future(d.accept()))
        await pg.route('**/supabase-js**',lambda r:r.fulfill(status=200,content_type='text/javascript',body=open('fake_supabase_js.js').read()))
        await pg.goto(URL);await pg.wait_for_selector('#lId')
        check('login mode with config',await pg.evaluate("mode")=='login')
        await pg.fill('#lId','ONS');await pg.fill('#lPw','bad');await pg.click('#lGo')
        await pg.wait_for_function("/Incorrect/.test(document.getElementById('lErr').textContent)")
        check('wrong password message',True)
        await pg.fill('#lPw','Good12345');await pg.click('#lGo');await pg.wait_for_selector('#lock',state='hidden')
        log=await pg.evaluate("__sb.log")
        check('email is lower-case id @ons-directory.invalid',any(l.get('email')=='ons@ons-directory.invalid' for l in log))
        check('paged loads for plants/contacts + settings + activity',all(any(l.get('table')==t and l.get('op')=='select' for l in log) for t in ['plants','contacts','settings','activity']))
        check('plants range pagination',any(l.get('table')=='plants' and l.get('range')==[0,999] for l in log))
        check('realtime subscribed to 4 tables',sorted(await pg.evaluate("__sb.subscribed"))==['activity','contacts','plants','settings'])
        check('data loaded into app',await pg.evaluate("db.plants.length===1&&db.contacts.length===1&&db.company==='ONS Fake'"))
        check('role admin',await pg.evaluate("role")=='admin')
        await pg.evaluate("document.getElementById('welcome').hidden=true;if(document.getElementById('dTut').open)document.getElementById('dTut').close()")
        # small pushes
        await pg.evaluate("sec='gov';db.plants.push({id:'p2',name:'New',type:'g'});db.contacts.push({id:'c2',t:1,plantId:'p2',name:'Z',designation:'',dept:'',phone:'',email:'',remark:''});db.contacts[0].designation='SE';save()")
        await pg.wait_for_timeout(700)
        log=await pg.evaluate("__sb.log")
        ins=[l for l in log if l.get('op')=='insert'];upd=[l for l in log if l.get('op')=='update' and l.get('table')=='contacts']
        check('insert plants then contacts',[l['table'] for l in ins]==['plants','contacts'])
        check('contact row uses plant_id column',ins[1]['body'][0].get('plant_id')=='p2' and 'plantId' not in ins[1]['body'][0])
        check('update filters by id',upd and upd[0]['filters']==[['eq','id','c1']])
        # delete contact
        await pg.evaluate("db.contacts=db.contacts.filter(c=>c.id!=='c2');save()");await pg.wait_for_timeout(600)
        log=await pg.evaluate("__sb.log")
        check('delete uses in(id)',any(l.get('op')=='delete' and l['table']=='contacts' and l['filters']==[['in','id',['c2']]] for l in log))
        # bulk
        await pg.evaluate("for(let i=0;i<10;i++)db.contacts.push({id:'b'+i,t:1,plantId:'p1',name:'B'+i,designation:'',dept:'',phone:'',email:'',remark:''});logA('Imported 10');save()");await pg.wait_for_timeout(700)
        rp=await pg.evaluate("__sb.rpcNames")
        check('bulk_save params',['bulk_save',['p_contacts','p_del_contacts','p_del_plants','p_label','p_plants']] in rp,rp)
        # settings
        await pg.evaluate("db.company='New Co';save()");await pg.wait_for_timeout(600)
        log=await pg.evaluate("__sb.log")
        check('settings update id=1',any(l.get('table')=='settings' and l.get('op')=='update' and l['filters']==[['eq','id',1]] for l in log))
        # members
        await pg.evaluate("API.createMember({id:'a1',name:'A',pw:'Plant2026',role:'staff'})")
        await pg.evaluate("API.resetPassword('a1','Plant2027')");await pg.evaluate("API.setActive('a1',false)");await pg.evaluate("API.setRole('a1','viewer')");await pg.evaluate("API.removeMember('a1')")
        await pg.evaluate("API.noteSignIn()");await pg.evaluate("API.syncState()");await pg.evaluate("API.clearActivity()")
        rp=await pg.evaluate("__sb.rpcNames");names={n:a for n,a in rp}
        check('create_member params',names.get('create_member')==['p_name','p_pw','p_role','p_user'],names.get('create_member'))
        check('reset_member_password params',names.get('reset_member_password')==['p_pw','p_user'])
        check('set_member_active params',names.get('set_member_active')==['p_active','p_user'])
        check('set_member_role params',names.get('set_member_role')==['p_role','p_user'])
        check('remove_member params',names.get('remove_member')==['p_user'])
        check('note_sign_in and sync_state called',('note_sign_in' in names) and ('sync_state' in names))
        # password verify uses a second client and does not touch the session
        okv=await pg.evaluate("API.verify('ons','Good12345')");badv=await pg.evaluate("API.verify('ons','bad')")
        check('verify true/false',okv is True and badv is False)
        check('verify keeps the main session',await pg.evaluate("!!__sb.session"))
        await pg.evaluate("API.changePassword('Newpass2026')")
        check('change password via auth.updateUser',any(l.get('auth')=='updateUser' for l in await pg.evaluate("__sb.log")))
        # server rows arriving live
        await pg.evaluate("onRemote('contacts','INSERT',{id:'live1',plant_id:'p1',name:'Live Guy',designation:'',dept:'',phone:'',email:'',remark:'',t:2})")
        check('live insert applied',await pg.evaluate("db.contacts.some(c=>c.id==='live1')"))
        await pg.evaluate("onRemote('contacts','DELETE',null,{id:'live1'})")
        check('live delete applied',await pg.evaluate("!db.contacts.some(c=>c.id==='live1')"))
        await pg.evaluate("onRemote('plants','DELETE',null,{id:'p1'})")
        check('live plant delete removes its contacts',await pg.evaluate("!db.contacts.some(c=>c.plantId==='p1')"))
        check('no push loop after remote events',await pg.evaluate("countD(delta())===0"))
        # echo of an older save must not overwrite a newer local edit
        await pg.evaluate("db.plants=[{id:'p1',name:'Plant 1',type:'g'}];db.contacts=[{id:'c1',t:1,plantId:'p1',name:'Ravi',designation:'EE',dept:'',phone:'1',email:'',remark:''}];snapshot();db.contacts[0].designation='NEWER'")
        await pg.evaluate("onRemote('contacts','UPDATE',{id:'c1',plant_id:'p1',name:'Ravi',designation:'SE',dept:'',phone:'1',email:'',remark:'',t:1})")
        check('newer unsaved local edit survives an older echo',await pg.evaluate("db.contacts.find(c=>c.id==='c1').designation")=='NEWER')
        check('...and is still queued for saving',await pg.evaluate("countD(delta())===1"))
        print('\nJS errors:',errs or 'none');print('RESULT',ok,'ok',bad,'failed')
        await b.close()
asyncio.run(main())
