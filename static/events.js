(() => {
 const el=id=>document.getElementById(id), tr=(he,en)=>uiLang==='he'?he:en;
 const add=(tag,id,parent)=>{
  const n=document.createElement(tag);n.id=id;parent.append(n);return n
 };
 add('style','mobileFix',document.head).textContent=`
 :root{color-scheme:only light}
 body{isolation:isolate;overflow-wrap:anywhere}
 #toast{z-index:99999;pointer-events:none;width:max-content;max-width:85vw;white-space:normal}
 #connectionNote:not(.hidden){position:fixed;top:auto;bottom:85px;inset-inline:12px;margin:auto;width:fit-content;z-index:100;padding:4px 10px;font-size:12px}
 #eventSetup textarea{min-height:130px}
 #eventSetup label{display:block;margin-block:12px}
 #awards p,#practice p{margin:8px 0}
 #practice{border:none;background:#fffcf8;color:#312740;border-radius:24px;width:min(92vw,480px);padding:22px}
 #practice::backdrop{background:#45277e47}
 #practice button:not(.primary),#eventSetup select{background:#efe7ff;color:#422576}
 #eventTitle{text-align:center;color:#6531aa}
 #replayBtn{font-size:21px}
 [dir=rtl] :is(#chatSheet,#finish,#sharedSetup,#game){direction:rtl;text-align:start}
 [dir=rtl] #chatMessages{direction:rtl}
 #game.loadingRoom>:not(#roomLoading):not(#connectionNote),#game:not(.loadingRoom) #roomLoading{display:none!important}
 #roomLoading,#roomFacts,#shareFeedback:not(:empty){text-align:center;padding:12px;color:#52269c;background:#f5efff;border-radius:15px;font-weight:700}
 #inviteCard #shareFeedback:not(:empty){color:#194d34;background:#e4f8eb;border:1px solid #87ca9f;font-size:17px;margin:8px 0;line-height:1.5;scroll-margin-block:12px}
 #inviteCard .inviteFallback a{background:#126443;color:white;font-weight:700;justify-content:center;flex:1 1 auto;min-height:46px;border-radius:14px}
 #inviteCard .inviteFallback button{width:auto;flex:0 1 auto;margin:0}
 #inviteCard .inviteFallback input{min-width:0}
 #vibe,#inviteCard p,#homeSub,#homeHow,#introFacts{line-height:1.55;text-wrap:balance}
 @media(max-width:480px){#vibe,#inviteCard p{font-size:clamp(14px,3.85vw,16px)}#inviteCard{padding-inline:14px}}
 #manualCode{font:800 1.35rem monospace;letter-spacing:.09em}
 #roomDuration{font-size:.9rem;margin-block-start:4px}
 #roomLoading:before{content:'';display:inline-block;width:1em;height:1em;border:3px solid #d1c4ee;border-top-color:#6031b9;border-radius:50%;animation:mipoLoad .85s linear infinite;margin-inline-end:.6em}
 @keyframes mipoLoad{to{transform:rotate(360deg)}}
 @media(max-width:640px){
 html body main,body main :is(section,div,button,h1,h2,h3,p,select,summary,details,fieldset,label){min-width:0;max-width:100%;box-sizing:border-box;overflow-wrap:anywhere;white-space:normal}
 html body main{width:100%;margin-inline:auto;padding-inline:12px}
 html body main .topbar{display:flex!important;flex-wrap:nowrap!important;gap:6px;align-items:center}
 body main .topbar .brand{flex:1 1 72px!important;min-width:0}
 html body main .topbar #globalNewGameBtn{flex:0 1 84px!important;font-size:11px!important;line-height:1.2}
 html body main .topbar .soundToggle{flex:0 0 34px!important;width:34px!important}
 body main .topbar #languageSelect{flex:0 0 92px!important;width:92px!important;max-width:36vw;font-size:13px!important;padding:2px!important}
 html body main #home{padding-inline:6px!important}
 html body main #homeTitle{width:100%;font-size:clamp(24px,7vw,32px);line-height:1.28;white-space:normal;overflow:visible;padding:5px 8px;margin-inline:0;letter-spacing:normal}
 html body #scoreDock,html body #gameChat,html body #chatFab,html body #scoreDock .nextDock{position:relative!important;inset:auto!important;transform:none!important;box-sizing:border-box;max-width:100%;margin:8px auto}
 html body #scoreDock{width:100%;padding:8px}
 html body #gameChat{width:fit-content;order:10}
 html body.hasScoreDock main{padding-bottom:16px}
 html body .topbar .soundToggle{position:static!important;inset:auto!important}
 html body main .topbar{padding-inline:0!important;gap:4px}
 html body .topbar .brand .brandLogo{object-fit:contain}
 html body #finish #finalPodium{order:1}
 html body #finish #awards{order:3}
 html body #finish>*{flex-shrink:0}
 html body #game #finish{padding-top:max(20px,env(safe-area-inset-top))}
 html body #finish #finishTitle{line-height:1.25}

 html body #gameChat #chatFab{display:flex;position:relative!important;inset:auto!important;z-index:auto;align-items:center;justify-content:center;box-shadow:none;margin:0}
 html body #gameChat{padding:8px;clear:both;margin:12px auto;flex:none}
 html body #gameChat #chatFabLabel{display:inline}
 html body #gameChat #chatUnread{position:static;margin:0}
 #home :is(h1,h2,p,button),#game :is(h2,h3,p,button,.question),#homeHow span{text-wrap:balance}
 #homeHow span{display:block;line-height:1.55}
 #introFacts{white-space:pre-line!important;text-wrap:balance!important} #homeHow b{display:block;margin-bottom:4px}
 html body #scoreDock .nextDock{width:100%}
 html body #scoreDock .nextDock.hidden{display:none!important}
 html body #toast{position:fixed!important;inset:12px 0 auto!important;margin-inline:auto!important;transform:none!important}
 }
 @media(max-width:500px){
 html body{background:#faf6ef!important;color:#30283d}
 body :is(.card,.hero,.rulebox,.setup-note,.questionCard,#play,#finish,#sharedSetup,.chatSheet,.exampleCard,.generating,.modal){background:#fffdf9!important;color:#30283d!important;max-width:100%;box-sizing:border-box}
 body :is(.card,.hero,#game,#finish,#play)::before,body :is(.card,.hero,#game,#finish,#play)::after{pointer-events:none;z-index:-1}
 body :is(input,textarea,select){color:#30283d!important;background-color:white!important;max-width:100%}
 body :is(.howOverlay,.scoreOverlay,.exampleOverlay){backdrop-filter:none;background:#4c33654a}
 body .toast{box-sizing:border-box}
 }`;
 let logo='',processing=false,enableAI=false;
 const info=add('a','forEvents',el('home'));info.href='/events';info.hidden=crazygamesMode;
 info.style.cssText='text-align:center;margin:18px auto;color:#6731ae;font-weight:bold';
 const intro=add('p','introFacts',el('home'));el('createModeBtn').parentElement.before(intro);
 const demo=add('button','solo',el('home'));el('exampleRoundBtn').style.display='none';
 const dialog=add('dialog','practice',document.body);
 const eventForm=add('section','eventSetup',el('create'));el('createRoomBtn').before(eventForm);
 eventForm.hidden=!window.MIPO_CONFIG?.events||crazygamesMode;
 const title=add('h2','eventTitle',el('game'));el('game').prepend(title);
 const project=add('button','project',el('game'));title.after(project);project.hidden=true;
 function defaults(){
  if(el('quickDefaults')&&window.MIPO_CONFIG?.freePlay)
   el('quickDefaults').textContent=rounds+tr(' שאלות · 15 שניות לשאלה',' rounds · 15 seconds per question')
 }
 document.querySelectorAll('.lengths button').forEach(b=>b.addEventListener('click',defaults));
 function labels(){
  defaults();
  el('reveal').querySelector('.eyebrow').textContent=tr('חשיפת התשובה','REVEAL');
  el('finish').querySelector('.eyebrow').textContent=tr('תוצאות המשחק','CREW REVEAL');

  el('mipoLegal').innerHTML=uiLang==='he'?'<a href="/terms?lang=he" target="_blank" rel="noopener">תנאי שימוש</a> · <a href="/privacy?lang=he" target="_blank" rel="noopener">מדיניות פרטיות</a>':'<a href="/terms" target="_blank" rel="noopener">Terms</a> · <a href="/privacy" target="_blank" rel="noopener">Privacy</a>';
  intro.textContent=tr('2 עד 6 שחקנים · כ־10 עד 15 דקות\nמי מכיר את החבורה הכי טוב?\nבסוף מחכים לכם דירוג ותארים.','2–6 players · About 10–15 minutes for a standard game. Finish with a podium and a title for everyone.');
  demo.textContent=tr('לנסות לבד · 4 סיבובים','Try solo · 4 rounds');
  project.textContent=tr('פתיחת מסך למקרן','Open projector view');
  info.href='/events?lang='+(uiLang==='he'?'he':'en');
  info.textContent=tr('לחברות ואירועים ←','Companies & events →');
  if(eventForm.hidden)return;
  const values=[...eventForm.querySelectorAll('select,input:not([type=file]),textarea')].map(n=>n.value);
  eventForm.innerHTML='<label>'+tr('סוג משחק','Game type')+'<select id="eventKind">'+['','team','birthday','party','family'].map((v,i)=>'<option value="'+v+'">'+tr(['רגיל','חברה וגיבוש','יום הולדת','רווקים ורווקות','משפחה'],['Classic','Team building','Birthday','Bachelor / Bachelorette','Family'])[i]+'</option>').join('')+'</select></label><div id="eventFields"><label>'+tr('שם האירוע · עד 48 משתתפים','Event name · Up to 48 players')+'<input id="eventName" maxlength="60"></label><label>'+tr('עד 10 שאלות ״מי הכי״, שאלה בכל שורה, עד 140 תווים','Up to 10 “Who is most likely” questions, one per line, 140 characters each')+'<textarea id="eventQuestions"></textarea></label></div>';
  eventForm.querySelectorAll('select,input:not([type=file]),textarea').forEach((n,i)=>n.value=values[i]||'');
  const label=add('label','',el('eventFields'));
  label.textContent=tr('לוגו לאירוע · אופציונלי','Event logo · optional');
  const upload=add('input','logoFile',label);upload.type='file';upload.accept='image/png,image/jpeg,image/webp';
  const preview=add('img','logoPreview',label);preview.width=90;preview.hidden=!logo;if(logo)preview.src=logo;
  upload.onchange=async()=>{
   logo='';preview.hidden=true;
   const file=upload.files[0];if(!file)return;
   processing=true;upload.disabled=true;
   try{
    if(file.size>6000000)throw Error();
    const pic=await createImageBitmap(file);
    const scale=Math.min(1,320/Math.max(pic.width,pic.height)),canvas=document.createElement('canvas');
    canvas.width=Math.max(1,Math.round(pic.width*scale));canvas.height=Math.max(1,Math.round(pic.height*scale));
    const ctx=canvas.getContext('2d');ctx.fillStyle='white';ctx.fillRect(0,0,canvas.width,canvas.height);
    ctx.drawImage(pic,0,0,canvas.width,canvas.height);pic.close();
    logo=canvas.toDataURL('image/jpeg',0.8);preview.src=logo;preview.hidden=false
   }catch{upload.value='';toast(tr('יש לבחור תמונה עד 6 מ״ב','Choose an image up to 6 MB'))}
   finally{processing=false;upload.disabled=false}
  };
  const ai=add('label','',el('eventFields'));
  const toggle=add('input','eventAI',ai);toggle.type='checkbox';toggle.style.width='auto';toggle.checked=enableAI;
  toggle.onchange=()=>enableAI=toggle.checked;
  ai.append(tr(' אווטאר AI אופציונלי בהסכמה לכל משתתף',' Optional AI avatar with each participant’s consent'));
  el('eventKind').onchange=()=>el('eventFields').hidden=!el('eventKind').value;el('eventKind').onchange()
 }
 labels();new MutationObserver(labels).observe(document.documentElement,{attributes:true,attributeFilter:['lang']});
 const create=window.createGame;
 window.createGame=function(){
  if(el('eventKind')?.value){
   if(processing)return toast(tr('הלוגו בטעינה','Loading logo'));
   const name=el('eventName').value.trim(),questions=lines();
   if(!name||questions.length>Math.min(10,rounds)||questions.some(q=>q.length>140))return toast(tr('נא למלא שם ולבדוק את מספר השאלות ואורכן','Check event name, question count and length'));
  }
  return create()
 };
 function lines(){return el('eventQuestions').value.split('\n').map(q=>q.trim()).filter(Boolean)}
 const request=window.req;
 window.req=function(path,b){
  if(path==='/api/create'&&el('eventKind')?.value)b={...b,event:{kind:el('eventKind').value,name:el('eventName').value.trim(),questions:lines(),logo,ai:enableAI}};
  return request(path,b)
 };
 if(!crazygamesMode){
  const status=add('div','shareFeedback',el('inviteCard'));
  status.setAttribute('role','status');
  const inviteButton=el('inviteCard').querySelector('button');
  inviteButton.after(status);
  status.setAttribute('aria-live','polite');
  const fallback=el('inviteCard').querySelector('.inviteFallback'),input=fallback.querySelector('input');
  function feedback(msg){
   status.textContent=msg;
   if(status.getBoundingClientRect().bottom>innerHeight||status.getBoundingClientRect().top<0)status.scrollIntoView({block:'nearest'})
  }
  async function copyInvite(){
   let copied=false;
   try{await navigator.clipboard.writeText(input.value);copied=true}
   catch{
    input.focus({preventScroll:true});input.select();input.setSelectionRange(0,input.value.length);
    try{copied=document.execCommand('copy')}catch{}
   }
   if(copied){
    input.blur();
    feedback(tr('הקישור הועתק','Link copied'));
    const wa=fallback.querySelector('a');
    if(wa.getBoundingClientRect().bottom>innerHeight)wa.scrollIntoView({block:'nearest'})
   }else{
    feedback(tr('הקישור מסומן להעתקה ידנית','Select and copy the link'));
    input.scrollIntoView({block:'nearest'})
   }
  }
  fallback.querySelector('button').onclick=copyInvite;
  window.share=async()=>{
   const url=location.origin+'/?code='+encodeURIComponent(s.code);
   const payload={title:'MIPO',text:copy.share_text||'Play MIPO',url};
   const whatsapp=fallback.querySelector('a');
   function options(){
    input.value=url;input.dir='ltr';
    whatsapp.href='https://wa.me/?text='+encodeURIComponent(payload.text+' '+url);
    whatsapp.textContent=tr('שיתוף בוואטסאפ','Share on WhatsApp');
    fallback.querySelector('button').textContent=tr('העתקה','Copy');
    fallback.classList.remove('hidden')
   }
   if(navigator.share)try{
    if(navigator.canShare&&!navigator.canShare(payload))throw Error('unsupported');
    feedback(tr('פתיחת שיתוף…','Opening share…'));
    await navigator.share(payload);
    return feedback(tr('השיתוף הושלם','Shared'))
   }catch(e){
    if(e.name==='AbortError'){
     options();feedback(tr('השיתוף בוטל. אפשר לשתף בוואטסאפ או להעתיק את הקישור','Sharing canceled. Use WhatsApp or copy the link'));
     return
    }
   }
   options();
   feedback(tr('מעתיקים את הקישור…','Copying link…'));
   await copyInvite()
  };
  el('inviteCard').querySelector('button').onclick=window.share
 }
 function standings(players){
  const list=players.filter(p=>p.active!==false).sort((a,b)=>b.score-a.score);
  return list.map((p,i)=>{
   const rank=i+1;
   const award=rank===1?tr('אליפות החבורה','Crew champion'):tr(['מומחיות בהפתעות','חוש שישי','כוכב הרגע האחרון','אלוף הטוויסטים','מלך הדרמה'][i%5],['Wildcard','Sixth sense','Last-minute legend','Twist master','Drama royalty'][i%5]);
   return (rank===1?'🏆 ':'')+tr('מקום '+rank+' · ',rank+'. ')+p.name+' · '+p.score+' — '+award
  })
 }
 demo.onclick=()=>{
  let round=0;let began;
  const people=[tr('אני','You'),tr('נועה','Mia'),tr('דן','Dan')].map(name=>({name,score:0,elapsed:0}));
  const cards=tr([['מה הכי מפחיד את נועה?','עכבישים','טיסות','קריוקי'],['מה דן יביא לאי בודד?','גיטרה','מטען','ערסל'],['מה ההזמנה הקבועה שלך?','פיצה','סושי','המבורגר'],['מה נועה עושה כשיש פקק?','שרה','מתקשרת לחבר','מחפשת קיצור']], [['What scares Mia most?','Spiders','Flying','Karaoke'],['What would Dan bring to a desert island?','Guitar','Charger','Hammock'],['Your go-to order?','Pizza','Sushi','Burger'],['What does Mia do in traffic?','Sing','Call a friend','Find a shortcut']]);
  function draw(){
   dialog.innerHTML='<button class="mini" aria-label="Close">×</button><p>'+tr('הדגמה עם שחקנים מדומים','Demo with simulated players')+'</p>';
   dialog.querySelector('button').onclick=()=>dialog.close();
   if(round===4){
    add('h2','demoEnd',dialog).textContent=tr('דירוג סופי','Final scores');
    standings(people.slice().sort((a,b)=>a.elapsed-b.elapsed)).forEach(line=>add('p','',dialog).textContent=line);
    const again=add('button','again',dialog);again.textContent=tr('שחק שוב','Play again');again.onclick=()=>{dialog.close();demo.click()};
    if(!crazygamesMode){
     const send=add('button','demoShare',dialog);send.textContent=tr('שיתוף הדגמה בוואטסאפ','Share demo on WhatsApp');
     send.onclick=()=>window.open('https://wa.me/?text='+encodeURIComponent('MIPO · '+tr('הדגמה','Demo')+'\n'+Array.from(dialog.querySelectorAll('h2 ~ p'),m=>m.textContent).join('\n')+'\n'+location.origin+'/?new=1'),'_blank','noopener')
    }
    const b=add('button','demoStart',dialog);b.className='primary';b.textContent=tr('יצירת משחק עם חברים','Host a game');b.onclick=()=>{dialog.close();mode('create')};return
   }
   began=performance.now();
   const [q,...opts]=cards[round],subject=[1,2,0,1][round];
   add('h2','',dialog).textContent=(round+1)+tr(' מתוך 4 · ','/4 · ')+q;
   add('p','',dialog).textContent=subject?tr('מה התשובה הסודית?','Guess the secret answer'):tr('בחרו תשובה סודית','Choose your secret answer');
   const box=add('div','demoOptions',dialog);
   opts.forEach((o,i)=>{
    const b=add('button','',box);b.textContent=o;b.onclick=()=>{
     people.forEach((p,j)=>p.elapsed+=j?3800+j*700:performance.now()-began);

     const answer=subject?[2,0,0,1][round]:i;
     box.textContent=tr('התשובה של ','Answer from ')+people[subject].name+' — '+opts[answer];
     people.forEach((p,j)=>{
      if(subject===j)return;
      const guess=j===0?i:(round+j)%3;
      if(guess===answer)p.score++;
      add('p','',box).textContent=p.name+' · '+opts[guess]+(guess===answer?' ✅ +1':' ✗')
     });
     const next=add('button','demoNext',box);next.className='primary';next.textContent=round===3?tr('לתוצאות','Results'):tr('הבא','Next');next.onclick=()=>{round++;draw()}
    }
   })
  }
  draw();dialog.showModal()
 };
 const brand=add('img','eventBrand',el('game'));title.before(brand);brand.hidden=true;
 brand.style.cssText='max-height:90px;max-width:70%;margin:auto';
 const panel=add('div','controls',el('game'));project.after(panel);
 add('style','eventStyle',document.head).textContent='body.onBreak :is(#choices,#customAnswer,#next,#skip){display:none!important} #controls{display:flex;flex-wrap:wrap;gap:6px;margin-block:8px} #controls button{flex:1 1 90px;padding:10px} #controls strong{width:100%;text-align:center;color:#6235ac} #forEvents:not([hidden]),#eventBrand:not([hidden]){display:block} #finalPodium[hidden]{display:none!important}';
 function controls(root,d){
  root.replaceChildren();if(!d.event_name||d.status!=='playing')return;
  if(d.paused)add('strong','',root).textContent=tr('⏸ הפסקה · ממתינים למנחה','⏸ Paused by host');
  if(!d.is_host)return;
  function button(action,label,confirmText){
   const b=add('button','ev-'+action,root);b.textContent=label;
   if(root!==panel)b.style.cssText='font:600 20px system-ui;color:white;background:#6333ba;border:none;border-radius:12px;padding:12px 22px;margin:8px;cursor:pointer';
   b.onclick=async()=>{
    if(confirmText&&!root.ownerDocument.defaultView.confirm(confirmText))return;
    if(d.code!==s.code)return;
    b.disabled=true;
    try{await req('/api/'+s.code+'/'+action,{host:s.host,round:d.round,image_run:d.image_run})}
    catch{toast(copy.retry)}
    finally{stateSig='';await load();b.disabled=false}
   }
  }
  if(!d.reveal)button(d.paused?'resume':'pause',d.paused?tr('המשך','Resume'):tr('השהה','Pause'));
  if(!d.paused)button(d.reveal?'next':'skip',tr('הבא','Next'),!d.reveal&&tr('לדלג על השאלה לפני שכולם ענו?','Skip before everyone answers?'));
  button('end-event',tr('סיום אירוע','End event'),tr('לסיים עכשיו עם הניקוד הנוכחי?','Finish now with the current scores?'))
 }
 let screenWindow;
 function display(d){
  if(!screenWindow||screenWindow.closed)return;
  const doc=screenWindow.document;
  doc.documentElement.dir=document.documentElement.dir;
  doc.body.style.cssText='font: bold clamp(26px,3vw,60px) system-ui;text-align:center;color:#45227e;background:#fcf8ff;white-space:pre-line;overflow-wrap:anywhere';
  doc.body.textContent='MIPO · '+d.event_name+' · '+d.code;
  if(d.event_logo){const mark=add('img','mark',doc.body);mark.src=location.origin+d.event_logo;mark.style.cssText='display:block;margin:auto;max-height:10vh;max-width:40vw'}
  if(d.status==='lobby'){
   const qr=add('img','qr',doc.body);qr.src=location.origin+'/event-qr/'+encodeURIComponent(d.code);qr.alt=tr('סרקו להצטרפות','Scan to join');qr.style.cssText='display:block;margin:auto;width:min(40vh,70vw)';
  }
  controls(add('div','hostControls',doc.body),d);
  const line=doc.createElement('h2');
  line.style.cssText='font-size:1em;margin:2vh';
  const playing=d.status==='playing';
  line.textContent=playing?(d.round+1)+tr(' מתוך ',' / ')+d.total+' · '+d.subject.name+' · '+d.question:
    d.status==='finished'?tr('תוצאות','Results'):tr('מחכים לשחקנים','Waiting for players');
  doc.body.append(line);
  if(playing&&d.reveal)doc.body.append(doc.createTextNode(d.answer||'⏱'));
  const grid=doc.createElement('div');
  grid.style.cssText='display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:1vh;font-size:clamp(16px,1.6vw,36px)';
  const items=playing&&!d.reveal?d.options:d.status==='lobby'?d.players.map(p=>p.name):standings(d.players);
  if(items.length>24)grid.style.cssText='display:grid;grid-template-columns:repeat(6,minmax(0,1fr));gap:.5vh;font-size:clamp(14px,1.28vw,30px)';
  for(const item of items){
   const cell=doc.createElement('div');cell.style.cssText='background:#ede4ff;padding:1vh;border-radius:12px';cell.textContent=item;grid.append(cell)
  }
  doc.body.append(grid);
  if(playing&&!d.reveal){
   const scores=add('div','liveScores',doc.body);scores.style.cssText='margin-top:2vh;color:#543b75;font-size:clamp(16px,1.5vw,30px)';
   scores.textContent=tr('ניקוד חי','Live scores')+' · '+d.players.filter(p=>p.active).sort((a,b)=>b.score-a.score).map(p=>p.name+' '+p.score).join('  |  ')
  }
 }
 project.onclick=()=>{screenWindow=window.open('','_blank');if(screenWindow)display(window.lastState);else toast(tr('יש לאפשר חלונות קופצים','Allow pop-ups'))};
 const awards=add('section','awards',el('finish'));el('finishTitle').after(awards);
 const soloLobby=add('section','soloLobby',el('game'));
 el('inviteCard').after(soloLobby);
 soloLobby.hidden=true;
 const details=add('div','roomFacts',el('inviteCard'));
 el('inviteCard').querySelector('b').after(details);
 function lobbyHelp(d){
  if(d.status==='lobby'){
   if(d.is_host&&window.MIPO_CONFIG?.freePlay)el('quickDefaults').textContent=d.total+tr(' שאלות · 15 שניות לשאלה',' rounds · 15 seconds per question');
   if(details.dataset.room!==d.code&&el('shareFeedback'))el('shareFeedback').textContent='';
   details.dataset.room=d.code;
   details.replaceChildren(tr('קוד חדר ','Room code '));
   const code=add('bdi','manualCode',details);code.dir='ltr';code.textContent=d.code;
   add('div','roomDuration',details).textContent=d.total+tr(' שאלות · 15 שניות לשאלה',' rounds · 15 seconds per question')
  }
  soloLobby.hidden=!(d.status==='lobby'&&d.is_host&&d.players.filter(p=>p.active).length===1);
  if(soloLobby.hidden)return;
  soloLobby.replaceChildren();
  add('p','waitReason',soloLobby).textContent=tr('ממתינים לעוד שחקן אחד לפחות. אפשר לשלוח הזמנה לחברים.','Waiting for at least one more player. Share your invitation.');
  if(el('start')){el('start').disabled=true;el('start').setAttribute('aria-describedby','waitReason')}
  if(crazygamesMode||!window.MIPO_CONFIG?.freePlay)return;
  const reason=add('button','waitingStart',soloLobby);
  reason.textContent=tr('התחלה · נדרשים שני שחקנים','Start · needs two players');reason.disabled=true;
  reason.setAttribute('aria-describedby','waitReason');
  if(el('start'))el('start').hidden=true;
  const bots=add('button','bots',soloLobby);
  bots.textContent=tr('🤖 הוספת שני בוטים והתחלת משחק','🤖 Add two bots and start');
  bots.onclick=async()=>{
   bots.disabled=true;
   try{
    await req('/api/'+s.code+'/bots',{host:s.host});
    await start()
   }catch{bots.disabled=false;toast(copy.retry);await load()}
  }
 }
 if(el('scoreDock'))el('play').after(el('scoreDock'));
 if(el('gameChat'))el('game').append(el('gameChat'));
 // Keep a stable reference when rebuilding awards after a reconnect or score update.
 const replay=el('replayBtn');
 const render=window.render;
 window.render=function(d){
  render(d);lobbyHelp(d);
  if(uiLang==='he'){
   const vibe=el('vibe');
   vibe.textContent=vibe.textContent.split(' · ').map(t=>t.replaceAll(' ','\u00a0')).join(' · ')
  }
  const chat=el('gameChat'),parent=el(d.status==='finished'?'finish':'game');
  if(chat&&chat.parentNode!==parent)parent.append(chat);
  brand.hidden=!d.event_logo;if(d.event_logo&&brand.getAttribute('src')!==d.event_logo)brand.src=d.event_logo;
  document.body.classList.toggle('onBreak',!!d.paused);controls(panel,d);
  title.textContent=d.event_name||'';title.hidden=!d.event_name;
  project.hidden=!(d.event_name&&d.is_host);
  if(project.hidden&&screenWindow){screenWindow.close();screenWindow=null}
  if(!project.hidden)try{display(d)}catch{screenWindow=null}
  if(d.status!=='finished')return;
  const lines=standings(d.players);awards.replaceChildren();
  if(d.speed_ranked&&d.players.filter(x=>d.players[0].score===x.score).length>1)
   add('small','tieNote',awards).textContent=tr('שוויון בנקודות הוכרע לפי מהירות התשובות. בשוויון מוחלט קובע סדר ההצטרפות.','Ties use response speed, then join order.');
  if(d.is_host&&replay)awards.append(replay);
  lines.forEach(line=>add('p','',awards).textContent=line);
  if(!crazygamesMode){
   const b=add('button','sendResults',awards);b.textContent=tr('שיתוף התוצאות בוואטסאפ','Share results on WhatsApp');
   b.onclick=()=>window.open('https://wa.me/?text='+encodeURIComponent(['MIPO',d.event_name,...lines,location.origin+'/?new=1'].join('\n')),'_blank','noopener')
  }
 }
 if(window.lastState)window.render(window.lastState)
})();
