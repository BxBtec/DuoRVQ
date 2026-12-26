'use strict';
// The source selectors are independent of the collection and model controls in P1.
let pairedPanel='all';

function mpValue(x,point=false,digits=point?3:2){
 const sign=Math.abs(x)<.5*10**(-digits)?'':x>0?'+':'−';
 return sign+(point?fmt(Math.abs(x),digits)+'\u00a0pp':pc(Math.abs(x)));
}
function mpInterval(values){
 return values.map(x=>mpValue(x,true).split('\u00a0')[0]).join(tr(' a ',' to '))+' pp';
}
function mpTable(head,rows){
 return '<table class="mp-table"><thead><tr>'+head.map(t=>'<th scope="col">'+t+'</th>').join('')+
  '</tr></thead><tbody>'+rows.map(row=>'<tr>'+row.map((v,i)=>i?'<td>'+v+'</td>':'<th scope="row">'+v+'</th>').join('')+'</tr>').join('')+'</tbody></table>';
}
function mpSlopes(tracks){
 const y=v=>228-9*v;
 const grid=[0,5,10,15,20,25].map(v=>
  '<path d="M48 '+y(v)+'H1018" class="'+(v===0?'base':'rule')+'"/>'+
  '<text x="40" y="'+(y(v)+4)+'" text-anchor="end">'+v+'%</text>').join('');
 const lines=tracks.map(t=>'<g class="gain"><title>'+t.id+' · '+mpValue(t.original_pct)+' → '+mpValue(t.mp3_pct)+'</title>'+
  '<path d="M55 '+y(t.original_pct)+'L1011 '+y(t.mp3_pct)+'"/>'+
  '<circle cx="55" cy="'+y(t.original_pct)+'" r="3"/><circle cx="1011" cy="'+y(t.mp3_pct)+'" r="3"/></g>').join('');
 $('mp-charts').innerHTML='<div><h3>DuoRVQ / Meta</h3><svg viewBox="0 -8 1028 262" role="img" aria-label="'+
  tr('Todas las pistas ocuparon menos con DuoRVQ antes y después del MP3.','All recordings took fewer bytes with DuoRVQ before and after MP3.')+'">'+
  grid+lines+'<text x="50" y="249">Original</text><text x="1015" y="249" text-anchor="end">'+tr('Tras MP3','After MP3')+'</text></svg></div>';
 $('mp-caption').textContent=tr('Ahorro en bytes frente al LM de Meta. Cada línea une dos versiones del mismo tema.',
  'Byte savings against Meta’s LM. Each line joins two versions of the same track.');
}
function pairedView(){
 if(!E.mp3)return;
 const d=E.mp3,x=d.estimates.subsets[pairedPanel];
 const tracks=d.tracks.filter(r=>pairedPanel==='all'||r.primary===(pairedPanel==='wav4'?'wav':'flac'));
 const band=mpInterval(d.estimates.intervals.group.shift_pp);
 const orig=tr('Original','Original'),after=tr('Tras MP3','After MP3'),diff=tr('Cambio','Change');
 const mainLabel=tr('Ahorro en bytes','Byte savings');
 const weights=d.models;
 select('mp-set',{all:tr('Los 20 temas','All 20 tracks'),wav4:tr('4 WAV originales','4 primary WAVs'),matched16:tr('16 pares WAV y FLAC','16 WAV/FLAC pairs')},pairedPanel);
 $('mp-intro').textContent=tr(
  'Tomamos los mismos tres minutos de cada tema de Pueblo Nuevo. Una versión conserva el audio original. La otra pasó una vez por MP3 a 320\u00a0kb/s. Los predictores se mantuvieron fijos.',
  'We took the same three minutes of each Pueblo Nuevo recording. One input keeps the original audio. The other went through MP3 once at 320 kb/s. All predictors stayed fixed.');
 $('mp-results').innerHTML=mpTable([mainLabel,orig,after,diff],[
  ['DuoRVQ<small>'+tr('Frente a Meta · '+x.n+' temas','vs Meta · '+x.n+' tracks')+'</small>',mpValue(x.original_pct),mpValue(x.mp3_pct),mpValue(x.shift_pp,true)]
 ]);
 const full=pairedPanel==='all';
 const intervalText=full?tr('El intervalo del 95 % para el cambio va de '+band+' al reagrupar por intérprete. Incluye el cero.','The 95% interval for the change spans '+band+' across performer groups. It includes zero.'):
   tr('Este subgrupo es descriptivo. El intervalo corresponde a los 20 temas juntos.','This subset is descriptive. Intervals apply to all 20 tracks together.');
 $('mp-takeaway').innerHTML='<div><strong>'+tr('DuoRVQ ocupó menos en los '+x.n+' temas antes y después.','DuoRVQ used fewer bytes on all '+x.n+' tracks in both versions.')+
   '</strong><p>'+tr('La ventaja creció en '+x.up+' y bajó en '+x.down+'. ','The lead grew on '+x.up+' and fell on '+x.down+'. ')+intervalText+'</p></div>';
 mpSlopes(tracks);
 $('mp-note').textContent=tr(
  'Un ahorro negativo indica un archivo más grande. El cambio se calcula en puntos porcentuales (pp) antes de redondear. Los 20 temas ya están entre los 62 de Pueblo Nuevo. La reconstrucción coincide entre lectores para cada versión. El MP3 cambia la señal y no evaluamos cómo suena.',
  'A negative saving means a larger file. Change is in percentage points (pp) before rounding. These 20 recordings belong to the 62 in Pueblo Nuevo. Both readers reproduce the same output within each version. MP3 changes the signal. No listening test was performed.');
 $('mp-csv').querySelector('span').textContent='CSV · Duo ('+tracks.length+')';
 const rows=tracks.map(t=>[t.id,t.primary,t.original_pct,t.mp3_pct,t.shift_pp]);
 // Differences near .02 pp are invisible as two dots on the full 25% axis.
 // Hold the change scale fixed across the nested subsets.
 const values=d.tracks.map(r=>r.shift_pp);
 const unit=.05,limit=Math.ceil(Math.max(...values.map(Math.abs))/unit)*unit;
 const lo=Math.min(...values)<0?-limit:0,hi=limit;
 const position=v=>2+96*(v-lo)/(hi-lo);
 const series=rows.map(([id,primary,u,v,z])=>{
  const chart='<span class="mp-line" aria-hidden="true" style="--zero:'+position(0)+'%;--end:'+position(z)+'%;--low:'+position(Math.min(0,z))+'%;--w:'+Math.abs(position(0)-position(z))+'%;--bar:'+(z<0?'var(--ink)':'var(--signal)')+'"><i></i></span>';
  return [id+'<small>'+primary.toUpperCase()+'</small>',chart,mpValue(u,false,3),mpValue(v,false,3),mpValue(z,true,3)];
 });
 const left=lo===0?'0 pp':mpValue(lo,true,2),right=mpValue(hi,true,2);
 $('mp-legend').innerHTML=(lo<0?'<span>'+tr('Menor ventaja','Smaller lead')+'</span>':'')+'<span>'+tr('Mayor ahorro relativo','Larger relative saving')+'</span>';
 $('mp-profile').innerHTML=mpTable([tr('Tema','Track'),'<div class="mp-axis"><span>'+left+'</span>'+(lo<0?'<span>0</span>':'')+'<span>'+right+'</span></div>',orig,after,diff],series);
 $('mp-scale').textContent=tr('DuoRVQ frente al LM de Meta. La barra muestra el cambio de ahorro en puntos porcentuales, de '+left+' a '+right+'.','DuoRVQ vs Meta’s LM. Bars show the change in savings in percentage points, from '+left+' to '+right+'.');
 const times=d.timing.filter(t=>t.passes==='average'&&t.subset===pairedPanel);
 const costs=[['Meta · '+tr('bytes totales','total bytes'),fmt(x.original_lm,0),fmt(x.mp3_lm,0)],
              ['DuoRVQ · '+tr('bytes totales','total bytes'),fmt(x.original_ec6x,0),fmt(x.mp3_ec6x,0)]];
 for(const [key,label] of [['cpu','CPU'],['wall',tr('reloj','elapsed')]]){
  const [first,second]=['original','mp3'].map(v=>times.find(t=>t.version===v&&t.clock===key));
  if(!first||!second)continue;
  for(const [arm,name] of [['lm','Meta'],['ec6x','DuoRVQ']]){
   costs.push([name+' · '+label,fmt(first[arm+'_mean_s'])+' s',fmt(second[arm+'_mean_s'])+' s']);
  }
  costs.push([tr('Ahorro','Saving')+' · '+label,pc(first.saving_pct),pc(second.saving_pct)]);
 }
 $('mp-costs').innerHTML=mpTable([tr('Recurso','Resource'),orig,after],costs)+
  '<p>'+tr('Con MP3 los archivos de Meta ocuparon un '+pc(-x.lm_shrink_pct)+' más y los de DuoRVQ un '+pc(-x.ec6x_shrink_pct)+' más. La primera tabla mide cuánto ahorra uno frente al otro en cada versión.',
    'After MP3, Meta’s files increased by '+pc(-x.lm_shrink_pct)+' and DuoRVQ’s by '+pc(-x.ec6x_shrink_pct)+'. The first table measures savings against each other within each version.')+
  '</p><p>'+tr('Media por tema de 180 s con dos pasadas y un hilo de CPU en '+d.cpu+'. Incluye la síntesis. El peso instalado se mantiene en '+fmt(weights.lm_bytes/1e6)+' MB para Meta y '+fmt(weights.ec6x_bytes/1e6)+' MB para DuoRVQ. Los cuatro niveles activos del LM suman '+fmt(weights.lm_four_fp32_bytes/1e6)+' MB en FP32.',
    'Mean per 180 s track using two passes and one CPU thread on '+d.cpu+', including synthesis. Installed size stays at '+fmt(weights.lm_bytes/1e6)+' MB for Meta and '+fmt(weights.ec6x_bytes/1e6)+' MB for DuoRVQ. Counting just the LM’s active levels and transformer gives '+fmt(weights.lm_four_fp32_bytes/1e6)+' MB in FP32.')+'</p>';
 $('mp-set').onchange=e=>{pairedPanel=e.target.value;pairedView()};
 $('mp-csv').onclick=()=>{
  const cols=Object.keys(tracks[0]);
  const raw=[cols,...tracks.map(r=>cols.map(k=>r[k]))].map(row=>row.join(',')).join('\r\n')+'\r\n';
  const url=URL.createObjectURL(new Blob([raw],{type:'text/csv;charset=utf-8'})),a=document.createElement('a');
  a.href=url;a.download='DuoRVQ-mp3-320-'+pairedPanel+'.csv';document.body.append(a);a.click();a.remove();
  setTimeout(()=>URL.revokeObjectURL(url),2000);
 };
}
