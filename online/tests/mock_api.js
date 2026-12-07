// Test double for the Supabase server: same rules (roles, history written by the "server"), kept in localStorage,
// live events through BroadcastChannel so several tabs behave like several computers.
(function(){
const K='mock.db',bc=new BroadcastChannel('mock.events'),listeners=new Set();
const load=()=>{try{return JSON.parse(localStorage.getItem(K))}catch(e){return null}};
const store=d=>localStorage.setItem(K,JSON.stringify(d));
if(!load())store({users:{ons:{id:'ons',name:'Owner',role:'admin',active:true,pw:'Admin12345',created_at:new Date().toISOString(),last_seen:null}},plants:[],contacts:[],settings:{},activity:[],seq:0,ver:0});
const wait=()=>new Promise(r=>setTimeout(r,15));
const E=(m,code)=>{const e=new Error(m);if(code)e.code=code;return e};
let cur=()=>{try{return sessionStorage.getItem('mock.me')}catch(e){return null}};
window.__mock={fail:null,calls:[],reset(){localStorage.removeItem(K)},db:load};
function who(d){const id=cur();const u=id&&d.users[id];if(!u||!u.active)throw E('not allowed (row-level security)','42501');return u}
function emit(table,type,row,old){const ev={table,type,row,old};bc.postMessage(ev);setTimeout(()=>listeners.forEach(f=>f(ev)),5)}
bc.onmessage=e=>listeners.forEach(f=>f(e.data));
function log(d,u,text){d.seq++;const a={id:d.seq,at:new Date().toISOString(),user_id:u.id,user_name:u.name,role:u.role,action:text};d.activity.unshift(a);emit('activity','INSERT',a)}
function can(u,op){if(op==='insert')return['admin','editor','staff'].includes(u.role);if(op==='update')return['admin','editor'].includes(u.role);return u.role==='admin'}
const plantName=(d,id)=>{const p=d.plants.find(x=>x.id===id);return p?p.name:'?'};
function checkFail(){if(window.__mock.fail==='net')throw E('Failed to fetch','net');if(window.__mock.fail==='rls')throw E('new row violates row-level security policy','42501')}
function tick(d){d.ver++}
window.ONS_API={
  async session(){await wait();const d=load(),id=cur();if(!id||!d.users[id])return null;const u=d.users[id];return{id:u.id,name:u.name,role:u.role,active:u.active}},
  async signIn(id,pw){await wait();if(window.__mock.fail==='net')throw E('Failed to fetch','net');const d=load(),u=d.users[id];
    if(!u||u.pw!==pw)throw E('Invalid login credentials','bad');if(!u.active)throw E('disabled','disabled');sessionStorage.setItem('mock.me',id);return{id:u.id,name:u.name,role:u.role,active:true}},
  async verify(id,pw){await wait();const u=load().users[id];return !!u&&u.pw===pw},
  async signOut(){sessionStorage.removeItem('mock.me')},
  async changePassword(pw){await wait();const d=load(),u=who(d);u.pw=pw;store(d)},
  async loadAll(admin){await wait();const d=load();who(d);return{plants:d.plants.slice(),contacts:d.contacts.slice(),settings:d.settings,activity:admin?d.activity.slice(0,500):[]}},
  async insert(t,rows){await wait();checkFail();window.__mock.calls.push(['insert',t,rows.length]);const d=load(),u=who(d);if(!can(u,'insert'))throw E('new row violates row-level security policy','42501');
    rows.forEach(r=>{if(d[t].some(x=>x.id===r.id))throw E('duplicate key','23505');
      if(t==='contacts'&&!d.plants.some(p=>p.id===r.plant_id))throw E('foreign key violation','23503')});
    rows.forEach(r=>{d[t].push({...r,created_by:u.id});emit(t,'INSERT',r);
      log(d,u,t==='plants'?'Added '+(r.kind==='ho'?'head office':r.kind==='dl'?'dealer':'plant')+' '+r.name:'Added contact '+r.name+' ('+plantName(d,r.plant_id)+')')});tick(d);store(d)},
  async update(t,id,row){await wait();checkFail();window.__mock.calls.push(['update',t,1]);const d=load(),u=who(d);if(!can(u,'update'))throw E('not allowed (row-level security)','42501');
    const i=d[t].findIndex(x=>x.id===id);if(i<0)throw E('not allowed (row-level security)','42501');
    const o=d[t][i],ch=Object.keys(row).filter(k=>String(o[k]||'')!==String(row[k]||'')&&k!=='t'&&k!=='id');d[t][i]={...o,...row};emit(t,'UPDATE',d[t][i],o);
    log(d,u,t==='plants'?'Edited '+o.name+' - changed '+ch.join(', '):'Edited contact '+o.name+' ('+plantName(d,o.plant_id)+') - changed '+ch.join(', '));tick(d);store(d)},
  async remove(t,ids){await wait();checkFail();window.__mock.calls.push(['remove',t,ids.length]);const d=load(),u=who(d);if(!can(u,'delete'))throw E('not allowed (row-level security)','42501');
    ids.forEach(id=>{const o=d[t].find(x=>x.id===id);if(!o)return;d[t]=d[t].filter(x=>x.id!==id);
      if(t==='plants'){d.contacts=d.contacts.filter(c=>{if(c.plant_id===id){emit('contacts','DELETE',null,{id:c.id});return false}return true})}
      emit(t,'DELETE',null,{id});log(d,u,t==='plants'?'Deleted '+o.name:'Deleted contact '+o.name)});tick(d);store(d)},
  async bulk(a){await wait();checkFail();window.__mock.calls.push(['bulk',(a.contacts||[]).length,a.label]);const d=load(),u=who(d);if(u.role==='viewer')throw E('not allowed','42501');
    if((a.delPlants.length||a.delContacts.length)&&u.role!=='admin')throw E('only an admin can delete','42501');
    a.plants.forEach(r=>{const i=d.plants.findIndex(x=>x.id===r.id);if(i<0)d.plants.push({...r});else d.plants[i]={...d.plants[i],...r};emit('plants',i<0?'INSERT':'UPDATE',r)});
    a.contacts.forEach(r=>{const i=d.contacts.findIndex(x=>x.id===r.id);if(i<0)d.contacts.push({...r});else d.contacts[i]={...d.contacts[i],...r};emit('contacts',i<0?'INSERT':'UPDATE',r)});
    a.delContacts.forEach(id=>{d.contacts=d.contacts.filter(x=>x.id!==id);emit('contacts','DELETE',null,{id})});
    a.delPlants.forEach(id=>{d.plants=d.plants.filter(x=>x.id!==id);d.contacts=d.contacts.filter(c=>{if(c.plant_id===id){emit('contacts','DELETE',null,{id:c.id});return false}return true});emit('plants','DELETE',null,{id})});
    if(a.label)log(d,u,a.label);tick(d);store(d)},
  async saveSettings(s){await wait();checkFail();const d=load(),u=who(d);if(u.role!=='admin')throw E('not allowed (row-level security)','42501');d.settings=s;emit('settings','UPDATE',{id:1,data:s});tick(d);store(d)},
  async noteSignIn(){const d=load(),u=who(d);u.last_seen=new Date().toISOString();log(d,u,'Signed in');store(d)},
  async syncState(){await wait();const d=load(),id=cur(),u=id&&d.users[id];if(!u||!u.active)return null;return{plants:d.plants.length,contacts:d.contacts.length,ver:d.ver,r:u.role}},
  async members(){await wait();const d=load(),u=who(d);if(u.role!=='admin')throw E('only an admin','42501');return Object.values(d.users).map(x=>({user_id:x.id,full_name:x.name,role:x.role,active:x.active,last_seen:x.last_seen,created_at:x.created_at}))},
  async createMember(x){await wait();const d=load(),u=who(d);if(u.role!=='admin')throw E('only an admin','42501');if(d.users[x.id])throw E('That User ID is already taken');
    d.users[x.id]={id:x.id,name:x.name,role:x.role,active:true,pw:x.pw,created_at:new Date().toISOString(),last_seen:null};log(d,u,'Created member '+x.id+' ('+x.role+')');store(d)},
  async resetPassword(id,pw){await wait();const d=load(),u=who(d);if(u.role!=='admin')throw E('only an admin','42501');d.users[id].pw=pw;log(d,u,'Reset password of '+id);store(d)},
  async setActive(id,a){await wait();const d=load(),u=who(d);if(u.role!=='admin')throw E('only an admin','42501');d.users[id].active=a;log(d,u,(a?'Enabled ':'Disabled ')+id);store(d)},
  async setRole(id,r){await wait();const d=load(),u=who(d);if(u.role!=='admin')throw E('only an admin','42501');d.users[id].role=r;log(d,u,'Changed role of '+id+' to '+r);store(d)},
  async removeMember(id){await wait();const d=load(),u=who(d);if(u.role!=='admin')throw E('only an admin','42501');delete d.users[id];log(d,u,'Removed member '+id);store(d)},
  async clearActivity(){await wait();const d=load(),u=who(d);if(u.role!=='admin')throw E('only an admin','42501');d.activity=[];store(d)},
  subscribe(on,status){
    const f=ev=>{const d=load(),id=cur(),u=id&&d.users[id];if(ev.table==='activity'&&(!u||u.role!=='admin'))return;on(ev.table,ev.type,ev.row,ev.old)};
    listeners.add(f);setTimeout(()=>status('SUBSCRIBED'),20);
    return{stop(){listeners.delete(f)},drop(){status('CLOSED')}}}
};
})();
