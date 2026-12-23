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
 @media(max-width:500px){
 html body{background:#faf6ef!important;color:#30283d}
 body :is(.card,.hero,.rulebox,.setup-note,.questionCard,#play,#finish,#sharedSetup,.chatSheet,.exampleCard,.generating,.modal){background:#fffdf9!important;color:#30283d!important;max-width:100%;box-sizing:border-box}
 body :is(.card,.hero,#game,#finish,#play)::before,body :is(.card,.hero,#game,#finish,#play)::after{pointer-events:none;z-index:-1}
 body :is(input,textarea,select){color:#30283d!important;background-color:white!important;max-width:100%}
 body :is(.howOverlay,.scoreOverlay,.exampleOverlay){backdrop-filter:none;background:#4c33654a}
 body .toast{box-sizing:border-box}
 }`;
 const intro=add('p','introFacts',el('home'));el('createModeBtn').parentElement.before(intro);
 const demo=add('button','solo',el('home'));el('exampleRoundBtn').style.display='none';
 const dialog=add('dialog','practice',document.body);
 const eventForm=add('section','eventSetup',el('create'));el('createRoomBtn').before(eventForm);
 eventForm.hidden=!window.MIPO_CONFIG?.events||crazygamesMode;
 const title=add('h2','eventTitle',el('game'));el('game').prepend(title);
 const project=add('button','project',el('game'));title.after(project);project.hidden=true;
 function labels(){
  el('mipoLegal').innerHTML=uiLang==='he'?'<a href="/terms" target="_blank" rel="noopener">תנאי שימוש</a> · <a href="/privacy" target="_blank" rel="noopener">מדיניות פרטיות</a>':'<a href="/terms" target="_blank" rel="noopener">Terms</a> · <a href="/privacy" target="_blank" rel="noopener">Privacy</a>';
  intro.textContent=tr('2–6 שחקנים · כ־10–15 דקות ל־18 שאלות. בסוף מגלים מי מכיר את החבורה הכי טוב, עם דירוג ותארים.','2–6 players · About 10–15 minutes for 18 rounds. Finish with a podium and a title for everyone.');
  demo.textContent=tr('לנסות לבד · 4 סיבובים','Try solo · 4 rounds');
  project.textContent=tr('פתיחת מסך למקרן','Open projector view');
  if(eventForm.hidden)return;
  const values=[...eventForm.querySelectorAll('select,input,textarea')].map(n=>n.value);
  eventForm.innerHTML='<label>'+tr('סוג משחק','Game type')+'<select id="eventKind">'+['','team','birthday','party','family'].map((v,i)=>'<option value="'+v+'">'+tr(['רגיל','חברה וגיבוש','יום הולדת','רווקים ורווקות','משפחה'],['Classic','Team building','Birthday','Bachelor / Bachelorette','Family'])[i]+'</option>').join('')+'</select></label><div id="eventFields"><label>'+tr('שם האירוע · עד 24 משתתפים','Event name · Up to 24 players')+'<input id="eventName" maxlength="60"></label><label>'+tr('עד 10 שאלות ״מי הכי״, שאלה בכל שורה, עד 140 תווים','Up to 10 “Who is most likely” questions, one per line, 140 characters each')+'<textarea id="eventQuestions"></textarea></label></div>';
  eventForm.querySelectorAll('select,input,textarea').forEach((n,i)=>n.value=values[i]||'');
  el('eventKind').onchange=()=>el('eventFields').hidden=!el('eventKind').value;el('eventKind').onchange()
 }
 labels();new MutationObserver(labels).observe(document.documentElement,{attributes:true,attributeFilter:['lang']});
 const create=window.createGame;
 window.createGame=function(){
  if(el('eventKind')?.value){
   const name=el('eventName').value.trim(),questions=lines();
   if(!name||questions.length>Math.min(10,rounds)||questions.some(q=>q.length>140))return toast(tr('נא למלא שם ולבדוק את מספר השאלות ואורכן','Check event name, question count and length'));
  }
  return create()
 };
 function lines(){return el('eventQuestions').value.split('\n').map(q=>q.trim()).filter(Boolean)}
 const request=window.req;
 window.req=function(path,b){
  if(path==='/api/create'&&el('eventKind')?.value)b={...b,event:{kind:el('eventKind').value,name:el('eventName').value.trim(),questions:lines()}};
  return request(path,b)
 };
 if(!crazygamesMode){
  window.share=async()=>{
   const url=location.origin+'/?code='+encodeURIComponent(s.code);
   if(navigator.share)try{
    await navigator.share({title:'MIPO',text:copy.share_text||'Play MIPO',url});
    return toast(tr('השיתוף הושלם','Shared'))
   }catch(e){if(e.name==='AbortError')return}
   try{await navigator.clipboard.writeText(url);toast(tr('הקישור הועתק','Link copied'))}
   catch{prompt(tr('העתקת קישור','Copy link'),url)}
  };
  el('inviteCard').querySelector('button').onclick=window.share
 }
 function standings(players){
  const list=players.filter(p=>p.active!==false).sort((a,b)=>b.score-a.score);
  return list.map((p,i)=>{
   const rank=[...new Set(list.map(x=>x.score))].indexOf(p.score)+1;
   const award=rank===1?tr('אליפות החבורה','Crew champion'):tr(['מומחיות בהפתעות','חוש שישי','כוכב הרגע האחרון','אלוף הטוויסטים','מלך הדרמה'][i%5],['Wildcard','Sixth sense','Last-minute legend','Twist master','Drama royalty'][i%5]);
   return (rank===1?'🏆 ':'')+rank+'. '+p.name+' · '+p.score+' — '+award
  })
 }
 demo.onclick=()=>{
  let round=0;
  const people=[tr('אני','You'),tr('נועה','Mia'),tr('דן','Dan')].map(name=>({name,score:0}));
  const cards=tr([['מה הכי מפחיד את נועה?','עכבישים','טיסות','קריוקי'],['מה דן יביא לאי בודד?','גיטרה','מטען','ערסל'],['מה ההזמנה הקבועה שלך?','פיצה','סושי','המבורגר'],['מה נועה עושה כשיש פקק?','שרה','מתקשרת לחבר','מחפשת קיצור']], [['What scares Mia most?','Spiders','Flying','Karaoke'],['What would Dan bring to a desert island?','Guitar','Charger','Hammock'],['Your go-to order?','Pizza','Sushi','Burger'],['What does Mia do in traffic?','Sing','Call a friend','Find a shortcut']]);
  function draw(){
   dialog.innerHTML='<button class="mini" aria-label="Close">×</button><p>'+tr('הדגמה עם שחקנים מדומים','Demo with simulated players')+'</p>';
   dialog.querySelector('button').onclick=()=>dialog.close();
   if(round===4){
    add('h2','demoEnd',dialog).textContent=tr('דירוג סופי','Final scores');
    standings(people).forEach(line=>add('p','',dialog).textContent=line);
    const b=add('button','demoStart',dialog);b.className='primary';b.textContent=tr('יצירת משחק עם חברים','Host a game');b.onclick=()=>{dialog.close();mode('create')};return
   }
   const [q,...opts]=cards[round],subject=[1,2,0,1][round];
   add('h2','',dialog).textContent=(round+1)+'/4 · '+q;
   add('p','',dialog).textContent=subject?tr('מה התשובה הסודית?','Guess the secret answer'):tr('בחרו תשובה סודית','Choose your secret answer');
   const box=add('div','demoOptions',dialog);
   opts.forEach((o,i)=>{
    const b=add('button','',box);b.textContent=o;b.onclick=()=>{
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
 let screenWindow;
 function display(d){
  if(!screenWindow||screenWindow.closed)return;
  const doc=screenWindow.document;
  doc.documentElement.dir=document.documentElement.dir;
  doc.body.style.cssText='font: bold clamp(26px,3vw,60px) system-ui;text-align:center;color:#45227e;background:#fcf8ff;white-space:pre-line;overflow-wrap:anywhere';
  doc.body.textContent='MIPO · '+d.event_name+' · '+d.code;
  const line=doc.createElement('h2');
  line.style.cssText='font-size:1em;margin:2vh';
  const playing=d.status==='playing';
  line.textContent=playing?(d.round+1)+' / '+d.total+' · '+d.subject.name+' · '+d.question:
    d.status==='finished'?tr('תוצאות','Results'):tr('מחכים לשחקנים','Waiting for players');
  doc.body.append(line);
  if(playing&&d.reveal)doc.body.append(doc.createTextNode(d.answer||'⏱'));
  const grid=doc.createElement('div');
  grid.style.cssText='display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:1vh;font-size:clamp(16px,1.6vw,36px)';
  const items=playing&&!d.reveal?d.options:d.status==='lobby'?d.players.map(p=>p.name):standings(d.players);
  for(const item of items){
   const cell=doc.createElement('div');cell.style.cssText='background:#ede4ff;padding:1vh;border-radius:12px';cell.textContent=item;grid.append(cell)
  }
  doc.body.append(grid)
 }
 project.onclick=()=>{screenWindow=window.open('','_blank');if(screenWindow)display(window.lastState);else toast(tr('יש לאפשר חלונות קופצים','Allow pop-ups'))};
 const awards=add('section','awards',el('finish'));el('finishTitle').after(awards);
 const render=window.render;
 window.render=function(d){
  render(d);
  title.textContent=d.event_name||'';title.hidden=!d.event_name;
  project.hidden=!(d.event_name&&d.is_host);
  if(!project.hidden)try{display(d)}catch{screenWindow=null}
  if(d.status!=='finished')return;
  const lines=standings(d.players);awards.replaceChildren();
  lines.forEach(line=>add('p','',awards).textContent=line);
  if(!crazygamesMode){
   const b=add('button','sendResults',awards);b.textContent=tr('שיתוף התוצאות בוואטסאפ','Share results on WhatsApp');
   b.onclick=()=>window.open('https://wa.me/?text='+encodeURIComponent(['MIPO',d.event_name,...lines,location.origin+'/?new=1'].join('\n')),'_blank','noopener')
  }
 }
 if(window.lastState)window.render(window.lastState)
})();
