(() => {
 if(!window.MIPO_CONFIG?.freePlay||crazygamesMode)return;
 const el=id=>document.getElementById(id);
 const t=(he,en)=>uiLang==='he'?he:en;
 const area=document.createElement('section');
 area.id='portraitPanel';area.className='card';area.hidden=true;
 el('photoToggle').before(area);
 area.innerHTML='<b></b><p></p><label><input type="checkbox" style="width:auto"> <span></span></label><input id="portraitFile" type="file" accept="image/jpeg,image/png,image/webp" disabled><div role="status"></div>';
 const check=area.querySelector('input'),file=el('portraitFile'),note=area.querySelector('div');
 let room='',busy=false;
 check.onchange=()=>file.disabled=!check.checked;
 file.onchange=async()=>{
  const src=file.files[0];if(!src||!check.checked||busy)return;
  const code=s.code,token=s.token;
  try{
   busy=file.disabled=check.disabled=true;
   note.textContent=t('מכינים את האווטאר… אפשר להתחיל לשחק','Preparing your avatar… You can start playing.');
   if(src.size>10000000)throw Error();
   const image=await createImageBitmap(src);
   const canvas=document.createElement('canvas');canvas.width=canvas.height=320;
   const ctx=canvas.getContext('2d'),side=Math.min(image.width,image.height);
   ctx.fillStyle='#fff';ctx.fillRect(0,0,320,320);
   ctx.drawImage(image,(image.width-side)/2,(image.height-side)/2,side,side,0,0,320,320);
   image.close();
   await req('/api/'+code+'/portrait',{token,consent:true,data_url:canvas.toDataURL('image/jpeg',0.84)});
   file.value='';stateSig='';await load()
  }catch{
   note.textContent=t('לא הצלחנו להכין את התמונה. אפשר להמשיך עם הדמות הצבעונית.','Using your colorful character instead.');
   check.disabled=false;file.disabled=!check.checked
  }finally{busy=false}
 };
 const render=window.render;
 window.render=function(d){
  render(d);
  area.hidden=!d.avatar_opt_in||!d.me||d.status!=='lobby';
  document.body.classList.toggle('portraitOnly',!!(d.avatar_opt_in&&d.event_name||d.avatar_state));
  if(area.hidden){file.value='';check.checked=false;file.disabled=true;return}
  if(room!==d.code){room=d.code;check.checked=false;file.disabled=true;check.disabled=false;note.textContent=''}
  area.querySelector('b').textContent=t('אווטאר AI מצילום · לבחירה','Optional AI photo avatar');
  area.querySelector('p').textContent=t('בחרו סלפי ממורכז. התמונה תעובד בשרת המשחק בלי ספק חיצוני. האווטאר גלוי בחדר ויימחק בסיום או אחרי שש שעות לכל היותר.','Use a centered selfie. Processing runs on the game server. The room can see the avatar until the game ends or six hours pass.');
  area.querySelector('span').textContent=t('זו תמונה שלי ואני מסכים/ה לעיבוד ולהצגה בחדר','This is my photo and I agree to processing and display in this room.');
  const state=d.avatar_state;
  file.hidden=check.parentElement.hidden=!!state;
  if(state)note.textContent=state==='pending'?t('בעיבוד · אפשר להתחיל לשחק','Processing · ready to play'):state==='fallback'?t('משחקים עם הדמות הצבעונית','Using your colorful character'):t('✓ האווטאר מוכן','✓ Avatar ready');
 };
 if(window.lastState)window.render(window.lastState)
})();
