/* One shared server deadline; refreshing never resets the question. */
let roundClockEnd=0,roundClockRevealed=true,roundClockKey="",roundClockBeeps=new Set();
function renderRoundFeatures(d){
 renderFinalPodium(d);
 const clockKey=d.code+":"+d.image_run+":"+d.round;
 if(clockKey!==roundClockKey){roundClockKey=clockKey;roundClockBeeps.clear()}
 let bar=document.getElementById('roundClock');
 if(!bar){bar=document.createElement('div');bar.id='roundClock';bar.style.cssText='padding:12px;border-radius:16px;background:#eee5ff;color:#4b247d;font-weight:800;text-align:center;margin-bottom:12px';document.getElementById('questionCard').prepend(bar)}
 roundClockEnd=performance.now()+Math.max(0,((d.deadline||0)-(d.server_time||0))*1000);roundClockRevealed=d.paused||d.reveal||d.status!=='playing';
 bar.hidden=roundClockRevealed;bar.dataset.points=d.round_points||1;updateRoundClock();
 let picker=document.getElementById('avatarPicker');
 if(!picker){picker=document.createElement('section');picker.id='avatarPicker';picker.className='card';document.getElementById('profileDetails').before(picker)}
 picker.hidden=d.status!=='lobby'||!d.me;
 if(!picker.hidden){
  picker.innerHTML='<b>'+(uiLang==='he'?'בחרו אווטאר':'Choose your avatar')+'</b><div style="display:flex;flex-wrap:wrap;gap:8px;margin-top:10px"></div>';
  for(const avatar of d.avatar_choices||[]){const b=document.createElement('button');b.type='button';b.textContent=avatar;b.setAttribute('aria-label',avatar);b.setAttribute('aria-pressed',String(avatar===d.me.avatar));b.style.cssText='width:52px;height:52px;font-size:28px;padding:4px;margin:0;border:3px solid '+(avatar===d.me.avatar?'#7545da':'transparent');b.onclick=async()=>{picker.querySelectorAll('button').forEach(x=>x.disabled=true);try{await req('/api/'+s.code+'/profile',{token:s.token,avatar});stateSig='';await load()}catch(e){toast(copy.retry);picker.querySelectorAll('button').forEach(x=>x.disabled=false)}};picker.lastElementChild.appendChild(b)}
 }
 let badge=document.getElementById('subjectAvatar');if(!badge){badge=document.createElement('div');badge.id='subjectAvatar';badge.style.cssText='text-align:center;font-size:64px';document.getElementById('subjectPhoto').after(badge)}
 badge.hidden=d.status!=='playing'||!d.subject||!!d.subject.photo_url;badge.textContent=d.subject?.avatar||'😎';
}
function updateRoundClock(){
 const bar=document.getElementById('roundClock');if(!bar||roundClockRevealed)return;
 const secs=Math.max(0,Math.ceil((roundClockEnd-performance.now())/1000));const points=Number(bar.dataset.points);
 bar.style.fontSize=secs<=3?'56px':secs<=10?'40px':'20px';
 bar.style.background=secs<=3?'#ffe3e3':'#eee5ff';bar.style.color=secs<=3?'#a31832':'#4b247d';
 bar.style.lineHeight='1.2';bar.style.fontVariantNumeric='tabular-nums';
 bar.innerHTML=(points>1?'<span style="display:block;font-size:16px;margin-bottom:6px">'+(uiLang==='he'?'⭐ שאלת בונוס · 3 נקודות':'⭐ Bonus · 3 points')+'</span>':'')+'<span>⏱ '+secs+'</span><span style="font-size:16px;margin-inline-start:8px">'+(uiLang==='he'?'שניות':'seconds')+'</span>';
 if(secs>=1&&secs<=3&&!roundClockBeeps.has(secs)){
  roundClockBeeps.add(secs);window.dispatchEvent(new CustomEvent('mipo:countdown',{detail:{seconds:secs}}));
 }
 if(!secs)document.querySelectorAll('#choices button,#customAnswer button').forEach(b=>b.disabled=true);
}
setInterval(updateRoundClock,200);
function renderFinalPodium(d){
 let podium=document.getElementById('finalPodium');
 if(!podium){podium=document.createElement('section');podium.id='finalPodium';podium.setAttribute('aria-label',uiLang==='he'?'פודיום המנצחים':'Winners podium');document.getElementById('finishTitle').after(podium)}
 podium.style.display='none';podium.hidden=d.status!=='finished';if(podium.hidden)return;
 const players=d.players.filter(p=>p.active!==false&&p.active!==0).sort((a,b)=>b.score-a.score||(d.speed_ranked?0:a.id-b.id));
 const tiers=[];let lastScore=null,rank=0;
 players.forEach((p,i)=>{if(d.speed_ranked||p.score!==lastScore){rank=i+1;lastScore=p.score}if(rank<=3){let tier=tiers.find(t=>t.rank===rank);if(!tier){tier={rank,players:[]};tiers.push(tier)}tier.players.push(p)}});
 podium.style.cssText='display:flex;align-items:flex-end;justify-content:center;gap:8px;margin:24px 0;direction:ltr';
 if(d.status!=='finished')podium.style.display='none';
 const order={2:0,1:1,3:2};tiers.sort((a,b)=>order[a.rank]-order[b.rank]);
 podium.innerHTML=tiers.map(t=>'<div style="flex:1;min-width:0;text-align:center"><div style="font-size:30px">'+['','🥇','🥈','🥉'][t.rank]+'</div>'+t.players.map(p=>'<div style="margin:8px 0"><div style="font-size:40px">'+esc(p.avatar||'😎')+'</div><strong style="display:block;overflow-wrap:anywhere;color:#43216f">'+esc(p.name)+'</strong><span style="color:#43216f">'+p.score+' '+(uiLang==='he'?'נקודות':'pts')+'</span></div>').join('')+'<div style="height:'+({1:110,2:80,3:56}[t.rank])+'px;border-radius:14px 14px 0 0;background:'+({1:'#e8bd54',2:'#c1b9d2',3:'#c58e68'}[t.rank])+';color:#30213d;font-size:36px;font-weight:900;padding-top:12px">'+t.rank+'</div></div>').join('');
}
