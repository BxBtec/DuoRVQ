'use strict';
// The source selectors are independent of the collection and model controls in P1.
let pairedPanel='all',pairedMetric='duo';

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
function mpSlopes(tracks,ss,lossTracks){
 const title=['DuoRVQ / Meta',tr('SpectroStream · 14 pérdidas iniciales','SpectroStream · 14 initial losses')];
 const y=v=>117-3.68*v;
 $('mp-charts').innerHTML=title.map((heading,j)=>{
  const grid=[-20,-10,0,10,20].map(v=>
   '<path d="M48 '+y(v)+'H518" class="'+(v===0?'base':'rule')+'"/>'+
   '<text x="40" y="'+(y(v)+4)+'" text-anchor="end">'+v+'%</text>').join('');
  const lines=(j?lossTracks:tracks).map(t=>{
   const r=j?ss.records[t.id]:t,u=j?r.wav_pct:r.original_pct,v=r.mp3_pct;
   return '<g class="'+(u<0?'loss':'gain')+'"><title>'+t.id+' · '+mpValue(u)+' → '+mpValue(v)+'</title>'+
    '<path d="M55 '+y(u)+'L511 '+y(v)+'"/>'+
    '<circle cx="55" cy="'+y(u)+'" r="2.5"/><circle cx="511" cy="'+y(v)+'" r="2.5"/></g>';
  }).join('');
  return '<div><h3>'+heading+'</h3><svg viewBox="0 0 528 244" role="img" aria-label="'+heading+' · '+
   (j?tr('El ahorro creció en todos los temas.','Savings grew on all tracks.'):tr('Todas las pistas ocuparon menos con DuoRVQ.','All recordings took fewer bytes with DuoRVQ.'))+'">'+
   grid+lines+'<text x="50" y="232">Original</text><text x="515" y="232" text-anchor="end">'+
   tr('Tras MP3','After MP3')+'</text></svg></div>';
 }).join('');
 $('mp-caption').textContent=tr(
  'Cada línea une dos versiones del mismo tema. DuoRVQ muestra la selección de arriba. SpectroStream muestra solo los 14 temas donde el cuadro actual perdía antes del MP3.',
  'Each line joins two versions of the same track. DuoRVQ uses the selection above. SpectroStream shows only the 14 tracks on which Current initially lost to Past.');
}
function pairedView(){
 if(!E.mp3)return;
 const d=E.mp3,x=d.estimates.subsets[pairedPanel],ss=d.ss,fmtCount=d.formats;
 const loss=d.by_initial_sign.loss;
 const lossTracks=d.tracks.filter(r=>loss.ids.includes(r.id));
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
  ['DuoRVQ<small>'+tr('Frente a Meta · '+x.n+' temas','vs Meta · '+x.n+' tracks')+'</small>',mpValue(x.original_pct),mpValue(x.mp3_pct),mpValue(x.shift_pp,true)],
  ['SpectroStream<small>'+tr('Solo las 14 pérdidas iniciales','Only the 14 initial losses')+'</small>',mpValue(loss.original_pct),mpValue(loss.mp3_pct),mpValue(loss.shift_pp,true,2)]
 ]);
 const full=pairedPanel==='all';
 const flipNote=tr('Comparamos el cuadro actual con el anterior en los mismos 14 temas. Los elegimos por el resultado inicial entre los 20 del piloto.','We compared Current with Past on the same 14 tracks. We selected them by their initial result among the 20 pilot tracks.');
 const intervalText=full?tr('El intervalo del 95 % para el cambio va de '+band+' al reagrupar por intérprete. Incluye el cero.','The 95% interval for the change spans '+band+' across performer groups. It includes zero.'):
   tr('Este subgrupo es descriptivo. El intervalo corresponde a los 20 temas juntos.','This subset is descriptive. Intervals apply to all 20 tracks together.');
 $('mp-takeaway').innerHTML='<div><strong>'+tr('DuoRVQ ocupó menos en los '+x.n+' temas antes y después.','DuoRVQ used fewer bytes on all '+x.n+' tracks in both versions.')+
   '</strong><p>'+tr('La ventaja creció en '+x.up+' y bajó en '+x.down+'. ','The lead grew on '+x.up+' and fell on '+x.down+'. ')+intervalText+'</p></div><div><strong>'+
   tr('En SpectroStream, las 14 pérdidas pasaron a ser ahorros.','All 14 initial SpectroStream losses became wins.')+
   '</strong><p>'+flipNote+'</p></div>';
 mpSlopes(tracks,ss,lossTracks);
 $('mp-context').innerHTML='<b>'+tr('¿Era por el WAV?','Was WAV responsible?')+'</b> '+
  tr('WAV y FLAC conservaron las mismas muestras en los controles. Los predictores se entrenaron con '+fmtCount.train_mp3+' MP3 de Jamendo. El paso por MP3 cambia la señal. Estos 14 casos de Pueblo Nuevo no permiten explicar la colección completa ni extrapolar a blocSonic, que quedó fuera del piloto.',
     'WAV and FLAC preserved the same samples in the controls. The predictors were trained on '+fmtCount.train_mp3+' Jamendo MP3s. MP3 changes the signal. These 14 Pueblo Nuevo cases cannot explain the full collection or establish what would happen on blocSonic, which was outside the pilot.');
 $('mp-note').textContent=tr(
  'Un ahorro negativo indica un archivo más grande. El cambio se calcula en puntos porcentuales (pp) antes de redondear. Los 20 temas ya están entre los 62 de Pueblo Nuevo. La reconstrucción coincide entre lectores para cada versión. El MP3 cambia la señal y no evaluamos cómo suena.',
  'A negative saving means a larger file. Change is in percentage points (pp) before rounding. These 20 recordings belong to the 62 in Pueblo Nuevo. Both readers reproduce the same output within each version. MP3 changes the signal. No listening test was performed.');
 function paint(){
  const isSS=pairedMetric==='ss';
  $('mp-ss').setAttribute('aria-pressed',isSS);
  $('mp-csv').querySelector('span').textContent=isSS?'CSV · SS (14)':'CSV · Duo ('+tracks.length+')';
  $('mp-duo').setAttribute('aria-pressed',!isSS);
  const rows=(isSS?lossTracks:tracks).map(t=>{
   const r=isSS?ss.records[t.id]:t;
   return [t.id,t.primary,isSS?r.wav_pct:r.original_pct,r.mp3_pct,r.shift_pp];
  });
  // Differences near .02 pp are invisible as two dots on the full 25% axis.
  // Hold the change scale fixed across the nested subsets for each comparison.
  const values=d.tracks.map(r=>isSS?ss.records[r.id].shift_pp:r.shift_pp);
  const unit=isSS?5:.05,limit=Math.ceil(Math.max(...values.map(Math.abs))/unit)*unit;
  const lo=Math.min(...values)<0?-limit:0,hi=limit;
  const position=v=>2+96*(v-lo)/(hi-lo);
  const series=rows.map(([id,primary,u,v,z])=>{
   const chart='<span class="mp-line" aria-hidden="true" style="--zero:'+position(0)+'%;--end:'+position(z)+'%;--low:'+position(Math.min(0,z))+'%;--w:'+Math.abs(position(0)-position(z))+'%;--bar:'+(z<0?'var(--ink)':'var(--signal)')+'"><i></i></span>';
   return [id+'<small>'+primary.toUpperCase()+'</small>',chart,mpValue(u,false,isSS?2:3),mpValue(v,false,isSS?2:3),mpValue(z,true,isSS?2:3)];
  });
  const left=lo===0?'0 pp':mpValue(lo,true,isSS?0:2),right=mpValue(hi,true,isSS?0:2);
  $('mp-legend').innerHTML=(lo<0?'<span>'+tr('Menor ventaja','Smaller lead')+'</span>':'')+'<span>'+tr('Mayor ahorro relativo','Larger relative saving')+'</span>';
  $('mp-profile').innerHTML=mpTable([tr('Tema','Track'),'<div class="mp-axis"><span>'+left+'</span>'+(lo<0?'<span>0</span>':'')+'<span>'+right+'</span></div>',orig,after,diff],series);
  $('mp-scale').textContent=(isSS?tr('Solo las 14 pérdidas iniciales. Cuadro actual frente al anterior, ocho pares de semillas por tema.','Only the 14 initial losses. Current vs Past, eight seed pairs per track.'):
      tr('DuoRVQ frente al LM de Meta.','DuoRVQ vs Meta’s LM.'))+' '+
      tr('La barra muestra el cambio de ahorro en puntos porcentuales, de '+left+' a '+right+'. Cada comparación tiene su propia escala. El CSV incluye la comparación seleccionada.','Bars show the change in savings in percentage points, from '+left+' to '+right+'. Each comparison has its own scale. The CSV includes the selected comparison.');
 }
 paint();
 $('mp-duo').onclick=()=>{pairedMetric='duo';paint()};
 $('mp-ss').onclick=()=>{pairedMetric='ss';paint()};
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
 const [trainMP3,trainWAV]=['mp3','wav'].map(k=>ss.summary[k+'/prueba8/wav']);
 const own=pc(drop(trainMP3.now_mean,trainWAV.now_mean));
 $('mp-sources').innerHTML=mpTable([tr('Colección','Collection'),tr('Entrada','Input'),tr('Temas','Tracks'),mainLabel],
  ['historical','replica','external','transfer'].map((k,i)=>[
   nameOf(k),['MP3','MP3','58 FLAC · 4 WAV','FLAC'][i],d.cohorts[k].n,mpValue(d.cohorts[k].saving_pct)]))+
  '<p>'+tr('Los valores de esta tabla corresponden al audio recibido por colección. El recuadro de MP3 usa únicamente las 14 pérdidas iniciales del piloto de Pueblo Nuevo.','The table uses the supplied audio in each collection. The MP3 comparison above uses only the 14 initial losses from the Pueblo Nuevo pilot.')+
  '</p><p>'+tr('En otra prueba entrenamos con 10 temas y evaluamos sobre ocho originales sin pérdida. Pasar de MP3 a WAV en el entrenamiento redujo un '+own+' los bytes de la rama actual. Frente a la rama anterior, el ahorro pasó de '+mpValue(trainMP3.saving_pct)+' a '+mpValue(trainWAV.saving_pct)+'. El formato entregado por cada sello no revela el historial del máster.',
    'A separate experiment used 10 training recordings and eight lossless test originals. Training on WAV instead of MP3 reduced Current bytes by '+own+'. Against Past, the saving went from '+mpValue(trainMP3.saving_pct)+' to '+mpValue(trainWAV.saving_pct)+'. Delivery formats cannot establish the earlier production history.')+'</p>';
 $('mp-set').onchange=e=>{pairedPanel=e.target.value;pairedView()};
 $('mp-csv').onclick=()=>{
  const isSS=pairedMetric==='ss';
  const summary=isSS?lossTracks.map(r=>{
   const q=ss.records[r.id], fields={id:r.id,primary:r.primary};
   for(const k of ['wav_now','wav_lag','mp3_now','mp3_lag','wav_pct','mp3_pct','shift_pp']){
    fields['ss_'+k+(k.endsWith('now')||k.endsWith('lag')?'_mean_bytes':'')]=q[k];
   }
   return fields;
  }):tracks;
  const cols=Object.keys(summary[0]);
  const raw=[cols,...summary.map(r=>cols.map(k=>r[k]))].map(row=>row.join(',')).join('\r\n')+'\r\n';
  const url=URL.createObjectURL(new Blob([raw],{type:'text/csv;charset=utf-8'})),a=document.createElement('a');
  a.href=url;a.download=isSS?'SpectroStream-mp3-14.csv':'DuoRVQ-mp3-320-'+pairedPanel+'.csv';document.body.append(a);a.click();a.remove();
  setTimeout(()=>URL.revokeObjectURL(url),2000);
 };
}
