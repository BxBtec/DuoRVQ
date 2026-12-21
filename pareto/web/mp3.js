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
function mpSlopes(tracks,ss){
 const title=['DuoRVQ / Meta',tr('SpectroStream · Actual / Anterior','SpectroStream · Current / Past')];
 const y=v=>117-3.68*v;
 $('mp-charts').innerHTML=title.map((heading,j)=>{
  const grid=[-20,-10,0,10,20].map(v=>
   '<path d="M48 '+y(v)+'H518" class="'+(v===0?'base':'rule')+'"/>'+
   '<text x="40" y="'+(y(v)+4)+'" text-anchor="end">'+v+'%</text>').join('');
  const lines=tracks.map(t=>{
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
  'Cada línea une los ahorros de un tema antes y después del MP3. Las naranjas arrancan con una pérdida. Los dos gráficos comparten escala y algunas líneas se superponen.',
  'Each line connects one track’s savings before and after MP3. Orange marks an initial loss. Both plots share a scale and some lines overlap.');
}
function pairedView(){
 if(!E.mp3)return;
 const d=E.mp3,x=d.estimates.subsets[pairedPanel],ss=d.ss,fmtCount=d.formats;
 const pilot={all:'pueblo20',wav4:'originales4',matched16:'pares16'}[pairedPanel];
 const [a,b]=['wav','mp3'].map(k=>ss.summary['WF1/'+pilot+'/'+k]);
 const tracks=d.tracks.filter(r=>pairedPanel==='all'||r.primary===(pairedPanel==='wav4'?'wav':'flac'));
 const improved=tracks.filter(r=>ss.records[r.id].shift_pp>0).length;
 const flips=tracks.filter(r=>ss.records[r.id].wav_pct<0&&ss.records[r.id].mp3_pct>0).length;
 const band=mpInterval(d.estimates.intervals.group.shift_pp);
 const orig=tr('Original','Original'),after=tr('Tras MP3','After MP3'),diff=tr('Cambio','Change');
 const mainLabel=tr('Ahorro en bytes','Byte savings');
 const weights=d.models;
 select('mp-set',{all:tr('Los 20 temas','All 20 tracks'),wav4:tr('4 WAV originales','4 primary WAVs'),matched16:tr('16 pares WAV y FLAC','16 WAV/FLAC pairs')},pairedPanel);
 $('mp-intro').textContent=tr(
  'Tomamos los mismos tres minutos de cada tema de Pueblo Nuevo. Una versión conserva el audio original. La otra pasó una vez por MP3 a 320\u00a0kb/s. Los predictores se mantuvieron fijos.',
  'We took the same three minutes of each Pueblo Nuevo recording. One input keeps the original audio. The other went through MP3 once at 320 kb/s. All predictors stayed fixed.');
 $('mp-results').innerHTML=mpTable([mainLabel,orig,after,diff],[
  ['DuoRVQ<small>'+tr('Frente al LM de Meta','vs Meta’s LM')+'</small>',mpValue(x.original_pct),mpValue(x.mp3_pct),mpValue(x.shift_pp,true)],
  ['SpectroStream<small>'+tr('Cuadro actual frente al anterior','Current vs Past')+'</small>',mpValue(a.saving_pct),mpValue(b.saving_pct),mpValue(b.saving_pct-a.saving_pct,true,2)]
 ]);
 const full=pairedPanel==='all',loss=d.by_initial_sign.loss,win=d.by_initial_sign.win;
 const flipNote=full?tr(
  'En los '+loss.n+' que arrancaron con pérdidas pasó de '+mpValue(loss.original_pct)+' a '+mpValue(loss.mp3_pct)+'. Los agrupamos después de ver el resultado original.',
  'On the '+loss.n+' original losses it shifted from '+mpValue(loss.original_pct)+' to '+mpValue(loss.mp3_pct)+'. This grouping was defined after seeing the original result.'):
  tr('En '+flips+' temas, usar el cuadro actual pasó de costar más a ahorrar bytes. Se probaron ocho pares de semillas por tema.',
     'On '+flips+', a larger archive became a smaller one. Each track pools eight seed pairs.');
 const intervalText=full?tr('El intervalo del 95 % para el cambio va de '+band+' al reagrupar por intérprete. Incluye el cero.','The 95% interval for the change spans '+band+' across performer groups. It includes zero.'):
   tr('Este subgrupo es descriptivo. El intervalo corresponde a los 20 temas juntos.','This subset is descriptive. Intervals apply to all 20 tracks together.');
 $('mp-takeaway').innerHTML='<div><strong>'+tr('DuoRVQ ocupó menos en los '+x.n+' temas antes y después.','DuoRVQ used fewer bytes on all '+x.n+' tracks in both versions.')+
   '</strong><p>'+tr('La ventaja creció en '+x.up+' y bajó en '+x.down+'. ','The lead grew on '+x.up+' and fell on '+x.down+'. ')+intervalText+'</p></div><div><strong>'+
   tr('En SpectroStream, el ahorro creció en '+improved+' de '+x.n+' temas.','SpectroStream savings grew on '+improved+' of '+x.n+' tracks.')+
   '</strong><p>'+flipNote+'</p></div>';
 mpSlopes(tracks,ss);
 const pn=mpValue(d.cohorts.external.saving_pct),bs=mpValue(d.cohorts.transfer.saving_pct),jr=mpValue(d.cohorts.replica.saving_pct);
 $('mp-context').innerHTML='<b>'+tr('El cambio de signo se dio en SpectroStream.','SpectroStream’s saving changed sign.')+'</b> '+
  tr('Entrenamos los dos predictores con '+fmtCount.train_mp3+' MP3 de Jamendo a 320 kb/s. Al usar el cuadro actual, el ahorro fue de '+jr+' en Jamendo reservado (MP3), '+pn+' en Pueblo Nuevo (WAV y FLAC) y '+bs+' en blocSonic (FLAC). Solo repetimos la prueba con MP3 en este subconjunto de Pueblo Nuevo.',
     'We trained both predictors on '+fmtCount.train_mp3+' Jamendo MP3s at 320 kb/s. Using the current frame saved '+jr+' on reserved Jamendo (MP3), '+pn+' on Pueblo Nuevo (WAV and FLAC) and '+bs+' on blocSonic (FLAC). Only this Pueblo Nuevo subset received a paired MP3 test.');
 $('mp-note').textContent=tr(
  'Un ahorro negativo indica un archivo más grande. El cambio se calcula en puntos porcentuales (pp) antes de redondear. Los 20 temas ya están entre los 62 de Pueblo Nuevo. La reconstrucción coincide entre lectores para cada versión. El MP3 cambia la señal y no evaluamos cómo suena.',
  'A negative saving means a larger file. Change is in percentage points (pp) before rounding. These 20 recordings belong to the 62 in Pueblo Nuevo. Both readers reproduce the same output within each version. MP3 changes the signal. No listening test was performed.');
 function paint(){
  const isSS=pairedMetric==='ss';
  $('mp-ss').setAttribute('aria-pressed',isSS);
  $('mp-duo').setAttribute('aria-pressed',!isSS);
  const rows=tracks.map(t=>{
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
  $('mp-scale').textContent=(isSS?tr('Cuadro actual frente al anterior, ocho pares de semillas por tema.','Current vs Past, eight seed pairs per track.'):
      tr('DuoRVQ frente al LM de Meta.','DuoRVQ vs Meta’s LM.'))+' '+
      tr('La barra muestra el cambio de ahorro en puntos porcentuales, de '+left+' a '+right+'. Cada comparación tiene su propia escala. El CSV contiene las dos.','Bars show the change in savings in percentage points, from '+left+' to '+right+'. Each comparison has its own scale. The CSV contains both.');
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
 const changed=pc(100*ss.index_changes/ss.index_count);
 const changedDuo=pc(100*x.changed/x.indices);
 const own=pc(drop(trainMP3.now_mean,trainWAV.now_mean));
 $('mp-sources').innerHTML=mpTable([tr('Colección','Collection'),tr('Entrada','Input'),tr('Temas','Tracks'),mainLabel],
  ['historical','replica','external','transfer'].map((k,i)=>[
   nameOf(k),['MP3','MP3','58 FLAC · 4 WAV','FLAC'][i],d.cohorts[k].n,mpValue(d.cohorts[k].saving_pct)]))+
  '<p>'+tr('Acá se comparan dos predictores del mismo tamaño. Uno usa los niveles ya leídos del cuadro actual y el otro usa los del anterior. WAV y FLAC dieron las mismas muestras. Al pasar por MP3 cambió el '+changed+' de los índices de SpectroStream en los 20 temas. En EnCodec, la proporción en la selección actual fue del '+changedDuo+'.',
   'These are equally sized predictors. One uses earlier levels of the current frame and the other uses those of the previous frame. WAV and FLAC gave identical samples. MP3 changed '+changed+' of SpectroStream indices across the 20 tracks. In EnCodec, the fraction for the current selection was '+changedDuo+'.')+
  '</p><p>'+tr('Al separar los 20 temas según el resultado original, los '+loss.n+' con pérdidas pasaron de '+mpValue(loss.original_pct)+' a '+mpValue(loss.mp3_pct)+' y los otros '+win.n+' pasaron de '+mpValue(win.original_pct)+' a '+mpValue(win.mp3_pct)+'. Es un desglose posterior del mismo piloto con ocho pares de semillas.',
    'Grouping the 20 tracks by the original result, the '+loss.n+' losses moved from '+mpValue(loss.original_pct)+' to '+mpValue(loss.mp3_pct)+' and the other '+win.n+' from '+mpValue(win.original_pct)+' to '+mpValue(win.mp3_pct)+'. This is a post-hoc breakdown of the same eight-seed pilot.')+
  '</p><p>'+tr('En otra prueba entrenamos con 10 temas y evaluamos sobre ocho originales sin pérdida. Pasar de MP3 a WAV en el entrenamiento redujo un '+own+' los bytes de la rama actual. Frente a la rama anterior, el ahorro pasó de '+mpValue(trainMP3.saving_pct)+' a '+mpValue(trainWAV.saving_pct)+'. El formato entregado por cada sello no revela el historial del máster.',
    'A separate experiment used 10 training recordings and eight lossless test originals. Training on WAV instead of MP3 reduced Current bytes by '+own+'. Against Past, the saving went from '+mpValue(trainMP3.saving_pct)+' to '+mpValue(trainWAV.saving_pct)+'. Delivery formats cannot establish the earlier production history.')+'</p>';
 $('mp-set').onchange=e=>{pairedPanel=e.target.value;pairedView()};
 $('mp-csv').onclick=()=>{
  const summary=tracks.map(r=>{
   const q=ss.records[r.id], fields={...r};
   for(const k of ['wav_now','wav_lag','mp3_now','mp3_lag','wav_pct','mp3_pct','shift_pp']){
    fields['ss_'+k+(k.endsWith('now')||k.endsWith('lag')?'_mean_bytes':'')]=q[k];
   }
   return fields;
  });
  const cols=Object.keys(summary[0]);
  const raw=[cols,...summary.map(r=>cols.map(k=>r[k]))].map(row=>row.join(',')).join('\r\n')+'\r\n';
  const url=URL.createObjectURL(new Blob([raw],{type:'text/csv;charset=utf-8'})),a=document.createElement('a');
  a.href=url;a.download='DuoRVQ-mp3-320-'+pairedPanel+'.csv';document.body.append(a);a.click();a.remove();
  setTimeout(()=>URL.revokeObjectURL(url),2000);
 };
}
