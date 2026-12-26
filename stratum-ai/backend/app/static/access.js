'use strict';
const Access=(()=>{
 let options={},create=false,recovery=false,pending=null,timer;
 function field(name,visible){
   $(name+'-field').hidden=!visible;
   $('auth-'+name).disabled=!visible
 }
 function showPassword(show){
   $('auth-password').type=show?'text':'password';
   text('pass-show',show?'Hide':'Show');
   $('pass-show').setAttribute('aria-label',show?'Hide password':'Show password')
 }
 function render(){
   clearInterval(timer);
   const verify=!!pending,phone=pending?.step==='phone';
   const unavailable=(create||recovery)&&!options.email;
   $('auth-forgot').hidden=create||verify||recovery;
   text('password-caption',recovery?'New password':'Password');
   field('email',!verify);field('password',recovery?verify:!verify);field('code',verify);
   field('phone',create&&!verify&&options.phone);
   $('auth-code').value='';$('auth-password').value='';showPassword(false);
   $('auth-password').autocomplete=create||recovery?'new-password':'current-password';
   $('auth-password').minLength=create||recovery?12:1;
   $('password-hint').hidden=recovery?!verify:verify||!create;
   $('code-actions').hidden=!verify&&!recovery;$('code-resend').hidden=!verify;$('auth-switch').hidden=verify||recovery;
   $('auth-submit').disabled=unavailable;
   $('delivery-status').hidden=!unavailable;
   text('delivery-status',unavailable?'Email verification needs a sender. Run SETUP_LOGIN.bat on Windows or contact the administrator.':'');
   text('auth-switch-copy',create?'Already registered?':'New to STRATUM?');
   text('auth-toggle',create?'Sign in':'Create an account');
   text('auth-error','');
   text('auth-title',verify?(phone?'Check your phone':'Check your email'):create?'Create your account':'Welcome back');
   text('auth-subtitle',verify?'Enter the six-digit code sent to '+(phone?pending.phone:pending.target)+'.':create?'Verify your email once. Next time, use your password.':'Sign in with your email and password.');
   text('auth-submit',verify?(phone?'Continue to email':'Verify and continue'):create?'Send verification code':'Sign in');
   if(recovery){
     text('auth-title',verify?'Set a new password':'Reset your password');
     text('auth-subtitle',verify?'If this email is verified, a code is on its way. Resetting signs you out on all devices.':'Enter your account email to request a six-digit code.');
     text('auth-submit',verify?'Reset password':'Send reset code');
   }
   if(!verify)return;
   $('auth-code').focus();
   const until=Date.now()+60000;
   function tick(){
     const seconds=Math.max(0,Math.ceil((until-Date.now())/1000));
     $('code-resend').disabled=seconds>0;
     text('code-resend',seconds?'Resend in '+seconds+'s':'Resend code');
     if(!seconds)clearInterval(timer)
   }
   tick();timer=setInterval(tick,1000)
 }
 async function submit(resend){
   const form=$('auth-form');
   if(form.inert||$('auth-submit').disabled)return;
   const email=$('auth-email').value.trim();
   const path=recovery?(pending&&!resend?'reset':'forgot'):resend?'resend':pending?'verify':create?'register':'login';
   const body=recovery?(path==='forgot'?{email}:{email,challenge:pending.challenge,code:$('auth-code').value,password:$('auth-password').value}):pending?{...pending,...(resend?{}:{code:$('auth-code').value})}:
     {email,password:$('auth-password').value,...(create&&options.phone?{phone:$('auth-phone').value.trim()}:{})};
   form.inert=$('code-actions').inert=$('auth-switch').inert=true;
   form.setAttribute('aria-busy','true');text('auth-error','');
   try{
     const response=await fetch('/api/v1/auth/'+path,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(body)});
     const data=await response.json();
     if(!response.ok)throw Error(typeof data.detail==='string'?data.detail:'Check your details and try again.');
     if(data.reset){
       recovery=false;pending=null;render();
       text('auth-subtitle','Password updated. Sign in with your new password.');
       $('auth-password').focus();return
     }
     if(data.authenticated){location.reload();return}
     if(!data.challenge)throw Error('Please try again.');
     pending={target:email,challenge:data.challenge,step:data.step||'email',phone:data.phone||''};
     render()
   }catch(error){text('auth-error',error.message)}
   finally{
     form.inert=$('code-actions').inert=$('auth-switch').inert=false;
     form.removeAttribute('aria-busy');
     if(!pending&&!$('auth-error').textContent&&!recovery)$('auth-password').focus();
     if(pending){$('auth-code').focus();$('auth-code').select()}
   }
 }
 $('pass-show').onclick=()=>showPassword($('auth-password').type==='password');
 $('auth-toggle').onclick=()=>{create=!create;render();$('auth-email').focus()};
 $('auth-forgot').onclick=()=>{recovery=true;render();$('auth-email').focus()};
 $('code-back').onclick=()=>{if(!pending)recovery=false;pending=null;render();$('auth-email').focus()};
 $('code-resend').onclick=()=>submit(true);
 $('auth-form').onsubmit=e=>{e.preventDefault();return submit(false)};
 return {configure(mode){options=mode;render()}}
})();
