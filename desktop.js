import {measure} from './speedcheck.mjs';
const $=id=>document.getElementById(id);
const token=document.querySelector('meta[name="linkcompare-token"]').content;
const storageKey='linkcompare-desktop-v2';
let records=[], active=null,current=null;
const number=(n,d=0)=>Number.isFinite(n)?Number(n).toFixed(d):'—';
const pct=n=>Number.isFinite(n)?number(n)+'%':'—';
const time=n=>Number.isFinite(n)?number(n,1)+' ms':'—';
function median(a){const b=a.filter(Number.isFinite).sort((x,y)=>x-y);if(!b.length)return null;return b.length%2?b[(b.length-1)/2]:(b[b.length/2-1]+b[b.length/2])/2}
function avg(a){const b=a.filter(Number.isFinite);return b.length?b.reduce((x,y)=>x+y,0)/b.length:null;}
function validReport(r){return r&&r.schema===1&&typeof r.label==='string'&&r.label.length<=80&&Array.isArray(r.targets)&&r.targets.length>=1&&r.targets.length<=10&&r.targets.every(t=>typeof t==='string'&&t.length<=500)&&Array.isArray(r.rows)&&r.rows.length<=1000&&r.rows.every(x=>x&&typeof x.target==='string')&&r.summary&&typeof r.summary==='object'&&typeof r.created_utc==='string'&&Number.isFinite(Date.parse(r.created_utc));}
try{const data=JSON.parse(localStorage.getItem(storageKey)||'[]');if(Array.isArray(data))records=data.filter(validReport).slice(0,30)}catch{}
function save(){try{localStorage.setItem(storageKey,JSON.stringify(records))}catch{say('Unable to save browser history; export the report instead.',true)}}
function say(s,error=false){$('status').textContent=s;$('status').classList.toggle('error',error)}
function text(tag,value,className){const el=document.createElement(tag);el.textContent=String(value);if(className)el.className=className;return el}
function value(r,key){return r?.throughput?.[key]??null;}
function details(r){return r.targets.map(t=>[t,r.summary[t]||{}]);}
function stats(r){if(!r)return {connect:null,reach:null};return {connect:median(r.rows.map(x=>x.connect_ms)),reach:100*r.rows.filter(x=>x.http_status!=null).length/Math.max(1,r.rows.length)}}
function show(r){
  current=r||null;$('current').textContent=r?.label||'No data yet';$('time').textContent=r?new Date(r.created_utc).toLocaleString(undefined,{dateStyle:'short',timeStyle:'short'}):'—';
  $('download').textContent=number(value(r,'download_mbps'),value(r,'download_mbps')<10?1:0);
  $('download-note').textContent=Number.isFinite(value(r,'bytes'))?number(value(r,'bytes')/1e6,1)+' MB · Cloudflare Edge':'Cloudflare Edge · optional';
  const s=stats(r);$('connect').textContent=number(s.connect,1);$('availability').textContent=number(s.reach);
  $('export').disabled=!r;
  $('details').replaceChildren();
  if(!r){const tr=document.createElement('tr');const td=text('td','Run a measurement to see per-site results.','empty');td.colSpan=5;tr.append(td);$('details').append(tr);}
  else for(const [target,s] of details(r)){const tr=document.createElement('tr');for(const v of [target,pct(s.http_response_pct)+' / '+pct(s.http_2xx_3xx_pct),time(s.median_dns_ms),time(s.median_connect_ms),time(s.median_response_ms)])tr.append(text('td',v));$('details').append(tr);}
  draw(r);
}
function draw(r){
  const svg=$('chart');svg.replaceChildren();
  const ns='http://www.w3.org/2000/svg';const make=(name,a,t)=>{const e=document.createElementNS(ns,name);for(const[k,v]of Object.entries(a))e.setAttribute(k,v);if(t!=null)e.textContent=t;return e};
  if(!r){svg.append(make('text',{x:310,y:85,'text-anchor':'middle'},'Waiting for measurement'));return;}
  const values=r.rows.map(x=>x.response_ms).filter(Number.isFinite),max=Math.max(50,Math.ceil(Math.max(0,...values)/50)*50);
  const xStart=50,xEnd=605,yStart=14,yEnd=144;const palette=['#125b53','#497bc6','#bd7a38','#805cbb','#377eaa'];
  for(let i=0;i<5;i++){const y=yStart+(yEnd-yStart)*i/4;svg.append(make('line',{x1:xStart,y1:y,x2:xEnd,y2:y,stroke:'#e0eaeb'}),make('text',{x:xStart-9,y:y+4,'text-anchor':'end'},Math.round(max*(1-i/4))))}
  r.targets.forEach((t,index)=>{
    const rows=r.rows.filter(x=>x.target===t);let points=[];const color=palette[index%palette.length];
    const flush=()=>{if(points.length>1)svg.append(make('polyline',{points:points.join(' '),fill:'none',stroke:color,'stroke-width':3,'stroke-linecap':'round','stroke-linejoin':'round'}));points=[]};
    rows.forEach((row,i)=>{const x=xStart+(xEnd-xStart)*i/Math.max(1,rows.length-1);if(Number.isFinite(row.response_ms)){const y=yEnd-row.response_ms/max*(yEnd-yStart);points.push(x+','+y);const c=make('circle',{cx:x,cy:y,r:4,fill:color});c.append(make('title',{},t+': '+time(row.response_ms)));svg.append(c);}else{flush();const c=make('circle',{cx:x,cy:yStart+r.targets.indexOf(t)*8,r:4,fill:'#c5524c'});c.append(make('title',{},t+': no HTTP response'));svg.append(c);}});flush();
  });$('timeline-note').textContent='Each website has its own colored line; red dots = no HTTP response. Timing shows time to headers after connecting.';
}
function refreshHistory(){
  const first=$('first'),second=$('second'),oldA=first.value,oldB=second.value;
  for(const select of [first,second]){select.replaceChildren();if(!records.length){select.append(new Option('No measurements',''));select.disabled=true;}else{select.disabled=false;records.forEach((r,i)=>select.append(new Option(r.label+' · '+new Date(r.created_utc).toLocaleTimeString(),String(i))));}}
  if(records.length){first.value=Number(oldA)<records.length&&oldA!==''?oldA:String(Math.min(1,records.length-1));second.value=Number(oldB)<records.length&&oldB!==''?oldB:'0';if(first.value===second.value&&records.length>1)first.value='1'}
  $('history').replaceChildren();if(!records.length){$('history').className='empty';$('history').textContent='No saved measurements.';}else{$('history').className='';records.slice(0,12).forEach((r,i)=>{const row=document.createElement('div');row.className='history-row';const label=document.createElement('div');label.append(text('strong',r.label),document.createElement('br'),text('small',new Date(r.created_utc).toLocaleString()));const speed=text('strong',Number.isFinite(value(r,'download_mbps'))?number(value(r,'download_mbps'),1)+' Mbps':'No speed');const view=text('button','View');view.type='button';view.onclick=()=>show(records[i]);row.append(label,speed,view);$('history').append(row)})}
  compare();
}
function compare(){
  const el=$('comparison');el.replaceChildren();const a=records[Number($('first').value)],b=records[Number($('second').value)];
  if(!a||!b||a===b){el.className='comparison empty';el.textContent='Select two different measurements.';$('compare-hint').textContent='';return;}
  el.className='comparison';const common=a.targets.filter(t=>b.targets.includes(t));const row=(name,av,bv)=>{const div=document.createElement('div');div.className='compare-row';div.append(text('span',name),text('strong',av),text('strong',bv));el.append(div);};
  row('Metric',a.label,b.label);
  row('Download Mbps',number(value(a,'download_mbps'),1),number(value(b,'download_mbps'),1));
  for(const t of common){const sa=a.summary[t]||{},sb=b.summary[t]||{};row(t+' · HTTP reachability',pct(sa.http_response_pct),pct(sb.http_response_pct));row(t+' · Connect',time(sa.median_connect_ms),time(sb.median_connect_ms));row(t+' · DNS',time(sa.median_dns_ms),time(sb.median_dns_ms));}
  const notices=[];if(!common.length)notices.push('No common targets; only download values can be compared.');if(a.throughput?.mode!==b.throughput?.mode)notices.push('Different speed modes; repeat under the same test settings.');if(a.settings?.samples!==b.settings?.samples)notices.push('Sample counts differ.');
  $('compare-hint').textContent=notices.join(' ')||'Lower connection and DNS times usually indicate faster responses. Higher throughput and HTTP reachability are generally better.';
}
function busy(value){for(const id of ['start','label','targets','samples','mode','clear','import'])$(id).disabled=value;$('progress').classList.toggle('hidden',!value);}
async function run(){
  if(active)return;const label=$('label').value.trim();const targets=$('targets').value.split(/\r?\n/).map(x=>x.trim()).filter(Boolean);const samples=Number($('samples').value),mode=$('mode').value;
  if(!label||targets.length<1||targets.length>3){say('Provide a connection name and 1–3 websites.',true);return;}
  const controller=new AbortController();active=controller;busy(true);$('progress').value=10;
  try{
    say('Probing DNS, connection and HTTP responses…');
    const response=await fetch('/api/probe',{method:'POST',headers:{'Content-Type':'application/json','X-LinkCompare-Token':token},body:JSON.stringify({label,targets,samples})});
    const report=await response.json();if(!response.ok)throw new Error(report.error||'Probe failed');if(!validReport(report))throw new Error('Invalid local report');
    show(report);$('progress').value=40;
    if(mode!=='none'){
      $('stop').classList.remove('hidden');say('Testing download throughput through Cloudflare…');
      try{report.throughput=await measure(mode,controller.signal,(p)=>{$('progress').value=40+Math.min(59,60*p.bytes/p.total);$('download').textContent=number(p.speed);$('download-note').textContent=number(p.bytes/1e6,1)+' MB transferred';});}
      catch(e){report.throughput={mode,error:controller.signal.aborted?'Cancelled':'Cloudflare download unavailable'};}
      $('stop').classList.add('hidden');
    }
    records.unshift(report);records=records.slice(0,30);save();refreshHistory();show(report);$('progress').value=100;
    say(report.throughput?.error?'Website report saved. Download test: '+report.throughput.error+'.':'Measurement complete. Report saved.',!!report.throughput?.error);
  }catch(e){say(e.message||'Measurement failed.',true);}
  finally{active=null;busy(false);$('stop').classList.add('hidden');}
}
$('start').addEventListener('click',run);$('stop').addEventListener('click',()=>active?.abort());$('first').addEventListener('change',compare);$('second').addEventListener('change',compare);
$('export').addEventListener('click',()=>{if(!current)return;const blob=new Blob([JSON.stringify(current,null,2)],{type:'application/json'});const url=URL.createObjectURL(blob);const a=document.createElement('a');a.href=url;a.download='linkcompare-'+Date.now()+'.json';a.click();setTimeout(()=>URL.revokeObjectURL(url),2000)});
$('import').addEventListener('change',async e=>{const file=e.target.files?.[0];if(!file)return;try{if(file.size>2e6)throw new Error('Report too large');const r=JSON.parse(await file.text());if(!validReport(r))throw new Error('Unsupported report');records.unshift(r);records=records.slice(0,30);save();refreshHistory();show(r);say('Imported report.');}catch(error){say(error.message,true)}finally{e.target.value=''}});
$('clear').addEventListener('click',()=>{if(active)return;if(confirm('Delete all reports from this browser?')){records=[];save();refreshHistory();show(null);say('History cleared.')}});
refreshHistory();show(records[0]||null);
