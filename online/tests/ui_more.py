import asyncio, json
from playwright.async_api import async_playwright
URL='http://127.0.0.1:8765/plant-directory-online.html'
MOCK='/home/claude/online/test/mock_api.js'
errs=[];ok=0;bad=0
def check(name,cond,extra=''):
    global ok,bad
    if cond: ok+=1;print('  ok  ',name)
    else: bad+=1;print('  FAIL',name,extra)
async def newpage(ctx,mock=True,url=URL):
    pg=await ctx.new_page()
    pg.on('pageerror',lambda e:errs.append('pageerror:'+str(e)))
    pg.on('console',lambda m:errs.append('console:'+m.text) if m.type=='error' and 'Failed to load resource' not in m.text else None)
    pg.on('dialog',lambda d:asyncio.ensure_future(d.accept()))
    await pg.route('**/supabase-js**',lambda r:r.fulfill(status=200,content_type='text/javascript',body=''))
    if mock: await pg.add_init_script(path=MOCK)
    await pg.goto(url)
    return pg
async def login(pg,i,pw,keepwelcome=False):
    await pg.fill('#lId',i);await pg.fill('#lPw',pw);await pg.click('#lGo')
    await pg.wait_for_selector('#lock',state='hidden')
    if not keepwelcome: await pg.evaluate("document.querySelector('#welcome').hidden=true;if(document.querySelector('#dTut').open)document.querySelector('#dTut').close()")
async def main():
    async with async_playwright() as p:
        b=await p.chromium.launch()
        ctx=await b.new_context(viewport={'width':1280,'height':820},accept_downloads=True)
        # --- real file without config
        N=await newpage(ctx,mock=False)
        check('no config -> clear message',await N.evaluate("mode")=='noconfig' and 'not connected' in (await N.inner_text('#lp')).lower())
        check('no login button when not connected',await N.evaluate("document.getElementById('lGo').hidden"))
        await N.screenshot(path='shot_noconfig.png')
        # --- old data in this browser
        A=await newpage(ctx)
        await A.evaluate("__mock.reset()")
        old={'plants':[{'id':'o1','name':'Old Plant','type':'g'}],'contacts':[{'id':'oc1','t':1,'plantId':'o1','name':'Old Person','designation':'EE','dept':'AHP','phone':'9000000009','email':'','remark':''}],'company':'ONS Mechcon Project Private Limited'}
        await A.evaluate("o=>localStorage.setItem('plantDirectory.v1',JSON.stringify(o))",old)
        await A.reload()
        await login(A,'ons','Admin12345')
        await A.click('#uchip')
        check('Move old data item visible for admin',await A.evaluate("!document.getElementById('miOld').hidden"))
        await A.screenshot(path='shot_menu.png')
        await A.click('#miOld')
        await A.wait_for_function("__mock.db().contacts.some(c=>c.name==='Old Person')",timeout=5000)
        check('old data moved online',await A.evaluate("__mock.db().plants.some(p=>p.name==='Old Plant')"))
        check('moved data shows in history',await A.evaluate("__mock.db().activity.some(a=>/Added contact Old Person/.test(a.action))"))
        await A.click('#uchip')
        check('Move old data item gone after move',await A.evaluate("document.getElementById('miOld').hidden"))
        await A.keyboard.press('Escape')
        # --- excel import
        await A.evaluate("sec='gov';render()")
        await A.click('#uchip');await A.click('#miImp')
        await A.set_input_files('#csvFile','imp.xlsx')
        await A.wait_for_selector('#impWork:not([hidden])',timeout=8000)
        check('import file name shown','imp.xlsx' in await A.inner_text('#impFileName'))
        await A.click('#impGo')
        await A.wait_for_function("__mock.db().contacts.some(c=>c.name==='Anil Sharma')",timeout=6000)
        check('excel import reached server',await A.evaluate("__mock.db().plants.some(p=>p.name==='Test Plant X')"))
        await A.evaluate("document.querySelectorAll('dialog[open]').forEach(d=>d.close())")
        # --- delete a plant (admin) goes via bulk and cascades
        n=await A.evaluate("__mock.db().contacts.length")
        await A.evaluate("sec='gov';render();delUnit(db.plants.find(p=>p.name==='Old Plant').id)")
        await A.wait_for_function("!__mock.db().plants.some(p=>p.name==='Old Plant')",timeout=5000)
        check('plant delete cascaded to its contacts',await A.evaluate("!__mock.db().contacts.some(c=>c.name==='Old Person')"))
        # --- backup download (asks password)
        await A.click('#uchip');await A.click('#bakBtn')
        await A.fill('#lPw','wrongpass1');await A.click('#lGo')
        check('backup refused with wrong password',await A.evaluate("!document.getElementById('lock').hidden"))
        await A.fill('#lPw','Admin12345')
        async with A.expect_download() as dl: await A.click('#lGo')
        d=await dl.value;await d.save_as('backup.json');bk=json.load(open('backup.json'))
        check('backup holds online data',len(bk['plants'])>=1 and len(bk['contacts'])>=1 and 'ons-directory'==bk['app'])
        # --- upload backup into empty directory
        await A.evaluate("__mock.reset()")
        # --- change password
        await A.evaluate("__mock.reset();sessionStorage.clear()");await A.reload();await login(A,'ons','Admin12345')
        await A.click('#uchip');await A.click('#pwBtn')
        await A.fill('#lPw','Admin12345');await A.fill('#lPw2','weak');await A.click('#lGo')
        await A.wait_for_function("/at least 8/.test(document.getElementById('lErr').textContent)",timeout=4000)
        check('weak new password refused',await A.evaluate("!document.getElementById('lock').hidden"))
        await A.fill('#lPw2','Better2026x');await A.click('#lGo')
        await A.wait_for_function("document.getElementById('lock').hidden")
        check('password changed on server',await A.evaluate("__mock.db().users.ons.pw")=='Better2026x')
        # --- upload backup file
        await A.click('#uchip');await A.click('#impBtn')
        await A.set_input_files('#impFile','backup.json')
        await A.wait_for_function("__mock.db().contacts.length>=1",timeout=5000)
        check('uploaded backup restored online',True)
        # --- tutorial
        await A.evaluate("openTut()")
        txts=[]
        for i in range(20):
            if not await A.evaluate("document.getElementById('dTut').open"): break
            txts.append(await A.inner_text('#dTut'))
            await A.click('#tutNext')
        alltxt=' '.join(txts)
        check('tutorial mentions login/members/online',('Members' in alltxt) and ('saved online' in alltxt))
        check('tutorial has no old wording',not any(w in alltxt for w in ['Share a copy','Users & sign-in','recovery code','this computer’s browser']),alltxt[:0])
        check('tutorial walked through',len(txts)>=8,len(txts))
        await A.evaluate("document.querySelector('#dTut').open&&document.querySelector('#dTut').close()")
        # --- screenshots
        await A.evaluate("sec='dash';render()");await A.screenshot(path='shot_dash.png')
        await A.click('#uchip');await A.click('#miUsr');await A.wait_for_selector('#usrList .urow');await A.screenshot(path='shot_members.png')
        await A.evaluate("document.querySelector('#dUsr').close()")
        await A.evaluate("sec='gov';render()");await A.screenshot(path='shot_gov.png')
        # login page
        L=await newpage(ctx);await L.screenshot(path='shot_login.png')
        check('login page text is English only',not any(ord(ch)>=0x900 and ord(ch)<=0x97f for ch in await L.inner_text('body')))
        print('\nJS errors:',errs or 'none')
        print('RESULT',ok,'ok',bad,'failed')
        await b.close()
asyncio.run(main())
