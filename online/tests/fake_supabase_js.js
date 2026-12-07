window.ONS_CONFIG={url:"https://x.supabase.co",key:"anon"};
// Records what the real-server wrapper asks for, and answers with canned data. Checks call shapes only.
(function(){
window.__sb={log:[],rpcNames:[],session:null};
const prof={user_id:'ons',full_name:'Owner',role:'admin',active:true};
function builder(table){
  const st={table,op:'select',filters:[],body:null,range:null};
  const b={
    select(){if(st.op==='select'||st.op==='update'||st.op==='insert'||st.op==='delete')st.sel=true;return b},
    insert(x){st.op='insert';st.body=x;return b},update(x){st.op='update';st.body=x;return b},delete(){st.op='delete';return b},
    eq(k,v){st.filters.push(['eq',k,v]);return b},in(k,v){st.filters.push(['in',k,v]);return b},gt(k,v){st.filters.push(['gt',k,v]);return b},
    order(){return b},limit(){return b},range(a,z){st.range=[a,z];return b},
    maybeSingle(){st.single=true;return b},
    then(res,rej){window.__sb.log.push(JSON.parse(JSON.stringify(st)));
      let data=[];
      if(table==='profiles'&&st.single)data=prof;
      else if(table==='settings')data=st.single?{data:{company:'ONS Fake'}}:null;
      else if(st.op==='update'&&st.sel)data=[{id:'x'}];
      else if(table==='plants'&&st.op==='select')data=[{id:'p1',name:'Plant 1',type:'g',kind:null}];
      else if(table==='contacts'&&st.op==='select')data=[{id:'c1',plant_id:'p1',name:'Ravi',designation:'EE',dept:'',phone:'1',email:'',remark:'',t:1}];
      else if(table==='activity'&&st.op==='select')data=[{id:1,at:new Date().toISOString(),user_id:'ons',user_name:'Owner',role:'admin',action:'x'}];
      else if(table==='profiles')data=[{user_id:'ons',full_name:'Owner',role:'admin',active:true,created_at:new Date().toISOString(),last_seen:null}];
      return Promise.resolve({data,error:null}).then(res,rej)}
  };return b}
window.supabase={createClient(url,key,opts){
  const o=opts&&opts.auth||{};
  const auth={
    async signInWithPassword({email,password}){window.__sb.log.push({auth:'signIn',email,storageKey:o.storageKey});
      if(password==='bad')return{data:null,error:{message:'Invalid login credentials',status:400}};
      if(o.persistSession!==false)window.__sb.session={user:{id:'u1'},access_token:'tok'};return{data:{},error:null}},
    async getSession(){return{data:{session:window.__sb.session}}},
    async signOut(){if(o.persistSession!==false)window.__sb.session=null;return{error:null}},
    async updateUser(x){window.__sb.log.push({auth:'updateUser',keys:Object.keys(x)});return{data:{},error:null}}
  };
  const chans=[];
  return{auth,from:t=>builder(t),
    rpc(name,args){window.__sb.rpcNames.push([name,Object.keys(args||{}).sort()]);return Promise.resolve({data:name==='sync_state'?{p:1}:null,error:null})},
    realtime:{setAuth(){}},
    channel(n){const c={handlers:[],on(a,b,cb){c.handlers.push([b,cb]);return c},subscribe(cb){window.__sb.subscribed=c.handlers.map(h=>h[0].table);setTimeout(()=>cb&&cb('SUBSCRIBED'),5);return c}};return c},
    removeChannel(){}}
}};
})();
