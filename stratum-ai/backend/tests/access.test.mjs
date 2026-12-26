import {test} from 'node:test';
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import vm from 'node:vm';
const source=readFileSync(new URL('../app/static/access.js',import.meta.url),'utf8');
function screen(email=true){
  const fields=new Map(),calls=[];
  function $(id){
    if(!fields.has(id))fields.set(id,{value:'',setAttribute(){},removeAttribute(){},focus(){},select(){}});
    return fields.get(id)
  }
  const context=vm.createContext({$,email,clearInterval,setInterval:()=>1,text:(id,value)=>$(id).textContent=value,
    location:{reload:()=>calls.push('reload')},fetch:async(url,options)=>{
      calls.push([url.split('/').at(-1),JSON.parse(options.body)]);
      return {ok:true,json:async()=>({forgot:{challenge:'forgotten'},reset:{reset:true}})[url.split('/').at(-1)]??(url.endsWith('register')?{challenge:'challenge'}:{authenticated:true})}
    }});
  vm.runInContext(source+'\nAccess.configure({email})',context);
  return {$,calls,submit:()=>$('auth-form').onsubmit({preventDefault(){}})}
}
test('sign up requires a password, then a code',async()=>{
  const {$,calls,submit}=screen();
  $('auth-toggle').onclick();
  assert.equal($('auth-password').minLength,12);
  $('auth-email').value='test@example.invalid';$('auth-password').value='long-test-password';
  await submit();
  assert.equal(calls[0][0],'register');
  assert.equal($('auth-password').value,'');
  assert.equal($('auth-code').disabled,false);
  $('auth-code').value='123456';await submit();
  assert.equal(calls[1][0],'verify');assert.equal(calls[1][1].password,undefined);
  assert.equal(calls[2],'reload')
});
test('verified users sign in without email delivery',async()=>{
  const {$,calls,submit}=screen(false);
  assert.equal($('auth-submit').disabled,false);
  await submit();assert.equal(calls[0][0],'login');assert.equal(calls[1],'reload');
  $('auth-toggle').onclick();assert.equal($('auth-submit').disabled,true)
});
test('forgot, reset and return to normal login',async()=>{
  const {$,calls,submit}=screen();
  $('auth-email').value='test@example.invalid';
  $('auth-forgot').onclick();
  assert.equal($('auth-password').disabled,true);
  await submit();
  assert.deepEqual(calls[0],['forgot',{email:'test@example.invalid'}]);
  assert.equal($('auth-password').minLength,12);
  $('auth-code').value='012345';$('auth-password').value='replacement-password';
  await submit();
  assert.equal(calls[1][0],'reset');
  assert.equal(calls[1][1].challenge,'forgotten');
  assert.equal($('auth-password').value,'');
  assert.equal($('auth-submit').textContent,'Sign in');
  assert.equal($('auth-code').disabled,true)
});
